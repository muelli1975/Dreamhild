import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from assistant_backend import current_prefix, local_gguf
from prompting import POSITIVE
from assistant_backend import apply_reply, revision_target, clean_draft, PROMPT_STYLE, live_text, german_prompt, repeated_scenes, requested_drafts, creative_guidance
from dreamhild_workflows import (MODELS, BASE, LATENT, SD15_LATENT, SD15_PIXEL, TURBO_BASE, SHORT_EDGE,
                                 WORK_SIZE, output_graph, selected_height, target_size)
from test_workflows import FILES, RECIPE


class TestUpdates(unittest.TestCase):
    def test_shared_chat_uses_current_quality_tags(self):
        body = 'a violin maker repairing a red violin, snow outside'
        pony = POSITIVE['ponyrealism'] + body
        self.assertEqual(current_prefix(pony, ''), body)
        self.assertEqual(current_prefix(POSITIVE['pony'] + '\n' + body, ''), body)
        self.assertEqual(current_prefix(body, POSITIVE['ponyrealism']), pony)
        self.assertEqual(current_prefix(pony, POSITIVE['pony']), POSITIVE['pony'] + ', ' + body)
        custom = '(score_8_up:0.7), score_9\nBREAK\n'
        self.assertEqual(current_prefix(pony, custom + 'old scene'), custom + body)
        self.assertEqual(current_prefix(pony, POSITIVE['ill']), POSITIVE['ill'] + ', ' + body)
        sign = 'a sign reading "score_9 BREAK"'
        self.assertEqual(current_prefix(sign, ''), sign)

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

    def test_creative_brief_directions(self):
        guide = creative_guidance('Gib mir zehn Bildideen.', 10)
        cues = guide.split('\n- ')[1:]
        self.assertEqual(len(set(cues)),10)
        self.assertFalse(creative_guidance('Übersetze diese drei Ideen.', 3))
        self.assertFalse(creative_guidance('Warum ähneln sich die Variationen?', None))
        self.assertFalse(creative_guidance('Entferne das rote Schild.', None))


    def test_explicit_revision_target(self):
        drafts = [('Titel', 'Motiv')] * 10
        self.assertEqual(revision_target('Ändere ausschließlich Entwurf 7.', drafts), 7)
        self.assertIsNone(revision_target('Überarbeite Entwurf 2 und 7.', drafts))
        self.assertIsNone(revision_target('Was passiert in Bild 7?', drafts))
        with self.assertRaises(ValueError):
            revision_target('Ändere Bild 11.', drafts)

    def test_partial_series_edit(self):
        rows=[dict(index=i,title=str(i),prompt='Motiv '+str(i)) for i in range(1,11)]
        drafts=apply_reply([],dict(action='replace',drafts=rows))
        edit=dict(rows[6],prompt='Neues Motiv')
        result=apply_reply(drafts,dict(action='edit',drafts=[edit]))
        self.assertEqual([i for i in range(10) if drafts[i]!=result[i]],[6])
        with self.assertRaises(ValueError):
            apply_reply(drafts,dict(action='edit',drafts=[dict(edit,index=11)]))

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
        for key in ('real','jug','ill','pony','semi11'):
            graph=output_graph(dict(RECIPE,model=key),'base.png',FILES,'lanczos',2160,True,method=LATENT)
            node=graph['16']['inputs']
            self.assertEqual((node['cfg'],node['sampler_name'],node['scheduler']),BASE[key][1:4])
