"""CPU defaults, server reuse and follow-up requests without local model downloads."""
import io
import json
from pathlib import Path
from threading import Event
from offline import OfflineTestCase
from unittest.mock import Mock, patch

from assistant_backend import AssistantRuntime, PROMPT_STYLE, compact_history, complete, review_scene


def server_process():
    proc = Mock()
    proc.poll.return_value = None
    return proc


class RuntimeTests(OfflineTestCase):
    def setUp(self):
        super().setUp()
        self.runtime = AssistantRuntime()
        self.server = Path('llama-server.exe')
        self.model = Path('Qwen.gguf')
        self.event = Event()
        self.addCleanup(self.runtime.stop)

    def start(self, device='cpu', model=None):
        return self.runtime.start(self.server, model or self.model, self.event, Mock(), device)

    @patch('assistant_backend.start_logged', side_effect=lambda *a, **k: server_process())
    def test_disable_thinking_only_for_builtin_qwen(self, launch):
        from storage import ROOT, CAT
        for key in ('assistant','assistant_gemma'):
            self.start(model=ROOT / CAT[key][0]['path'])
            args = launch.call_args.args[1]
            if key=='assistant_gemma':
                self.assertNotIn('--chat-template-kwargs',args)
            else:
                self.assertEqual(json.loads(args[args.index('--chat-template-kwargs')+1]),{'enable_thinking':False})

    @patch('assistant_backend.start_logged', side_effect=lambda *a, **k: server_process())
    def test_native_thread_defaults_for_both_devices(self, launch):
        for device,layers in (('cpu','0'),('cuda','auto')):
            with self.subTest(device=device):
                self.start(device)
                args = launch.call_args.args[1]
                for option in ('-t','--threads','-tb','--threads-batch'):
                    self.assertNotIn(option,args)
                if device=='cpu':
                    self.assertNotIn('--device',args)
                    self.assertNotIn('--fit',args)
                else:
                    self.assertEqual(args[args.index('--fit')+1],'on')
                    self.assertNotIn('--fit-target',args)
                for flag,value in (('-c','16384'),('-np','1'),('-ngl',layers)):
                    self.assertEqual(args.count(flag),1)
                    self.assertEqual(args[args.index(flag)+1],value)

    @patch('assistant_backend.start_logged', side_effect=lambda *a, **k: server_process())
    def test_custom_gguf_uses_auto_fit_after_gpu_handoff(self, launch):
        model = Path('custom models/large model.gguf')
        self.start('cuda', model)
        self.runtime.stop(device='cuda')
        self.start('cuda', model)
        self.assertEqual(launch.call_count, 2)
        for call in launch.call_args_list:
            args = call.args[1]
            self.assertNotIn('--chat-template-kwargs',args)
            for flag, value in (('-m', str(model)), ('-c', '16384'), ('--device', 'CUDA0'),
                                ('-ngl', 'auto'), ('--fit', 'on')):
                self.assertEqual(args[args.index(flag)+1], value)

    @patch('assistant_backend.start_logged', side_effect=lambda *a, **k: server_process())
    def test_reuse_requires_live_process_same_model_and_device(self, launch):
        proc, _, _ = self.start()
        self.assertEqual(self.runtime.running_server(self.model,'cpu'),self.server)
        self.assertIsNone(self.runtime.running_server(self.model,'cuda'))
        self.assertIs(self.start()[0],proc)
        self.assertEqual(launch.call_count,1)
        self.runtime.stop(device='cuda')
        proc.terminate.assert_not_called()
        gemma = Path('Gemma.gguf')
        self.assertIsNone(self.runtime.running_server(gemma,'cpu'))
        proc2, _, _ = self.start(model=gemma)
        proc.terminate.assert_called_once()
        proc2.poll.return_value = 1
        self.assertIsNone(self.runtime.running_server(gemma,'cpu'))
        proc3, _, _ = self.start(model=gemma)
        self.assertIsNot(proc3,proc2)
        self.start('cuda',gemma)
        proc3.terminate.assert_called_once()
        args = launch.call_args.args[1]
        self.assertEqual(args[args.index('--device')+1],'CUDA0')
        self.assertEqual(args[args.index('-ngl')+1],'auto')


class RequestTests(OfflineTestCase):
    def test_only_exact_duplicates_omitted_from_request(self):
        rows = [dict(index=i,title='Bild',prompt=f'The train leaves the station at {i}.') for i in (1,2)]
        body = 'Introduction.\n\n'+'\n\n'.join(f"{r['index']}. Bild\n{r['prompt']}" for r in rows)
        messages = [dict(role='user',content='Two prompts'),dict(role='assistant',content=body),
                    dict(role='user',content=json.dumps(dict(drafts=rows)))]
        compact = compact_history(messages,rows)
        self.assertEqual(messages[1]['content'],body)
        self.assertIn('Introduction.',compact[1]['content'])
        self.assertEqual(compact[-1],messages[-1])
        self.assertNotIn(rows[0]['prompt'],compact[1]['content'])
        self.assertIs(compact_history(messages,[dict(rows[0],prompt='Revised'),rows[1]]),messages)
        self.assertIs(compact_history(messages,[]),messages)

    def test_review_trigger(self):
        for text in ('Noch eine Variante bitte.', 'Storyboard in drei Bildern', 'Eine nächtliche Szene.',
                     'Zwei Varianten mit derselben Szene', 'Behalte die gleiche Figur.',
                     'Five variations of the same subject', 'Drei Lichtstimmungen für dieselbe Person.',
                     'Bitte keine Fortsetzung schreiben.', 'Do not continue the story.',
                     'Was bedeutet Kontinuität?', 'Ein Schild mit der Aufschrift „Setze die Geschichte fort“.'):
            with self.subTest(text=text):
                self.assertFalse(review_scene(text))
        for text in ('Fortsetzung der Geschichte', 'Setze die vorige Szene fort.',
                     'Erzähle die Geschichte weiter.', 'Bitte achte auf die visuelle Kontinuität.',
                     'Continue the story.', 'Maintain continuity between the two frames.',
                     'Please write a sequel.'):
            with self.subTest(text=text):
                self.assertTrue(review_scene(text))

    def test_draft_announcement_distinguishes_promises_from_explanations(self):
        from assistant_backend import draft_announcement
        for message,count in (
                ('Hier ist ein Prompt für deine Leuchtturm-Idee.',1),
                ('Gerne! Hier ist dein Prompt:',None),
                ("Here's a creative prompt for your idea.",1),
                ('Here are three new drafts:',3),
                ('Hier ist ein Prompt:\nA red fox on a rock.',1)):
            with self.subTest(message=message):
                self.assertEqual(draft_announcement(message),(True,count))
        for message in (
                'Hier ist eine Erklärung für deinen Prompt.',
                'Hier ist ein Prompt sinnvoll, wenn das Motiv klar ist.',
                'Hier ist ein Prompt-Editor.',
                'Here is a prompt generator.',
                'Here is an explanation of your prompt.',
                'Soll ich dir einen Prompt erstellen?'):
            with self.subTest(message=message):
                self.assertEqual(draft_announcement(message),(False,None))

    def test_missing_draft_after_chat_announcement(self):
        from storage import ROOT, CAT
        from assistant_backend import SYSTEM
        brief = 'Ein Leuchtturm im Morgennebel'
        announcement = dict(action='answer', message='Hier ist ein Prompt für deine Leuchtturm-Idee.', drafts=[])
        prompt = 'A stone lighthouse on a rocky coast at dawn, surrounded by soft mist.'
        draft = dict(action='replace', message='', drafts=[dict(index=1,title='Leuchtturm',english_prompt=prompt)])

        def run(key, instruction, replies):
            runtime = Mock()
            runtime.start.return_value = (server_process(),'http://localhost','test')
            calls = []
            status = Mock()
            def respond(req, timeout):
                if req.full_url.endswith('/health'):
                    return io.BytesIO(b'{"status":"ok"}')
                if req.full_url.endswith('/props'):
                    return io.BytesIO(b'{"default_generation_settings":{"n_ctx":16384}}')
                calls.append(json.loads(req.data))
                chunk = dict(choices=[dict(delta=dict(content=json.dumps(replies[len(calls)-1])))])
                return io.BytesIO(('data: '+json.dumps(chunk)+'\ndata: [DONE]\n').encode())
            with patch('assistant_backend.request.build_opener') as opener:
                opener.return_value.open.side_effect = respond
                task = dict(instruction=instruction,drafts=[],positive='',negative='')
                result = complete(None, ROOT / CAT[key][0]['path'],
                                  [dict(role='user',content=json.dumps(task,ensure_ascii=False))],
                                  Event(),status,runtime=runtime,model_key='dream')
            return result,calls

        for key in ('assistant','assistant_gemma'):
            for action in ('answer','replace'):
                with self.subTest(key=key, action=action):
                    result,calls = run(key,brief,[dict(announcement,action=action),draft])
                    self.assertEqual(len(calls),2)
                    self.assertEqual(result['action'],'replace')
                    self.assertEqual([r['prompt'] for r in result['drafts']],[prompt])
                    first,repair = [c['response_format']['json_schema']['schema']['properties'] for c in calls]
                    self.assertNotIn('minItems',first['drafts'])
                    self.assertEqual((repair['drafts']['minItems'],repair['drafts']['maxItems']),(1,1))
                    self.assertEqual(calls[0]['messages'],calls[1]['messages'])
                    self.assertTrue(calls[0]['messages'][0]['content'].startswith(SYSTEM))
            # Successful output and normal chat each use just one completion.
            for instruction,reply in ((brief,draft),
                    ('Wie funktioniert ein Prompt?',dict(action='answer',message='Hier ist eine Erklärung für deinen Prompt.',drafts=[])),
                    (brief,dict(action='answer',message='Soll es eher ein Foto oder eine Illustration sein?',drafts=[]))):
                with self.subTest(key=key,instruction=instruction):
                    _,calls=run(key,instruction,[reply])
                    self.assertEqual(len(calls),1)
            with self.assertRaises(ValueError):
                run(key,brief,[announcement,announcement])

    def test_call_counts_and_system_instructions(self):
        runtime = Mock()
        runtime.start.return_value = (server_process(),'http://localhost','test')
        def run(brief, *, improve=False, edit_index=None, model_key='dream', replies=()):
            calls=[]
            def respond(req,timeout):
                if req.full_url.endswith('/health'):
                    return io.BytesIO(b'{"status":"ok"}')
                if req.full_url.endswith('/props'):
                    return io.BytesIO(b'{"default_generation_settings":{"n_ctx":16384}}')
                data = json.loads(req.data)
                calls.append(data)
                kind = data['response_format']['json_schema']['name']
                if len(calls) <= len(replies):
                    reply = replies[len(calls)-1]
                elif kind=='scene_review':
                    reply = dict(corrections=[])
                elif improve or edit_index is not None:
                    reply = dict(title='Nacht',english_prompt='A blue train at the station.')
                else:
                    reply = dict(action='replace',message='',drafts=[
                        dict(index=1,title='Nacht',english_prompt='A blue train at the station.')])
                chunk = dict(choices=[dict(delta=dict(content=json.dumps(reply)))])
                return io.BytesIO(('data: '+json.dumps(chunk)+'\ndata: [DONE]\n').encode())
            with patch('assistant_backend.request.build_opener') as opener:
                opener.return_value.open.side_effect=respond
                task=dict(instruction=brief,drafts=[],positive='',negative='')
                if improve:
                    task.update(improve=True, positive='A blue train.')
                complete(None,None,[dict(role='user',content=json.dumps(task))],Event(),Mock(),
                         runtime=runtime,model_key=model_key,edit_index=edit_index)
            return calls
        brief = 'Entwerfe mir bitte eine detaillierte Szene an einer nächtlichen Küste.'
        announcement = dict(action='answer', message='Hier ist dein Prompt:', drafts=[])
        many = dict(action='replace', message='', drafts=[
            dict(index=i, title='Küste', english_prompt='Moonlit waves.') for i in range(1, 4)])
        for first in (announcement, many):
            calls = run(brief, replies=[first])
            self.assertEqual([c['response_format']['json_schema']['name'] for c in calls],
                             ['drafts', 'drafts'])
            schema = calls[0]['response_format']['json_schema']['schema']['properties']
            self.assertEqual((schema['drafts']['minItems'], schema['drafts']['maxItems']), (1, 1))
        with self.assertRaises(ValueError):
            run(brief, replies=[announcement, announcement])
        free_chat, = run('Was macht eine detaillierte Szene aus?', replies=[
            dict(action='answer', message='Das Licht prägt die Atmosphäre.', drafts=[])])
        self.assertNotIn('minItems', free_chat['response_format']['json_schema']['schema']['properties']['drafts'])
        self.assertEqual(len(run('Überrasche mich.', replies=[announcement])), 2)
        opening = 'A woman in a grey coat walks through an empty station'
        def series(endings):
            return dict(action='replace', message='', drafts=[
                dict(index=i, title='Station', english_prompt=f'{opening} {ending}')
                for i, ending in enumerate(endings, 1)])
        variants = series(['under the warm glow of a brass lantern.',
                           'while blue lightning illuminates the steel roof.'])
        self.assertEqual(len(run('Dieselbe Person in zwei Lichtstimmungen.', replies=[variants])), 1)
        copies = series(['in the evening.', 'in the evening!'])
        self.assertEqual(len(run('Entwirf zwei Szenen.', replies=[copies])), 2)
        from assistant_backend import MODELS
        self.assertEqual(PROMPT_STYLE.keys(), MODELS.keys())
        self.assertEqual(PROMPT_STYLE['art'],
                         'Give a visual art direction with a clear subject, palette, composition and medium.')
        for key, style in PROMPT_STYLE.items():
            with self.subTest(model=key):
                request, = run('Ein Zug im Mondschein.', model_key=key)
                self.assertIn(style, request['messages'][0]['content'])
        ordinary = run('Noch eine Variante bitte.')
        self.assertEqual(len(run(brief)), 1)
        self.assertEqual(len(run('Eine Variante der gleichen Szene.')), 1)
        linked = run('Setze die vorige Szene fort.')
        self.assertEqual((len(ordinary),len(linked)),(1,2))
        self.assertEqual(linked[1]['response_format']['json_schema']['name'],'scene_review')
        system = ordinary[0]['messages'][0]['content']
        improved = run('Prompt verbessern', improve=True)
        edited = run('Ändere Entwurf 1.', edit_index=1)
        for calls in (ordinary, linked, improved, edited):
            instruction = calls[0]['messages'][0]['content']
            self.assertIn('Preserve poetic imagery, symbolism, ambiguity and artistic intent.', instruction)
            self.assertIn('Respect explicit requests for concise or elaborate prompts.', instruction)
            self.assertIn('Express your creative vision entirely through the image description. '
                          'Keep technical generation parameters and internal writing instructions '
                          'out of the final image prompt.', instruction)
            self.assertIn("Respect the user's artistic intent", instruction)
            self.assertIn('Preserve sensuality, eroticism', instruction)
            self.assertIn('Do not introduce them where they were neither requested nor implied.', instruction)
        self.assertIn('Improve the positive image prompt.', improved[0]['messages'][0]['content'])
        self.assertIn('Rewrite the supplied single draft', edited[0]['messages'][0]['content'])
        self.assertNotIn('Creative brief',system)
        self.assertFalse({'temperature','top_p','top_k'}.intersection(ordinary[0]))
        self.assertEqual(ordinary[0]['max_tokens'],6144)
