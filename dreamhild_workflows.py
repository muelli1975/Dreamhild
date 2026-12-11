"""Comfy API graphs for the original workflows and the RestoRenate upscalers."""
from math import ceil

MODELS = {'pony': 'CyberRealistic Pony · v18.0 CoreShift',
          'semi11': 'CyberIllustrious Semi-Realistic · V1.1',
          'ill': 'CyberIllustrious · V10', 'real': 'RealVisXL · V5.0',
          'jug': 'Juggernaut XL · Ragnarok', 'dream': 'DreamShaper 8 · SD 1.5',
          'photon': 'Photon V1 · SD 1.5', 'z': 'Z-Image Turbo'}
UPSCALERS = {'ultra': '4× UltraSharp', 'vosr': 'VOSR 2.0', 'seedvr': 'SeedVR2 3B INT8'}
PROCEDURES = ('Nur Grundbild', 'Hochskalieren', 'Hochskalieren und verfeinern')
SIZES = [(1216, 832), (832, 1216), (1152, 896), (896, 1152), (1024, 1024),
         (1344, 768), (768, 1344)]
HEIGHTS = {'1080 px Höhe': 1080, '2160 px Höhe': 2160}

def target_size(width, height, output_height):
    return (round(width * output_height / height), output_height) if output_height else (width, height)

def node(kind, **inputs):
    return {'class_type': kind, 'inputs': inputs}

SDXL_HIRES_SCALE = 1.5
LATENT = 'Latent verfeinern und hochskalieren'
TURBO = 'SDXL Turbo · 8 + 4 Schritte'
CLASSIC = 'Original-Hires · 2160 px'
SD15 = ('dream', 'photon')
SD15_SIZES = [(768,512), (512,768), (512,512), (640,512), (512,640), (768,432), (432,768)]
Z_SIZES = [(1024,1024), (1920,1080), (1080,1920), *[size for size in SIZES if size!=(1024,1024)]]
# Steps, CFG, sampler, scheduler and denoise for each ordinary image pass.
BASE = {
    'pony': (30,5,'dpmpp_sde','karras',1), 'semi11': (30,5,'dpmpp_sde','beta',1),
    'real': (30,7,'dpmpp_sde','karras',1), 'jug': (30,5,'dpmpp_2m_sde','karras',1),
    'ill': (30,5,'dpmpp_sde','karras',1), 'z': (9,1,'euler_ancestral','beta',1),
    'dream': (30,9,'dpmpp_2m_sde','karras',1), 'photon': (20,6,'dpmpp_2m','karras',1),
}
REFINE = {key: (15,5,'dpmpp_2m_sde','karras',.30) for key in BASE}
REFINE.update(real=(25,7,'dpmpp_2m','karras',.25), jug=(15,4,'dpmpp_2m_sde','karras',.33),
              dream=(15,9,'dpmpp_2m_sde','karras',.50), photon=(10,6,'dpmpp_2m','karras',.45))

def sizes_for(key):
    return SD15_SIZES if key in SD15 else Z_SIZES if key=='z' else SIZES

def methods_for(key):
    if key=='z':
        return PROCEDURES[:2]
    if key in SD15:
        return (PROCEDURES[0],CLASSIC)
    return (*PROCEDURES, LATENT, TURBO)

def conditioning(recipe, files, turbo=False):
    key = recipe['model']
    if key=='z':
        return {'1':node('UNETLoader',unet_name=files['z_model'],weight_dtype='default'),
                '2':node('CLIPLoader',clip_name=files['z_text'],type='lumina2',device='default'),
                '3':node('CLIPTextEncode',clip=['2',0],text=recipe['positive']),
                '4':node('ConditioningZeroOut',conditioning=['3',0]),
                '10':node('ModelSamplingAuraFlow',model=['1',0],shift=3.0),
                '11':node('VAELoader',vae_name=files['z_vae'])}
    graph = {'1': node('CheckpointLoaderSimple', ckpt_name=files['checkpoint'])}
    clip = ['1', 1]
    if turbo:
        graph['10'] = node('LoraLoader',model=['1',0],clip=clip,lora_name=files['dmd'],
                           strength_model=.5,strength_clip=.5)
        clip = ['10',1]
    if key == 'pony':
        graph['2'] = node('CLIPSetLastLayer', clip=clip, stop_at_clip_layer=-2)
        clip = ['2', 0]
    graph['3'] = node('CLIPTextEncode', clip=clip, text=recipe['positive'])
    graph['4'] = node('CLIPTextEncode', clip=clip, text=recipe['negative'])
    return graph

def sample(recipe, latent, *, refine=False, turbo=False, latent_hires=False):
    key = recipe['model']
    steps,cfg,sampler,scheduler,denoise = (REFINE if refine else BASE)[key]
    if latent_hires:
        denoise=.6
    if turbo:
        steps,cfg,sampler,scheduler,denoise = (4 if refine else 8),1.5,'euler_ancestral','beta',(.6 if refine else 1)
    return node('KSampler',model=['10' if turbo or key=='z' else '1',0],positive=['3',0],negative=['4',0],
                latent_image=latent,seed=recipe['seed'],steps=steps,cfg=cfg,sampler_name=sampler,
                scheduler=scheduler,denoise=denoise)

def save(image, prefix):
    return node('SaveImage', images=image, filename_prefix=prefix)

def base_graph(recipe, files):
    if isinstance(files,str):
        files={'checkpoint':files}
    turbo=recipe.get('base_pass')=='dmd'
    graph = conditioning(recipe, files, turbo)
    z = recipe['model']=='z'
    width,height=recipe['width'],recipe['height']
    graph['5'] = node('EmptySD3LatentImage' if z else 'EmptyLatentImage',
                      width=ceil(width/16)*16 if z else width, height=ceil(height/16)*16 if z else height,batch_size=1)
    graph['6'] = sample(recipe, ['5', 0], turbo=turbo)
    graph['7'] = node('VAEDecode', samples=['6', 0], vae=['11',0] if z else ['1',2])
    image=['7',0]
    if z and (width%16 or height%16):
        graph['12']=node('ImageCrop',image=image,width=width,height=height,
                         x=(ceil(width/16)*16-width)//2,y=(ceil(height/16)*16-height)//2)
        image=['12',0]
    graph['99'] = save(image, 'base')
    return graph

def resize(image, width, height):
    return node('ImageScale', image=image, width=width, height=height, upscale_method='lanczos', crop='disabled')

def classic_graph(recipe,filename,files,*,fresh=False):
    """Dreamshaper.json / Photon.json, with the connected rgthree sampler values."""
    key=recipe['model']
    if key not in SD15:
        raise ValueError('Das Original-Hires-Verfahren gehört zu DreamShaper 8 oder Photon V1.')
    if fresh:
        graph=base_graph(recipe,files)
        del graph['99']
        image=['7',0]
    else:
        graph=conditioning(recipe,files)
        graph['8']=node('LoadImage',image=filename)
        image=['8',0]
    graph['45']=node('UpscaleModelLoader',model_name=files['classic_first'])
    graph['39']=node('ImageUpscaleWithModel',image=image,upscale_model=['45',0])
    graph['41']=resize(['39',0],0,1024)
    graph['42']=node('VAEEncode',pixels=['41',0],vae=['1',2])
    graph['10']=sample(recipe,['42',0],refine=True)
    graph['20']=node('VAEDecode',samples=['10',0],vae=['1',2])
    graph['40']=node('UpscaleModelLoader',model_name=files['siax'])
    steps,cfg,sampler,scheduler,_=REFINE[key]
    graph['47']=node('UltimateSDUpscale',image=['20',0],model=['1',0],positive=['3',0],negative=['4',0],
                     vae=['1',2],upscale_model=['40',0],upscale_by=1.5,seed=recipe['seed'],steps=steps,cfg=cfg,
                     sampler_name=sampler,scheduler=scheduler,denoise=.2,mode_type='Linear',tile_width=768,
                     tile_height=768,mask_blur=8,tile_padding=32,seam_fix_mode='None',seam_fix_denoise=1.,
                     seam_fix_width=64,seam_fix_mask_blur=8,seam_fix_padding=16,force_uniform_tiles=True,
                     tiled_decode=False,batch_size=1)
    graph['50']=node('UpscaleModelLoader',model_name=files['ultra'])
    graph['49']=node('ImageUpscaleWithModel',image=['47',0],upscale_model=['50',0])
    graph['48']=resize(['49',0],*target_size(recipe['width'],recipe['height'],2160))
    graph['99']=save(['48',0],'variant')
    return graph

def sdxl_hires_size(width, height):
    # LatentUpscaleBy rounds in latent space; SDXL decodes each unit to 8 pixels.
    return tuple(8 * round((edge // 8) * SDXL_HIRES_SCALE) for edge in (width, height))

def output_graph(recipe, filename, files, upscaler, height, refine, *, method=None, fresh=False):
    if method==CLASSIC:
        return classic_graph(recipe,filename,files,fresh=fresh)
    if recipe.get('model') in SD15:
        raise ValueError('Für dieses Modell ist der Original-Hires-Workflow festgelegt.')
    graph = {'8': node('LoadImage', image=filename)}
    image = ['8', 0]
    input_width, input_height = recipe['width'], recipe['height']
    w, h = target_size(input_width, input_height, height)
    if method in (LATENT,TURBO):
        turbo=method==TURBO
        if method not in methods_for(recipe['model']):
            raise ValueError('Dieses Modell unterstützt den gewählten Hires-Durchgang nicht.')
        if fresh:
            graph=base_graph(recipe,files)
            for k in ('7','99'):
                del graph[k]
            latent=['6',0]
        else:
            graph.update(conditioning(recipe,files,turbo))
            graph['14']=node('VAEEncode',pixels=image,vae=['1',2])
            latent=['14',0]
        graph['15']=node('LatentUpscaleBy',samples=latent,upscale_method='nearest-exact',scale_by=SDXL_HIRES_SCALE)
        graph['16']=sample(recipe,['15',0],refine=True,turbo=turbo,latent_hires=True)
        graph['17']=node('VAEDecodeTiled',samples=['16',0],vae=['1',2],tile_size=512,overlap=64,
                         temporal_size=64,temporal_overlap=8)
        image=['17',0]
        input_width, input_height = sdxl_hires_size(input_width, input_height)
    if h > recipe['height']:
        if upscaler == 'ultra':
            graph['20'] = node('UpscaleModelLoader', model_name=files['ultra'])
            graph['21'] = node('ImageUpscaleWithModel', image=image, upscale_model=['20', 0])
            image = ['21', 0]
        elif upscaler == 'vosr':
            graph['20'] = node('VOSR2ModelLoader', model='VOSR2', dtype='default')
            graph['21'] = node('VOSR2Upscale', model=['20', 0], image=image,
                               upscale=max(ceil(w / input_width), ceil(h / input_height)), seed=recipe['seed'],
                               color_alignment='wavelet', tile_size=512, tile_overlap=64,
                               vae_tile_size=1024, vae_tile_overlap=128)
            image = ['21', 0]
        elif upscaler == 'seedvr':
            tiles = dict(tile_size=512, overlap=128, temporal_size=4096, temporal_overlap=8)
            graph['40'] = resize(image, w + w % 2, h + h % 2)
            graph['41'] = node('SeedVR2Preprocess', resized_images=['40', 0])
            graph['42'] = node('VAELoader', vae_name=files['seed_vae'])
            graph['43'] = node('UNETLoader', unet_name=files['seed_model'], weight_dtype='default')
            graph['44'] = node('VAEEncodeTiled', vae=['42', 0], pixels=['41', 0], **tiles)
            graph['45'] = node('SeedVR2Conditioning', model=['43', 0], vae_conditioning=['44', 0])
            graph['46'] = node('KSampler', model=['43', 0], positive=['45', 0], negative=['45', 1],
                               latent_image=['44', 0], seed=recipe['seed'], steps=1, cfg=1,
                               sampler_name='euler', scheduler='simple', denoise=1)
            graph['47'] = node('VAEDecodeTiled', vae=['42', 0], samples=['46', 0], **tiles)
            graph['48'] = node('SeedVR2PostProcessing', images=['47', 0],
                               original_resized_images=['40', 0], color_correction_method='none')
            image = ['48', 0]
        else:
            raise ValueError(f'Unbekannter Upscaler: {upscaler}')
    graph['50'] = resize(image, w, h)
    image = ['50', 0]
    if refine and method not in (LATENT,TURBO):
        graph.update(conditioning(recipe, files))
        tiles = dict(tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8)
        graph['51'] = node('VAEEncodeTiled', pixels=image, vae=['1', 2], **tiles)
        graph['52'] = sample(recipe, ['51', 0], refine=True)
        graph['53'] = node('VAEDecodeTiled', samples=['52', 0], vae=['1', 2], **tiles)
        graph['54'] = resize(['53', 0], w, h)
        image = ['54', 0]
    graph['99'] = save(image, 'variant')
    return graph
