import unittest
from prompting import EXAMPLES, NEGATIVE, POSITIVE
from dreamhild_workflows import DISTILLED, MODELS, base_graph


class Prompts(unittest.TestCase):
    def test_selected_example_prompts(self):
        self.assertEqual(set(EXAMPLES),set(MODELS))
        self.assertEqual([it['id'] for it in EXAMPLES['rev']], [506097,506103,506110])
        self.assertEqual([it['id'] for it in EXAMPLES['rv']], [1804580,46673993,66625434])
        for key, items in EXAMPLES.items():
            self.assertEqual(len(items),3)
            self.assertEqual(len({item['id'] for item in items}),3)
            for item in items:
                self.assertTrue(item['positive'].strip())
                self.assertNotIn('Steps:',item['positive']+item['negative'])
                if key in DISTILLED:
                    self.assertEqual(item['negative'],'')
                self.assertNotIn('url',item)
                self.assertNotIn('https://',item['positive']+item['negative'])
        self.assertEqual([i['id'] for i in EXAMPLES['zanime']], [1,3,7])
        self.assertEqual([i['id'] for i in EXAMPLES['dream']], [1777043,1778547,1778544])

    def test_pony_realism_default_separates_scores(self):
        positive=POSITIVE['ponyrealism']+'a clock'
        graph=base_graph(dict(model='ponyrealism',width=1216,height=832,positive=positive,
                              negative='',seed=1),'example.safetensors')
        self.assertEqual(graph['3']['class_type'],'ConditioningConcat')
        sections=[graph[graph['3']['inputs'][name][0]]['inputs']['text']
                  for name in ('conditioning_to','conditioning_from')]
        self.assertEqual(sections,[part.strip() for part in positive.split('BREAK')])
        self.assertEqual(graph['2']['inputs']['stop_at_clip_layer'],-2)

    def test_model_defaults(self):
        for key in MODELS:
            self.assertEqual('score_' in POSITIVE[key], key in ('pony', 'ponyrealism'))

    def test_sampler_receives_exact_pair_even_for_empty_negative(self):
        for model in MODELS:
            for item in EXAMPLES[model]:
                pos,neg=item['positive'],item['negative']
                for negative in (neg, ''):
                    recipe = dict(width=1216,height=832,model=model,seed=12,
                                  positive=pos,negative=negative)
                    graph = base_graph(recipe,dict(flux_text='qwen',flux_model='flux',flux_vae='vae',checkpoint='local.safetensors',z_model='z',z_text='qwen',z_vae='ae'))
                    self.assertEqual(graph['3']['inputs']['text'],pos)
                    if model in DISTILLED:
                        self.assertEqual(graph['4']['class_type'],'ConditioningZeroOut')
                    else:
                        self.assertEqual(graph['4']['inputs']['text'],negative)
            self.assertIn(model,NEGATIVE)
