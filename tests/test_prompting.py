import unittest
from urllib.parse import urlsplit
from prompting import NEGATIVE, POSITIVE
from dreamhild_workflows import DISTILLED, MODELS, base_graph, sizes_for
from seeds import png_values
import json


class Prompts(unittest.TestCase):
    def test_defaults_cover_all_checkpoints(self):
        self.assertEqual(set(POSITIVE),set(MODELS))
        self.assertEqual(set(NEGATIVE),set(MODELS))
        for key in ('dreamxl', 'anima'):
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
        self.assertTrue(NEGATIVE['real'].endswith('open mouth)'))
        self.assertTrue(NEGATIVE['pony'].startswith('score_6, score_5, score_4,'))
        self.assertEqual(NEGATIVE['jug'],'')

    def test_model_defaults(self):
        self.assertEqual((POSITIVE['perfect'], NEGATIVE['perfect']), ('', ''))
        self.assertEqual(POSITIVE['ponysemi'], POSITIVE['pony'])
        self.assertEqual(POSITIVE['ponyultra'], 'score_9, score_8_up, score_7_up')
        self.assertEqual(NEGATIVE['ponyultra'], 'score_4, score_5, score_6')
        self.assertEqual(POSITIVE['illsemi'], 'masterpiece, best quality, high quality, ultra-detailed')
        self.assertEqual(NEGATIVE['illsemi'], '(worst quality:1.2), (low quality:1.2), lowres, bad anatomy, bad hands')
        self.assertEqual(NEGATIVE['ponysemi'], 'score_6, score_5, score_4, lowres, worst quality, low quality, bad anatomy, bad hands, jpeg artifacts, extra digits, censored')
        self.assertTrue(NEGATIVE['cyberxl'].startswith('cartoon, illustration, anime, painting'))
        for key in MODELS:
            self.assertEqual('score_' in POSITIVE[key], key in ('pony', 'ponysemi', 'ponyultra'))

    def test_sampler_receives_exact_pair_even_for_empty_negative(self):
        files=dict(flux_clip='clip',flux_text='qwen',flux_model='flux',flux_vae='vae',checkpoint='local.safetensors',
                   z_model='z',z_text='qwen',z_vae='ae',modern_model='m',modern_text='t',modern_vae='v',modern_enhancer='e',modern_lora='l')
        for model in MODELS:
            for negative in (NEGATIVE[model], 'blur, (text:1.2)', ''):
                with self.subTest(model=model,negative=negative):
                    pos='a clock,\n(wooden table:1.2)'
                    w,h=sizes_for(model)[0]
                    recipe=dict(width=w,height=h,model=model,seed=12,positive=pos,negative=negative)
                    graph=base_graph(recipe,files)
                    self.assertEqual(png_values({'prompt': json.dumps(graph)})['positive'],pos)
                    if model in ('sana15','sprint'):
                        params = graph['6']['inputs']
                        self.assertEqual(params['text'],pos)
                        self.assertEqual(params['negative'],negative if model=='sana15' else '')
                    elif model in ('flux3','anima'):
                        self.assertEqual(graph['4']['inputs']['text'],'')
                    elif model in DISTILLED:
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

    def test_selected_new_examples(self):
        from prompting import EXAMPLES
        expected_titles = {
            'flux3': ['Fuchs im Laternenlicht', 'Sneaker – Produktfotografie', 'Glaspavillon im Nebelwald'],
            'qwen2512': ['Schlucht im Regenwald', 'Leuchtturm im Morgennebel', 'Golden Retriever – Detailporträt'],
            'anima': ['Hexenbibliothek', 'Quallenaquarium', 'Verschneiter Schrein'],
        }
        for key, titles in expected_titles.items():
            self.assertEqual([item['title']['de'] for item in EXAMPLES[key]], titles)
        self.assertTrue(EXAMPLES['qwen2512'][2]['prompt'].startswith('An ultra-realistic close-up of a golden retriever'))
        for item in EXAMPLES['anima']:
            self.assertTrue(item['prompt'].startswith('anime illustration,'))
            self.assertNotRegex(item['prompt'], r'(?i)masterpiece|best quality|score_\d')

    def test_selected_pony_ultra_examples(self):
        from prompting import EXAMPLES
        examples = EXAMPLES['ponyultra']
        self.assertEqual([item['source'].rsplit('/', 1)[-1] for item in examples],
                         ['83288156', '83288153', '83288165'])
        self.assertEqual([item['title']['de'] for item in examples],
                         ['Blondes Porträt im Korsett', 'Hexe mit grüner Flamme', 'Dämonin im Kerzenlicht'])
        # Verbatim prompt pairs received from Christoph. No rendering settings are imported.
        expected = [
            ('score_9, score_8_up, score_7_up, young woman, blonde hair, wavy hair, bedroom eyes, red lipstick, chill, portrait, corset, (clutter:0.3), choker, piercing, ear ring, supported on bedside table, solo, curvy, busty, large breasts, looking at viewer, soft lighting, highly detailed',
             'score_6, score_5, score_4, text, censored, deformed, bad hand, warm lighting, contrast'),
            ('score_9, score_8_up, score_7_up, woman, milf, witch, makeup, pale, (smirk:0.2), bedroom eyes, torn clothing, dark, green fire on hand, portrait, highly detailed, high contrast, film grain, superabsurd res, 8k',
             'score_1, score_2, score_3, text, deformed, deformed face, low quality, bad quality, worst quality, plain background'),
            ('score_9, score_8_up, score_7_up, solo, female, demon, scales, portrait, holding candle, pitch black, dramatic lighting, dark, night, extreme darkness, deep shadows , dark ambiance, high contrast lighting, very low light, depth of field, highly detailed',
             'score_6, score_5, score_4, text, censored, deformed, bad hand, warm lighting, contrast'),
        ]
        self.assertEqual([(item['prompt'],item['negative']) for item in examples],expected)
        self.assertTrue(all(set(item)=={'title','author','source','prompt','negative'} for item in examples))

    def test_examples_are_complete_and_reach_the_graph(self):
        from prompting import EXAMPLES
        from embeddings import OPTIONS, active
        from storage import CAT
        from dreamhild_workflows import sizes_for
        self.assertEqual(EXAMPLES.keys(),MODELS.keys())
        self.assertIs(EXAMPLES['sana15'], EXAMPLES['sprint'])
        files=dict(flux_clip='clip',flux_text='qwen',flux_model='flux',flux_vae='vae',checkpoint='local.safetensors',
                   z_model='z',z_text='qwen',z_vae='ae',modern_model='m',modern_text='t',modern_vae='v',modern_enhancer='e',modern_lora='l')
        sources=set()
        for key,items in EXAMPLES.items():
            self.assertEqual(len(items), 3)
            for lang in ('de','en'):
                titles={item['title'][lang] for item in items}
                self.assertEqual(len(titles),len(items))
                self.assertTrue(all(title.strip() and '\n' not in title for title in titles))
            for item in items:
                with self.subTest(model=key,source=item['source']):
                    if key in ('sana15','sprint'):
                        self.assertEqual(item['source'], 'Dreamhild · Projektauswahl')
                        self.assertTrue(item['prompt'].strip())
                        self.assertEqual(item['negative'],'')
                        width,height=sizes_for(key)[0]
                        graph=base_graph(dict(width=width,height=height,model=key,seed=12,
                                              positive=item['prompt'],negative=''),files)
                        self.assertEqual(graph['6']['inputs']['text'],item['prompt'])
                        self.assertEqual(graph['6']['inputs']['negative'],'')
                        continue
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
                    if key == 'flux3':
                        self.assertEqual(graph['13']['inputs']['value'], pos)
                        self.assertEqual(graph['15']['class_type'], 'TextGenerateV2')
                        self.assertEqual(graph['3']['inputs']['text'], ['15', 0])
                    else:
                        self.assertEqual(graph['3']['inputs']['text'], pos)
                    if key in ('flux3', 'anima'):
                        self.assertEqual(graph['4']['class_type'], 'CLIPTextEncode')
                        self.assertEqual(graph['4']['inputs']['text'], neg)
                    elif key in DISTILLED:
                        self.assertEqual(graph['4']['class_type'], 'ConditioningZeroOut')
                    else:
                        self.assertEqual(graph['4']['inputs']['text'], neg)
