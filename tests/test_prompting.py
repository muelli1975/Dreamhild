import unittest
from urllib.parse import urlsplit
from prompting import NEGATIVE, POSITIVE
from dreamhild_workflows import DISTILLED, MODELS, base_graph


class Prompts(unittest.TestCase):
    def test_defaults_cover_all_checkpoints(self):
        self.assertEqual(set(POSITIVE),set(MODELS))
        self.assertEqual(set(NEGATIVE),set(MODELS))
        for key in ('dreamxl', 'zavy'):
            self.assertEqual((POSITIVE[key], NEGATIVE[key]), ('', ''))
        for key in DISTILLED:
            self.assertEqual(NEGATIVE[key],'')

    def test_dream_embeddings_and_model_negatives(self):
        from storage import CAT
        from pathlib import Path
        import re
        checkpoint,*embeddings=CAT['dream']
        self.assertTrue(checkpoint['path'].startswith('models/checkpoints/'))
        self.assertEqual({e['path'] for e in embeddings},
                         {'models/embeddings/BadDream.pt','models/embeddings/UnrealisticDream.pt'})
        self.assertEqual({Path(e['path']).stem for e in embeddings}, {'BadDream','UnrealisticDream'})
        for item in embeddings:
            self.assertEqual(len(bytes.fromhex(item['sha256'])),32)
            self.assertIn('huggingface.co/Lykon/DreamShaper/resolve/',item['url'])
        for key,text in NEGATIVE.items():
            self.assertNotIn('lazyneg',text.lower())
            self.assertEqual(set(re.findall(r'embedding:(\w+)',text)),{'BadDream'} if key=='dream' else set())
        self.assertEqual(NEGATIVE['dream'],'embedding:BadDream')
        self.assertTrue(NEGATIVE['rv'].startswith('(deformed iris, deformed pupils'))
        self.assertTrue(NEGATIVE['real'].endswith('open mouth)'))
        self.assertTrue(NEGATIVE['pony'].startswith('score_6, score_5, score_4,'))
        self.assertEqual(NEGATIVE['jug'],'')
        self.assertEqual(NEGATIVE['alb'],'')

    def test_pony_realism_default_separates_scores(self):
        positive=POSITIVE['ponyrealism']+'a clock'
        graph=base_graph(dict(model='ponyrealism',width=1216,height=832,positive=positive,
                              negative='',seed=1),'local.safetensors')
        self.assertEqual(graph['3']['class_type'],'ConditioningConcat')
        sections=[graph[graph['3']['inputs'][name][0]]['inputs']['text']
                  for name in ('conditioning_to','conditioning_from')]
        self.assertEqual(sections,[part.strip() for part in positive.split('BREAK')])
        self.assertEqual(graph['2']['inputs']['stop_at_clip_layer'],-2)

    def test_model_defaults(self):
        self.assertEqual((POSITIVE['perfect'], NEGATIVE['perfect']), ('', ''))
        self.assertEqual(POSITIVE['ponysemi'], POSITIVE['pony'])
        self.assertEqual(POSITIVE['illsemi'], 'masterpiece, best quality, high quality, ultra-detailed')
        self.assertEqual(NEGATIVE['illsemi'], '(worst quality:1.2), (low quality:1.2), lowres, bad anatomy, bad hands')
        self.assertEqual(NEGATIVE['ponysemi'], 'score_6, score_5, score_4, lowres, worst quality, low quality, bad anatomy, bad hands, jpeg artifacts, extra digits, censored')
        self.assertTrue(NEGATIVE['cyberxl'].startswith('cartoon, illustration, anime, painting'))
        for key in MODELS:
            self.assertEqual('score_' in POSITIVE[key], key in ('pony', 'ponyrealism', 'ponysemi'))

    def test_sampler_receives_exact_pair_even_for_empty_negative(self):
        files=dict(flux_clip='clip',flux_text='qwen',flux_model='flux',flux_vae='vae',checkpoint='local.safetensors',
                   z_model='z',z_text='qwen',z_vae='ae')
        for model in MODELS:
            for negative in (NEGATIVE[model], 'blur, (text:1.2)', ''):
                with self.subTest(model=model,negative=negative):
                    pos='a clock,\n(wooden table:1.2)'
                    recipe=dict(width=1216,height=832,model=model,seed=12,positive=pos,negative=negative)
                    graph=base_graph(recipe,files)
                    self.assertEqual(graph['3']['inputs']['text'],pos)
                    if model in DISTILLED:
                        self.assertEqual(graph['4']['class_type'],'ConditioningZeroOut')
                    else:
                        self.assertEqual(graph['4']['inputs']['text'],negative)

    def test_selected_dreamshaper_xl_examples(self):
        from prompting import EXAMPLES
        examples = EXAMPLES['dreamxl']
        self.assertEqual([item['source'].rsplit('/', 1)[-1] for item in examples],
                         ['1736913', '1737365', '1737182'])
        for item in examples:
            self.assertNotRegex(item['negative'], r'(?i)BadDream|FastNegativeV2')

    def test_examples_are_complete_and_reach_the_graph(self):
        from prompting import EXAMPLES
        from embeddings import OPTIONS, active
        from storage import CAT
        from dreamhild_workflows import sizes_for
        self.assertEqual(EXAMPLES.keys(),MODELS.keys())
        files=dict(flux_clip='clip',flux_text='qwen',flux_model='flux',flux_vae='vae',checkpoint='local.safetensors',
                   z_model='z',z_text='qwen',z_vae='ae')
        sources=set()
        for key,items in EXAMPLES.items():
            self.assertEqual(len(items),3)
            for lang in ('de','en'):
                titles={item['title'][lang] for item in items}
                self.assertEqual(len(titles),3)
                self.assertTrue(all(title.strip() and '\n' not in title for title in titles))
            for item in items:
                with self.subTest(model=key,source=item['source']):
                    self.assertTrue(item['author'].strip())
                    url = urlsplit(item['source'])
                    self.assertEqual(url.scheme, 'https')
                    self.assertTrue(url.hostname and url.path.strip('/'))
                    self.assertNotIn(item['source'],sources)
                    sources.add(item['source'])
                    self.assertEqual('negative' in item,key not in DISTILLED)
                    pos,neg=item['prompt'],item.get('negative','')
                    self.assertTrue(pos.strip())
                    self.assertNotIn(neg,('Leer','Nicht angegeben'))
                    self.assertNotRegex((pos+neg).lower(),r'<(?:lora|lyco|hypernet):|[\x80-\x9f\ufffd]')
                    self.assertLessEqual(active(neg),set(OPTIONS.get(key,())))
                    self.assertLessEqual(active(neg),CAT.keys())
                    width,height=sizes_for(key)[0]
                    graph=base_graph(dict(width=width,height=height,model=key,seed=12,positive=pos,negative=neg),files)
                    self.assertEqual(graph['3']['inputs']['text'],pos)
                    if key in DISTILLED:
                        self.assertEqual(graph['4']['class_type'],'ConditioningZeroOut')
                    else:
                        self.assertEqual(graph['4']['inputs']['text'],neg)
