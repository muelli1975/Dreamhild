import unittest
from prompting import EXAMPLES, NEGATIVE, positive
from dreamhild_workflows import MODELS, base_graph


class Prompts(unittest.TestCase):
    def test_existing_scores_and_weighted_tags(self):
        text = 'score_9, (score_8_up:1.2), old camera'
        self.assertEqual(positive('pony',text), 'score_7_up, ' + text)
        self.assertEqual(positive('pony',text,False),text)
        self.assertEqual(positive('semi11',''),'')

    def test_sampler_receives_exact_pair_even_for_empty_negative(self):
        for model in MODELS:
            for _,pos,neg,_,_ in EXAMPLES[model]:
                for negative in (neg, ''):
                    recipe = dict(width=1216,height=832,model=model,seed=12,
                                  positive=positive(model,pos,False),negative=negative)
                    graph = base_graph(recipe,dict(checkpoint='local.safetensors',z_model='z',z_text='qwen',z_vae='ae'))
                    self.assertEqual(graph['3']['inputs']['text'],pos)
                    if model=='z':
                        self.assertEqual(graph['4']['class_type'],'ConditioningZeroOut')
                    else:
                        self.assertEqual(graph['4']['inputs']['text'],negative)
            self.assertIn(model,NEGATIVE)
