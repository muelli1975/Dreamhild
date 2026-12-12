import unittest
from prompting import example_groups, NEGATIVE, POSITIVE, expose_saved_tags
from dreamhild_workflows import DISTILLED, MODELS, base_graph


class Prompts(unittest.TestCase):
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
