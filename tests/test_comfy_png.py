import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch, Mock

from PIL import Image, PngImagePlugin

from dreamhild_workflows import MODELS, PROCEDURES, base_graph, sizes_for
from engine import Engine
from export_metadata import editable_workflow
from results import read_base, SettingsOnly
from seeds import png_values, seed_from_metadata, MAX_SEED
from storage import CAT


def node(kind,**inputs):
    return {'class_type':kind,'inputs':inputs}


class ComfyPNG(unittest.TestCase):
    def test_base_roundtrip(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'base.png'
            for key in MODELS:
                with self.subTest(key=key):
                    width,height=(1920,1080) if key=='z' else sizes_for(key)[0]
                    filename=Path(CAT[key][0]['path']).name
                    files=dict(checkpoint=filename,z_model=filename,z_text='t',z_vae='v',
                               flux_model=filename,flux_text='t',flux_vae='v')
                    positive='sky\nBREAK\nsea' if key=='ponyrealism' else 'sea'
                    graph=base_graph(dict(model=key,seed=MAX_SEED,width=width,height=height,
                                         positive=positive,negative='blur'),files)
                    info=PngImagePlugin.PngInfo()
                    info.add_text('prompt',json.dumps(graph))
                    Image.new('RGB',(width,height)).save(path,pnginfo=info)
                    recipe,_=read_base(path)
                    self.assertEqual((recipe['model'],recipe['seed'],recipe['positive']),(key,MAX_SEED,positive))
                    self.assertEqual(recipe['negative'],'' if key in ('z','zanime','flux') else 'blur')

    def test_linked_inputs_and_second_pass(self):
        graph={'seed':node('Seed (rgthree)',seed=MAX_SEED),'p':node('CLIPTextEncode',text='yes'),
               'n':node('CLIPTextEncode',text='no'),
               'base':node('KSampler',seed=['seed',0],positive=['p',0],negative=['n',0]),
               'up':node('LatentUpscale',samples=['base',0]),
               'hi':node('KSamplerAdvanced',noise_seed=15,latent_image=['up',0]),
               'out':node('VAEDecode',samples=['hi',0]),'s':node('SaveImage',images=['out',0])}
        data={'prompt':json.dumps(graph)}
        self.assertEqual(png_values(data),dict(seed=MAX_SEED,positive='yes',negative='no'))
        with TemporaryDirectory() as folder:
            path=Path(folder)/'external.png'
            info=PngImagePlugin.PngInfo()
            info.add_text('prompt',data['prompt'])
            Image.new('RGB',(16,16)).save(path,pnginfo=info)
            with self.assertRaises(SettingsOnly) as result:
                read_base(path)
            self.assertEqual(result.exception.values['seed'],MAX_SEED)
        graph.pop('s')
        graph['hi']['inputs'].pop('latent_image')
        self.assertIsNone(seed_from_metadata({'prompt':json.dumps(graph)}))

    def test_workflow_links_not_stale_widgets(self):
        graph={'n':node('Seed (rgthree)',seed=0),'p':node('CLIPTextEncode',text='hello'),
               '6':node('KSampler',seed=['n',0],positive=['p',0])}
        defs={'Seed (rgthree)':dict(input=dict(required={'seed':['INT']}),output=['INT']),
              'CLIPTextEncode':dict(input=dict(required={'text':['STRING']}),output=['CONDITIONING']),
              'KSampler':dict(input=dict(required={'seed':['INT',{'default':50}],'positive':['CONDITIONING']}))}
        workflow=editable_workflow(graph,defs)
        self.assertEqual(png_values({'workflow':json.dumps(workflow)}),dict(seed=0,positive='hello'))
        self.assertEqual(len(workflow['links']),2)
        self.assertEqual(len({n['id'] for n in workflow['nodes']}),3)

    def test_malformed_and_cyclic_metadata(self):
        for data in ['[]','bad','{"nodes":false}','{"nodes":[null]}']:
            self.assertEqual(png_values({'prompt':data,'workflow':data}),{})
        cyclic={'1':node('KSampler',seed=['2',0],positive=['3',0]),
                '2':node('Seed (rgthree)',seed=['2',0]),'3':node('ConditioningConcat',conditioning_to=['3',0])}
        self.assertEqual(png_values({'prompt':json.dumps(cyclic)}),{})

    def test_vosr_progress_and_native_metadata(self):
        from language import configure_language
        configure_language('de')
        engine=Engine()
        engine.process=Mock()
        engine.process.poll.return_value=None
        engine.wsurl='ws://localhost'
        graph={'21':node('VOSR2Upscale'),'99':node('SaveImage',images=['21',0])}
        engine.definitions={'VOSR2Upscale':{'output':['IMAGE']},'SaveImage':{}}
        messages=[]
        def event(kind,**fields):
            return json.dumps(dict(type=kind,data=dict(prompt_id='task',node='21',**fields)))
        with TemporaryDirectory() as folder,patch('engine.websocket.create_connection') as connect:
            engine.tempout=Path(folder)
            info=PngImagePlugin.PngInfo()
            info.add_text('prompt',json.dumps(graph))
            info.add_text('workflow',json.dumps(editable_workflow(graph,engine.definitions)))
            Image.new('RGB',(8,8)).save(engine.tempout/'sample.png',pnginfo=info)
            original=(engine.tempout/'sample.png').read_bytes()
            connect.return_value.recv.side_effect=[event('executing'),event('progress',value=1,max=2),
                event('restorenate_vosr_phase',phase='decode'),event('restorenate_vosr_phase',phase='color_alignment'),
                event('execution_success')]
            result={'outputs':{'99':{'images':[{'filename':'sample.png'}]}},'status':{'status_str':'success'}}
            engine.api=Mock(side_effect=[{'prompt_id':'task'},{'task':result}])
            output,_=engine.render(graph,dict(source='sea.png',method=PROCEDURES[1],upscaler='vosr',group_id='b'*32),Path(folder),lambda m,p:messages.append(m),None,threading.Event())
            self.assertEqual(output.name,'sea_01_VOSR-2.0_8x8.png')
            self.assertEqual(output.read_bytes(),original)
            with Image.open(output) as saved:
                self.assertEqual(set(saved.text),{'prompt','workflow'})
            extra=engine.api.call_args_list[0].args[1]['extra_data']['extra_pnginfo']
            self.assertEqual(set(extra),{'workflow'})
            self.assertEqual(extra['workflow']['extra']['dreamhild'],{'id':'b'*32,'role':'variant'})
            self.assertEqual(messages[:4],['Bild wird hochskaliert','Bild wird hochskaliert · Kachel 1 von 2',
                                           'Bild wird dekodiert','Farben werden angeglichen'])
