import unittest
from prompting import EXAMPLES, NEGATIVE, POSITIVE
from dreamhild_workflows import DISTILLED, MODELS, base_graph


class Prompts(unittest.TestCase):
    def test_selected_example_prompts(self):
        self.assertEqual(set(EXAMPLES),set(MODELS))
        for key,ids in {'perfect':[151973193,141978165,149158817],
                        'cyberxl':[126836873,126837437,126837451],
                        'ponysemi':[126529099,126529098,126602346]}.items():
            self.assertEqual([it['id'] for it in EXAMPLES[key]],ids)
            for item in EXAMPLES[key]:
                self.assertNotRegex(item['positive']+item['negative'],r'(?i)<lora:|embedding:|urn:air:')
        landscape,parasol,forest = EXAMPLES['perfect']
        self.assertTrue(landscape['positive'].startswith('The image is of a Japanese style building.'))
        self.assertNotIn('source character',landscape['positive'])
        self.assertIn('(pink parasol:2)',parasol['positive'])
        self.assertNotRegex(parasol['positive'],r'(?i)lightrider|yui_amane|Korean_female')
        self.assertIn('\nBREAK\n',forest['positive'])
        self.assertNotIn('_sidn3y_sw4nson_',forest['positive'])
        self.assertTrue(all(i['negative'] for i in EXAMPLES['perfect']))
        self.assertEqual([it['id'] for it in EXAMPLES['rev']], [506097,506103,506110])
        self.assertEqual([it['id'] for it in EXAMPLES['rv']], [1804580,46673993,66625434])
        for key, items in EXAMPLES.items():
            self.assertEqual(len(items),3)
            self.assertEqual(len({item['id'] for item in items}),3)
            for language in ('de','en'):
                titles=[item['title'][language] for item in items]
                self.assertEqual(len(set(titles)),3,key)
                self.assertTrue(all(title.strip() and '\n' not in title for title in titles), key)
            for item in items:
                self.assertTrue(item['positive'].strip())
                self.assertNotIn('Steps:',item['positive']+item['negative'])
                if key in DISTILLED:
                    self.assertEqual(item['negative'],'')
                self.assertNotIn('url',item)
                self.assertNotIn('https://',item['positive']+item['negative'])
        self.assertEqual([i['id'] for i in EXAMPLES['zanime']], [1,3,7])
        self.assertEqual([i['id'] for i in EXAMPLES['dream']], [1777043,1778547,1778544])

    def test_dream_embeddings_and_model_negatives(self):
        from storage import CAT
        from pathlib import Path
        import re
        checkpoint,*embeddings=CAT['dream']
        self.assertTrue(checkpoint['path'].startswith('models/checkpoints/'))
        self.assertEqual({e['path'] for e in embeddings},
                         {'models/embeddings/BadDream.pt','models/embeddings/UnrealisticDream.pt'})
        names={Path(e['path']).stem for e in embeddings}
        for item in embeddings:
            self.assertEqual(len(bytes.fromhex(item['sha256'])),32)
            self.assertIn('huggingface.co/Lykon/DreamShaper/resolve/',item['url'])
        for key in MODELS:
            for text in [NEGATIVE[key],*(it['negative'] for it in EXAMPLES[key])]:
                self.assertNotIn('lazyneg',text.lower())
                self.assertEqual(set(re.findall(r'embedding:(\w+)',text)),names if key=='dream' else set())
        self.assertEqual(NEGATIVE['dream'],'embedding:BadDream, (embedding:UnrealisticDream:1.2)')
        self.assertEqual(NEGATIVE['rv'],EXAMPLES['rv'][0]['negative'])
        self.assertTrue(NEGATIVE['real'].endswith('open mouth)'))
        self.assertTrue(NEGATIVE['pony'].startswith('score_6, score_5, score_4,'))
        self.assertEqual(NEGATIVE['jug'],'')
        self.assertEqual(NEGATIVE['alb'],'')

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
        self.assertEqual((POSITIVE['perfect'], NEGATIVE['perfect']), ('', ''))
        self.assertEqual(POSITIVE['ponysemi'], POSITIVE['pony'])
        self.assertEqual(NEGATIVE['ponysemi'], 'score_6, score_5, score_4, lowres, worst quality, low quality, bad anatomy, bad hands, jpeg artifacts, extra digits, censored')
        self.assertTrue(NEGATIVE['cyberxl'].startswith('cartoon, illustration, anime, painting'))
        for key in MODELS:
            self.assertEqual('score_' in POSITIVE[key], key in ('pony', 'ponyrealism', 'ponysemi'))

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
