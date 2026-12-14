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
from dreamhild_workflows import (MODELS, BASE, LATENT, SD15_LATENT, SD15_PIXEL, TURBO_BASE, SHORT_EDGE,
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
        name = MODELS['ponyrealism']
        body = 'score_9\nBREAK\nrain, wet platform'
        for prefix in (name + ', ', 'Pony Realism: ', ''):
            self.assertEqual(clean_draft(prefix + body, name), body)
        self.assertEqual(clean_draft('forest, '+name+', moonlight',name),'forest, moonlight')
        self.assertEqual(clean_draft('A sign reads "Pony Realism".', name), 'A sign reads "Pony Realism".')

    def test_live_text_and_prompt_language(self):
        self.assertEqual(live_text('{"message":"Hier ist der Entw'), 'Hier ist der Entw')
        self.assertEqual(live_text('{"message":"Ja","action":"answer","drafts":[]}'), 'Ja')
        self.assertTrue(german_prompt('Ein altes Haus im dunklen Wald'))
        self.assertFalse(german_prompt('A tram passes a sign reading "Eine schöne Straße".'))

    def test_repeated_scenes_ignore_required_quality_tags(self):
        prefix='score_9, score_8_up, score_7_up'
        scenes=['a clockmaker stands in the empty railway station under a red moon',
                'a clockmaker stands in the empty railway station under a blue moon',
                'a translucent whale swims above the houses']
        rows=[dict(index=i,english_prompt=prefix+', '+scene) for i,scene in enumerate(scenes,1)]
        self.assertEqual(repeated_scenes(rows,prefix),[2])

    def test_repeated_scene_openings_survive_source_prompt_filter(self):
        source = 'A lighthouse keeper folds paper cranes on the stairs of a lighthouse'
        rows = [dict(index=i, english_prompt=source+ending) for i,ending in enumerate(
            (' while waves strike the beach under a bank of thick fog.',
             ' and the long wings twitch as the sound of the bell echoes below.'),1)]
        self.assertEqual(repeated_scenes(rows,source),[2])

    def test_requested_number_of_drafts(self):
        self.assertEqual(requested_drafts('Ein einzelner Bildprompt für eine surreale Szene.'),1)
        self.assertEqual(requested_drafts('Gib mir zehn phantasievolle Prompts.'),10)
        self.assertEqual(requested_drafts('Give me 4 creative image prompts.'),4)
        self.assertIsNone(requested_drafts('Warum hast du drei Prompts erstellt?'))
        self.assertEqual(requested_drafts('Gib mir fünf phantasievolle Variationen meines Motivs.'),5)
        self.assertEqual(requested_drafts('Give me 4 more ideas.'),4)

    def test_twenty_drafts_continue_after_token_limit(self):
        def row(i):
            return dict(index=i,title=f'Motiv {i}',english_prompt=f'A copper key marked {i}.')

        def stream(indices, cut=False):
            body = json.dumps(dict(action='replace', message='', drafts=[row(i) for i in indices]))
            if cut:
                body = body[:-2] + ',{"index":99,"title":"unfinished'
            chunk = dict(choices=[dict(delta=dict(content=body), finish_reason='length' if cut else 'stop')])
            return io.BytesIO(('data: '+json.dumps(chunk)+'\ndata: [DONE]\n').encode())

        runtime = Mock()
        runtime.start.return_value = (Mock(), 'http://localhost', 'test')
        runtime.start.return_value[0].poll.return_value = None
        task = dict(instruction='Erstelle zwanzig Bildprompts.', drafts=[], positive='Etchings')
        status, preview = Mock(), Mock()
        with patch('assistant_backend.request.build_opener') as opener:
            send = opener.return_value.open
            send.side_effect = [io.BytesIO(b'{"status":"ok"}'),io.BytesIO(b'{}'),
                                stream(range(1,13),cut=True), stream((12,13,14,15,16)),
                                stream(range(17,21))]
            result = complete(None, None, [dict(role='user',content=json.dumps(task))], Event(), status,
                              runtime=runtime, system_prompt='Use copper.', preview=preview)
            pages = [json.loads(call.args[0].data) for call in send.call_args_list[3:]]
        self.assertEqual(len(pages), 2)
        for page, first, last in zip(pages,(13,17),(17,20)):
            self.assertIn('Use copper.', page['messages'][0]['content'])
            args = json.loads(page['messages'][-1]['content'])
            self.assertEqual(args['instruction'], task['instruction'])
            self.assertEqual(args['positive'], 'Etchings')
            self.assertEqual(args['next_indices'], list(range(first,last+1)))
            self.assertEqual(args['completed_titles'], [row(i)['title'] for i in range(1,first)])
        self.assertFalse(result['partial'])
        self.assertEqual(result['action'], 'replace')
        self.assertEqual(result['message'], '')
        self.assertEqual([r['index'] for r in result['drafts']],list(range(1,21)))
        self.assertEqual([r['prompt'] for r in result['drafts']], [row(i)['english_prompt'] for i in range(1,21)])
        self.assertIn('Motiv 1', preview.call_args.args[0])

    def test_continuation_keeps_finished_rows_on_failure_or_no_progress(self):
        from assistant_backend import finish_counted_series
        row = dict(index=1,title='Nacht',english_prompt='Night train.')
        first = dict(action='replace',message='',drafts=[row])
        for page in [Mock(return_value=first),Mock(side_effect=OSError('offline'))]:
            result = finish_counted_series(first, 20, page, Mock(), Event())
            self.assertTrue(result['partial'])
            self.assertEqual(result['drafts'], [row])
            self.assertIn('20', result['message'])
            page.assert_called_once()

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
        target=selected_height(SD15_PIXEL,SHORT_EDGE,432,768)
        self.assertEqual(target_size(432,768,target),(2160,3840))
        graph=output_graph(recipe,'saved.png',files,'esrplus',target,True,method=SD15_PIXEL)
        self.assertEqual(graph['20']['inputs']['model_name'],'2x')
        self.assertEqual(graph['55']['inputs']['model_name'],'final.pth')
        self.assertEqual(graph['56']['inputs']['upscale_model'],['55',0])
        self.assertEqual(graph['50']['inputs']['width'],864)
        self.assertEqual(graph['54']['inputs']['width'],2160)
        graph=output_graph(recipe,'saved.png',files,'esrplus',target,True,method=SD15_LATENT)
        self.assertEqual(graph['20']['inputs']['model_name'],'4x')
        self.assertEqual(graph['15']['inputs']['scale_by'],2)
        self.assertEqual(selected_height(TURBO_BASE,SHORT_EDGE,432,768),0)
        self.assertEqual(selected_height(SD15_PIXEL,WORK_SIZE,432,768),1536)

    def test_model_sampler_in_sdxl_hires(self):
        for key in ('real','jug','ill','pony','illsemi'):
            graph=output_graph(dict(RECIPE,model=key),'base.png',FILES,'lanczos',2160,True,method=LATENT)
            node=graph['16']['inputs']
            self.assertEqual((node['cfg'],node['sampler_name'],node['scheduler']),BASE[key][1:4])
