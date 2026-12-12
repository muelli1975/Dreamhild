import unittest
from example_gallery import GALLERY, load_preview
from prompting import example_groups, NEGATIVE, POSITIVE, expose_saved_tags
from dreamhild_workflows import DISTILLED, MODELS, base_graph


class Prompts(unittest.TestCase):
    def test_selected_gallery_images(self):
        self.assertEqual(set(GALLERY),set(MODELS))
        self.assertEqual([it['id'] for it in GALLERY['rev']], [506097,506103,506110])
        self.assertEqual([it['id'] for it in GALLERY['rv']], [1804580,46673993,66625434])
        for key, items in GALLERY.items():
            self.assertEqual(len(items),3)
            self.assertEqual(len({item['id'] for item in items}),3)
            for item in items:
                self.assertTrue(item['positive'].strip())
                self.assertNotIn('Steps:',item['positive']+item['negative'])
                if key in DISTILLED:
                    self.assertEqual(item['negative'],'')
                self.assertTrue(item['url'].startswith('https://huggingface.co/SeeSee21/Z-Anime/' if key=='zanime'
                                                       else 'https://image.civitai.com/'))
        self.assertEqual([i['id'] for i in GALLERY['zanime']], [1,3,7])
        self.assertEqual([i['id'] for i in GALLERY['dream']], [1777043,1778547,1778544])

    def test_gallery_works_offline_after_first_load(self):
        from io import BytesIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from PIL import Image
        data = BytesIO()
        Image.new('RGB',(800,1200),'green').save(data,format='PNG')
        with TemporaryDirectory() as root, patch('example_gallery.urlopen',return_value=BytesIO(data.getvalue())) as get:
            for _ in range(2):
                image = load_preview(Path(root),'dream',GALLERY['dream'][0])
                self.assertEqual(image.size,(640,960))
            get.assert_called_once()

    def test_model_defaults_and_saved_tags(self):
        for key in MODELS:
            self.assertEqual('score_' in POSITIVE[key], key in ('pony', 'ponyrealism'))
        old=dict(prompt='(score_8_up:1.2), old camera',auto_tags=True)
        expose_saved_tags(old,'pony')
        self.assertEqual(old,dict(prompt='score_9, score_7_up, (score_8_up:1.2), old camera'))
        expose_saved_tags(old,'pony')
        self.assertEqual(old['prompt'].count('score_9'),1)

    def test_sampler_receives_exact_pair_even_for_empty_negative(self):
        for model in MODELS:
            entries = [item for _, group in example_groups(model) for item in group]
            self.assertGreaterEqual(len(entries), 2)
            for _,pos,neg,_,_ in entries:
                for negative in (neg, ''):
                    recipe = dict(width=1216,height=832,model=model,seed=12,
                                  positive=pos,negative=negative)
                    graph = base_graph(recipe,dict(flux_text='qwen',flux_model='flux',flux_vae='vae',checkpoint='local.safetensors',z_model='z',z_text='qwen',z_vae='ae'))
                    if model == 'ponyrealism':
                        self.assertEqual(graph['3']['class_type'], 'ConditioningConcat')
                        sections = [graph[graph['3']['inputs'][name][0]]['inputs']['text']
                                    for name in ('conditioning_to','conditioning_from')]
                        self.assertEqual(sections, [section.strip() for section in pos.split('BREAK')])
                        self.assertEqual(graph['2']['inputs']['stop_at_clip_layer'], -2)
                    else:
                        self.assertEqual(graph['3']['inputs']['text'],pos)
                    if model in DISTILLED:
                        self.assertEqual(graph['4']['class_type'],'ConditioningZeroOut')
                    else:
                        self.assertEqual(graph['4']['inputs']['text'],negative)
            self.assertIn(model,NEGATIVE)
