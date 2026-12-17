import unittest
import io
import json
from threading import Event
from unittest.mock import Mock, patch
from pathlib import Path
from tempfile import TemporaryDirectory
from assistant_backend import complete, local_gguf
from prompting import POSITIVE
from assistant_backend import normalize_reply, revision_target, clean_draft, PROMPT_STYLE, live_text, german_prompt, repeated_scenes, requested_drafts, decode_reply, fit_chat
from dreamhild_workflows import (MODELS, BASE, LATENT, SD15_LATENT, SD15_PIXEL, TURBO_BASE,
                                 WORK_SIZE, output_graph, selected_height, target_size)
from test_workflows import FILES, RECIPE


class TestUpdates(unittest.TestCase):
    def test_chat_does_not_replace_or_inject_tags(self):
        for editor,draft in [
            ('', 'score_9, score_8_up\nBREAK\na red violin'),
            (POSITIVE['illsemi'] + ', old scene', 'a snowy mountain'),
            ('(score_8_up:0.7), sea cliffs', POSITIVE['ill'] + ', a lighthouse'),
        ]:
            with self.subTest(editor=editor,draft=draft):
                runtime = Mock()
                runtime.start.return_value = (Mock(), 'http://localhost', 'test')
                runtime.start.return_value[0].poll.return_value = None
                task = dict(instruction='Ein neues Motiv', drafts=[], positive=editor)
                reply = dict(action='replace',message='',drafts=[
                    dict(index=1,title='Motiv',english_prompt=draft)])
                chunk = dict(choices=[dict(delta=dict(content=json.dumps(reply)))])
                stream = 'data: '+json.dumps(chunk)+'\n'+'data: [DONE]\n'
                with patch('assistant_backend.request.build_opener') as opener:
                    opener.return_value.open.side_effect = [
                        io.BytesIO(b'{"status":"ok"}'),io.BytesIO(b'{}'),io.BytesIO(stream.encode())]
                    result = complete(None,None,[dict(role='user',content=json.dumps(task))],
                                      Event(),Mock(),runtime=runtime,model_key='pony')
                self.assertEqual(result['drafts'][0]['prompt'],draft)

    def test_reasoning_is_visible_and_separate_from_drafts_and_history(self):
        from prompt_assistant import PromptAssistant
        runtime = Mock()
        runtime.start.return_value = (Mock(), 'http://localhost', 'test')
        runtime.start.return_value[0].poll.return_value = None
        task = dict(instruction='Ein Bildprompt', drafts=[], positive='')
        message = dict(role='user', content=json.dumps(task))
        reply = dict(action='replace', message='Ein Entwurf.', drafts=[
            dict(index=1, title='Motiv', english_prompt='An empty library.')])
        deltas = [dict(reasoning_content='Test'), dict(reasoning_content='text.'),
                  dict(content=json.dumps(reply))]
        stream = ''.join('data: '+json.dumps(dict(choices=[dict(delta=d)]))+'\n' for d in deltas)
        previews = []
        with patch('assistant_backend.request.build_opener') as opener:
            opener.return_value.open.side_effect = [
                io.BytesIO(b'{"status":"ok"}'), io.BytesIO(b'{}'), io.BytesIO(stream.encode())]
            value = complete(None, None, [message], Event(), Mock(), runtime=runtime, preview=previews.append)
        self.assertIn('Test', previews[0])
        self.assertEqual(value['reasoning'], 'Testtext.')
        ui = PromptAssistant.__new__(PromptAssistant)
        ui.request_ids, ui.request_target, ui.pending_message = [], None, message
        ui.messages, ui.turns, ui.drafts = [], [], []
        ui.add_reply(value)
        self.assertIn('Testtext.', ui.transcript())
        self.assertNotIn('Testtext.', ui.messages[-1]['content'])
        self.assertEqual(ui.drafts, [('Motiv', 'An empty library.')])

    def test_system_prompt_file_and_chat_request(self):
        from prompt_assistant import read_system_prompt
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'project.txt'
            path.write_text('  Keep the copper engraving motif.  ', encoding='utf-8-sig')
            guidance = read_system_prompt(path)
            self.assertEqual(guidance, 'Keep the copper engraving motif.')
            for invalid in (b'  ', b'abc\x00def', b'\xff'):
                path.write_bytes(invalid)
                with self.assertRaises(ValueError):
                    read_system_prompt(path)

        runtime = Mock()
        runtime.start.return_value = (Mock(), 'http://localhost', 'test')
        runtime.start.return_value[0].poll.return_value = None
        for custom in ('', guidance):
            reply = dict(action='answer', message='Ja.', drafts=[])
            chunk = dict(choices=[dict(delta=dict(content=json.dumps(reply)))])
            with patch('assistant_backend.request.build_opener') as opener:
                send = opener.return_value.open
                send.side_effect = [io.BytesIO(b'{"status":"ok"}'), io.BytesIO(b'{}'),
                                    io.BytesIO(('data: '+json.dumps(chunk)+'\n').encode())]
                result = complete(None, None, [dict(role='user',content='Eine Frage')],
                                  Event(), Mock(), runtime=runtime, model_key='pony', system_prompt=custom)
                request = json.loads(send.call_args.args[0].data)
            self.assertEqual(result['action'], 'answer')
            system = request['messages'][0]
            self.assertEqual(system['role'], 'system')
            self.assertEqual(guidance in system['content'], bool(custom))
            self.assertIn(PROMPT_STYLE['pony'], system['content'])
            self.assertEqual(request['response_format']['type'], 'json_schema')

    def test_explicit_translation_uses_only_existing_translation_instruction(self):
        from assistant_backend import SYSTEM
        from unittest.mock import patch
        # Short German tags can be missed by language detection. Explicit
        # translation must not silently return the source text in that case.
        for source, masked, response, translated in [
                ('Nebel', 'Nebel', 'fog', 'fog'),
                ('Eine Frau im Regen, (weiches Licht:1.3), <lora:foo:0.7>, "Geschlossen"',
                 'Eine Frau im Regen, (weiches Licht:1.3), "DREAMHILDLITERAL0", "DREAMHILDLITERAL1"',
                 'A woman in the rain, (soft lighting:1.3), "DREAMHILDLITERAL0", "DREAMHILDLITERAL1"',
                 'A woman in the rain, (soft lighting:1.3), <lora:foo:0.7>, "Geschlossen"')]:
            with self.subTest(source=source):
                runtime = Mock()
                runtime.start.return_value = (Mock(), 'http://localhost', 'test')
                runtime.start.return_value[0].poll.return_value = None
                chunk = dict(choices=[dict(delta=dict(content=json.dumps(dict(english_prompt=response))))])
                with patch('assistant_backend.request.build_opener') as opener:
                    send = opener.return_value.open
                    send.side_effect = [io.BytesIO(b'{"status":"ok"}'), io.BytesIO(b'{}'),
                                        io.BytesIO(('data: '+json.dumps(chunk)+'\n').encode())]
                    result = complete(None, None, [dict(role='user', content='Old chat')], Event(), Mock(),
                                      runtime=runtime, model_key='pony', translations=[source],
                                      system_prompt='Custom creative instructions', force_translation=True)
                    request = json.loads(send.call_args.args[0].data)
                self.assertEqual(result, [translated])
                self.assertEqual(send.call_count, 3)  # Health, context, one completion.
                self.assertEqual(request['temperature'], 0)
                self.assertEqual(request['messages'], [
                    dict(role='system', content='Translate the image prompt into English. Preserve all visual details, syntax, weights, artist names, and quoted image lettering. Return only the translation in english_prompt.'),
                    dict(role='user', content=masked)])
                self.assertNotIn(SYSTEM, request['messages'][0]['content'])
                self.assertEqual(request['response_format']['json_schema']['name'], 'translation')

    def test_explicit_translation_protects_literal_content(self):
        from assistant_backend import protect_prompt_literals, restore_prompt_literals
        source = 'Schilder: „Bitte warten“, "Geschlossen", <lora:name:0.5>'
        masked, literals = protect_prompt_literals(source)
        self.assertNotIn('Geschlossen', masked)
        self.assertNotIn('Bitte warten', masked)
        self.assertNotIn('<lora:', masked)
        self.assertEqual(restore_prompt_literals(
            'Signs: "DREAMHILDLITERAL0", DREAMHILDLITERAL1, "DREAMHILDLITERAL2"', literals),
            'Signs: „Bitte warten“, "Geschlossen", <lora:name:0.5>')
        for damaged in [
            'Signs: "DREAMHILDLITERAL0", "Closed", "DREAMHILDLITERAL2"',
            'Signs: "DREAMHILDLITERAL0", "DREAMHILDLITERAL1", "DREAMHILDLITERAL1", "DREAMHILDLITERAL2"',
        ]:
            with self.assertRaises(ValueError):
                restore_prompt_literals(damaged, literals)

    def test_automatic_translation_still_skips_english_drafts(self):
        runtime = Mock()
        runtime.start.return_value = (Mock(), 'http://localhost', 'test')
        runtime.start.return_value[0].poll.return_value = None
        original = 'An orange sailboat on a quiet lake.'
        with patch('assistant_backend.request.build_opener') as opener:
            send = opener.return_value.open
            send.side_effect = [io.BytesIO(b'{"status":"ok"}'), io.BytesIO(b'{}')]
            result = complete(None, None, [], Event(), Mock(), runtime=runtime, translations=[original])
        self.assertEqual(result, [original])
        self.assertEqual(send.call_count, 2)

    def test_editor_translation_only_applies_successful_unchanged_source(self):
        from prompt_assistant import PromptAssistant, EditorTranslation
        from app import App
        original = 'Nebel'
        app = Mock()
        app.prompt.get.return_value = original
        App.translate_prompt(app)
        app.open_assistant.assert_not_called()
        app.get_assistant.assert_called_once_with()
        app.get_assistant.return_value.translate_editor.assert_called_once_with(original)
        app.reset_mock()
        app.prompt.get.return_value = '  '
        App.translate_prompt(app)
        app.open_assistant.assert_not_called()
        app.get_assistant.return_value.translate_editor.assert_not_called()

        assistant = Mock()
        assistant.working = False
        PromptAssistant.translate_editor(assistant, original)
        assistant.start_worker.assert_called_once_with([], None, EditorTranslation(original))
        assistant.working = True
        assistant.start_worker.reset_mock()
        PromptAssistant.translate_editor(assistant, original)
        assistant.start_worker.assert_not_called()
        assistant.cancel = Event()
        assistant.app.prompt.get.return_value = original
        PromptAssistant.finish_editor_translation(assistant, original, ['fog'])
        assistant.apply_prompts.assert_called_once_with(False, ['fog'])
        for changed, cancelled, result in [(True, False, ['fog']), (False, True, ['fog']),
                                            (False, False, ['']), (False, False, []),
                                            (False, False, ['fog', 'mist'])]:
            with self.subTest(changed=changed, cancelled=cancelled, result=result):
                assistant.apply_prompts.reset_mock()
                assistant.app.prompt.get.return_value = 'edited' if changed else original
                assistant.cancel.clear()
                if cancelled:
                    assistant.cancel.set()
                PromptAssistant.finish_editor_translation(assistant, original, result)
                assistant.apply_prompts.assert_not_called()

    def test_local_gguf_validates_file_and_resolves_split_model(self):
        with TemporaryDirectory() as folder:
            first = Path(folder) / 'model-00001-of-00002.gguf'
            second = Path(folder) / 'model-00002-of-00002.gguf'
            first.write_bytes(b'GGUF' + (3).to_bytes(4, 'little') +
                              (1).to_bytes(8, 'little') + bytes(8))
            with self.assertRaises(ValueError):
                local_gguf(first)
            second.write_bytes(first.read_bytes())
            self.assertEqual(local_gguf(second), first.resolve())
            first.write_bytes(b'wrong format')
            with self.assertRaises(ValueError):
                local_gguf(second)

    def test_checkpoint_guidance_and_echo(self):
        self.assertEqual(MODELS.keys(), PROMPT_STYLE.keys())
        name = MODELS['pony']
        body = 'score_9\nBREAK\nrain, wet platform'
        for prefix in (name + ', ', 'CyberRealistic Pony: ', ''):
            self.assertEqual(clean_draft(prefix + body, name), body)
        self.assertEqual(clean_draft('forest, '+name+', moonlight',name),'forest, moonlight')
        self.assertEqual(clean_draft('A sign reads "CyberRealistic Pony".', name), 'A sign reads "CyberRealistic Pony".')

    def test_live_text_and_prompt_language(self):
        self.assertEqual(live_text('{"message":"Hier ist der Entw'), 'Hier ist der Entw')
        self.assertEqual(live_text('{"message":"Ja","action":"answer","drafts":[]}'), 'Ja')
        self.assertTrue(german_prompt('Ein altes Haus im dunklen Wald'))
        self.assertFalse(german_prompt('A tram passes a sign reading "Eine schöne Straße".'))

    def test_repeated_scenes_ignore_required_quality_tags(self):
        prefix='score_9, score_8_up, score_7_up'
        scenes=['a clockmaker stands in the empty railway station under a red moon',
                'a clockmaker stands in the empty railway station under a red moon!',
                'a translucent whale swims above the houses']
        rows=[dict(index=i,english_prompt=prefix+', '+scene) for i,scene in enumerate(scenes,1)]
        self.assertEqual(repeated_scenes(rows,prefix),[2])

    def test_shared_openings_allow_different_endings(self):
        source = 'A lighthouse keeper folds paper cranes on the stairs of a lighthouse'
        rows = [dict(index=i, english_prompt=source+ending) for i,ending in enumerate(
            (' while waves strike the beach under a bank of thick fog.',
             ' and the long wings twitch as the sound of the bell echoes below.'),1)]
        self.assertEqual(repeated_scenes(rows,source),[])
        self.assertEqual(repeated_scenes(rows),[])

    def test_near_identical_complete_drafts(self):
        scene = ('A lighthouse keeper folds paper cranes on the spiral stairs while the tide rises '
                 'against the walls below and a storm gathers over the bay.')
        rows = [dict(index=i, english_prompt=text) for i,text in enumerate((
            scene, scene + ' Slowly.', scene.split(' while')[0]),1)]
        self.assertEqual(repeated_scenes(rows),[2])

    def test_requested_number_of_drafts(self):
        self.assertEqual(requested_drafts('Ein einzelner Bildprompt für eine surreale Szene.'),1)
        self.assertEqual(requested_drafts('Gib mir zehn phantasievolle Prompts.'),10)
        self.assertEqual(requested_drafts('Give me 4 creative image prompts.'),4)
        self.assertIsNone(requested_drafts('Warum hast du drei Prompts erstellt?'))
        self.assertEqual(requested_drafts('Gib mir fünf phantasievolle Variationen meines Motivs.'),5)
        self.assertEqual(requested_drafts('Give me 4 more ideas.'),4)
        self.assertEqual(requested_drafts('Entwirf eine Szene in drei Varianten.', direct=True), 3)
        self.assertEqual(requested_drafts('Please design two detailed scenes.', direct=True), 2)
        self.assertIsNone(requested_drafts('Was macht eine Szene interessant?', direct=True))

    def test_keep_only_complete_drafts(self):
        partial = '{"message":"","action":"edit","drafts":[{"index":8,"title":"A","english_prompt":"A train."},{"index":9,"title":"B","english_prompt":"A'
        result = decode_reply(partial, 'length')
        self.assertEqual(result['action'],'replace')
        self.assertEqual(result['drafts'],[dict(index=1,title='A',english_prompt='A train.')])
        with self.assertRaises(ValueError):
            decode_reply(partial[:55], 'length')

    def test_smaller_context(self):
        items = [dict(role='system',content='S'),dict(role='user',content='Q')]
        self.assertEqual(fit_chat(items,None,2048)[1],768)
        def fetch(path,data,timeout):
            return dict(prompt='test',tokens=list(range(100)))
        with self.assertRaises(ValueError):
            fit_chat(items,fetch,128)

    def test_explicit_revision_target(self):
        drafts = [('Titel', 'Motiv')] * 10
        self.assertEqual(revision_target('Ändere ausschließlich Entwurf 7.', drafts), 7)
        self.assertIsNone(revision_target('Überarbeite Entwurf 2 und 7.', drafts))
        self.assertIsNone(revision_target('Was passiert in Bild 7?', drafts))
        with self.assertRaises(ValueError):
            revision_target('Ändere Bild 11.', drafts)

    def test_partial_series_edit(self):
        rows = [dict(index=i,title=str(i),prompt='Motiv '+str(i)) for i in (7,2)]
        result = normalize_reply(dict(action='edit',drafts=rows),range(1,11))
        self.assertEqual(result['action'],'edit')
        self.assertEqual(result['drafts'],[rows[1],rows[0]])
        result = normalize_reply(dict(action='edit',drafts=[dict(rows[0],index=99)]),{7},target=7)
        self.assertEqual(result['drafts'],[rows[0]])
        self.assertEqual(result['action'],'edit')

    def test_wrong_numbers_preserve_every_prompt_in_order(self):
        for numbers in ([3],[1,3],[2,2],[0,1],[None,2],[-1,0],[1,'2']):
            for action in ('edit','replace','answer'):
                with self.subTest(numbers=numbers,action=action):
                    rows = [dict(index=n,title='Titel',prompt=f'Motiv {i}') for i,n in enumerate(numbers)]
                    result = normalize_reply(dict(action=action,drafts=rows,message='Text'),{1,2})
                    self.assertEqual(result['action'],'replace')
                    self.assertEqual(result['message'],'Text')
                    self.assertEqual(result['drafts'],[dict(r,index=i) for i,r in enumerate(rows,1)])
                    self.assertEqual([r['index'] for r in rows],numbers)

    def test_streamed_edit_outside_series_is_recovered_locally(self):
        runtime = Mock()
        runtime.start.return_value = (Mock(), 'http://localhost', 'test')
        runtime.start.return_value[0].poll.return_value = None
        task = dict(instruction='Weitere Motive',drafts=[dict(index=1),dict(index=2)])
        reply = dict(action='edit',message='',drafts=[
            dict(index=3,title='Nacht',english_prompt='A train in the rain at midnight.'),
            dict(index=7,title='Morgen',english_prompt='The sun rises over a mountain lake.')])
        content = json.dumps(reply)
        chunks = [dict(choices=[dict(delta=dict(content=part))])
                  for part in (content[:40], content[40:])]
        stream = ''.join('data: '+json.dumps(chunk)+'\n' for chunk in chunks)+'data: [DONE]\n'
        with patch('assistant_backend.request.build_opener') as opener:
            http = opener.return_value
            http.open.side_effect = [io.BytesIO(b'{"status":"ok"}'),io.BytesIO(b'{}'),io.BytesIO(stream.encode())]
            result = complete(None,None,[dict(role='user',content=json.dumps(task))],
                              Event(),lambda _:None,runtime=runtime)
            self.assertEqual(http.open.call_count,3)  # health, context and one completion
        self.assertEqual(result['action'],'replace')
        self.assertEqual([r['index'] for r in result['drafts']],[1,2])
        self.assertEqual([r['prompt'] for r in result['drafts']],
                         [r['english_prompt'] for r in reply['drafts']])

    def test_reply_without_prompts_preserves_text(self):
        result = normalize_reply(dict(action='edit',drafts=[],message='An explanation'),{1})
        self.assertEqual(result,dict(action='answer',drafts=[],message='An explanation'))

    def test_sd15_working_size_and_weights(self):
        recipe=dict(RECIPE,model='photon',width=432,height=768)
        files=dict(FILES,esrplus2='2x',esrplus4='4x',ultra='final.pth')
        target=selected_height(SD15_PIXEL,'2160 px Höhe',432,768)
        self.assertEqual(target_size(432,768,target),(1215,2160))
        graph=output_graph(recipe,'saved.png',files,'esrplus',target,True,method=SD15_PIXEL)
        self.assertEqual(graph['20']['inputs']['model_name'],'2x')
        self.assertEqual(graph['55']['inputs']['model_name'],'final.pth')
        self.assertEqual(graph['56']['inputs']['upscale_model'],['55',0])
        self.assertEqual(graph['50']['inputs']['width'],864)
        self.assertEqual(graph['54']['inputs']['width'],1215)
        graph=output_graph(recipe,'saved.png',files,'esrplus',target,True,method=SD15_LATENT)
        self.assertEqual(graph['20']['inputs']['model_name'],'2x')
        self.assertEqual(graph['15']['inputs']['scale_by'],2)
        self.assertEqual(selected_height(TURBO_BASE,'2160 px Höhe',432,768),0)
        self.assertEqual(selected_height(SD15_PIXEL,WORK_SIZE,432,768),1536)

    def test_model_sampler_in_sdxl_hires(self):
        for key in ('real','jug','ill','pony','illsemi'):
            graph=output_graph(dict(RECIPE,model=key),'base.png',FILES,'lanczos',2160,True,method=LATENT)
            node=graph['16']['inputs']
            self.assertEqual((node['cfg'],node['sampler_name'],node['scheduler']),BASE[key][1:4])
