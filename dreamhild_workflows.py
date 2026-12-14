"""Comfy API graphs for the original workflows and the RestoRenate upscalers."""
from language import tr
from math import ceil, sqrt
from typing import NamedTuple
import re

MODELS = {'pony': 'CyberRealistic Pony · v18.0 CoreShift',
          'ponysemi': 'CyberRealistic Pony Semi-Realistic · v5',
          'cyberxl': 'CyberRealistic XL · v10.0',
          'perfect': 'PerfectDeliberate · v10',
          'ponyrealism': 'Pony Realism · v2.3 Main',
          'illsemi': 'CyberIllustrious Semi-Realistic · V1.1',
          'ill': 'CyberIllustrious · V10', 'real': 'RealVisXL · V5.0',
          'jug': 'Juggernaut XL · Ragnarok',
          'alb': 'AlbedoBase XL · 3.1 Large', 'art': 'Art Universe · 8 SDXL',
          'par': 'Paradox 3 · SDXL', 'night': 'NightVision XL · V900',
          'dream': 'DreamShaper 8 · SD 1.5', 'photon': 'Photon V1 · SD 1.5',
          'rev': 'ReV Animated V2 Rebirth · SD 1.5',
          'rv': 'Realistic Vision V5.1 · SD 1.5',
          'cyber': 'CyberRealistic Final · SD 1.5',
          'z': 'Z-Image Turbo',
          'zanime': 'Z-Anime · Distill 8-Step FP8', 'flux': 'FLUX.2 [klein] 4B'}
SDXL_MODELS = ('real','jug','alb','art','par','night','cyberxl')
ILLUSTRIOUS_MODELS = ('illsemi','ill','perfect')
PONY_MODELS = ('pony','ponyrealism','ponysemi')
GLASSES_MODELS = frozenset((*SDXL_MODELS, *ILLUSTRIOUS_MODELS, *PONY_MODELS))
Z_MODELS = ('z','zanime')
DISTILLED = (*Z_MODELS,'flux')
from upscalers import UPSCALERS
PROCEDURES = ('Nur Grundbild', 'Hochskalieren', 'Hochskalieren und verfeinern')
SIZES = [(1216, 832), (832, 1216), (1152, 896), (896, 1152), (1024, 1024),
         (1344, 768), (768, 1344), (1536, 640), (640, 1536)]
SHORT_EDGE = '2160 px kurze Seite'
WORK_SIZE = '2× Grundgröße'  # Stable settings key. The menu displays the localized Hires size.
HEIGHTS = {'1080 px Höhe': 1080, '2160 px Höhe': 2160, SHORT_EDGE: 2160}

def selected_height(method, choice, width, height):
    if method in (PROCEDURES[0], TURBO_BASE): return 0
    if method == CLASSIC: return 2160
    if choice == WORK_SIZE and method in HIRES_SIZES: return hires_size(method, width, height)[1]
    if choice == SHORT_EDGE and height > width: return round(2160 * height / width)
    return HEIGHTS.get(choice, 2160)

def target_size(width, height, output_height, method=None):
    if method == Z_HIRES:
        working = hires_size(method, width, height)
        if output_height == working[1]:
            return working
    return (round(width * output_height / height), output_height) if output_height else (width, height)

def node(kind, **inputs):
    return {'class_type': kind, 'inputs': inputs}

SDXL_HIRES_SCALE = 1.5
LATENT = 'Latent verfeinern und hochskalieren'
LATENT_TWO_PASS = 'Hires Fix · Latent 2-Pass'
TURBO = 'DMD2 · Hires Fix'
CLASSIC = 'Hires Fix · Ultimate'
TURBO_BASE = 'DMD2 · Base'
SD15_LATENT = 'Latent vergrößern und verfeinern'
SD15_PIXEL = 'Bild vergrößern und verfeinern'
SD15_HIRES = (SD15_LATENT, SD15_PIXEL)
Z_HIRES = 'Z-Image Turbo · Hires Fix'
LATENT_METHODS = (LATENT, LATENT_TWO_PASS, TURBO, SD15_LATENT)
HIRES_SIZES = (*SD15_HIRES, LATENT, LATENT_TWO_PASS, TURBO, Z_HIRES)


class OriginalHires(NamedTuple):
    first: str
    steps: int
    denoise: float

    @property
    def tile_steps(self):
        return min(self.steps, 15)


# Individual workflows keep the checkpoint's sampler, scheduler and CFG.
ORIGINAL_HIRES = {
    'dream': OriginalHires('NMKD 8×', 15, .50),
    'photon': OriginalHires('RealESRGAN 4×', 10, .45),
    'rev': OriginalHires('Remacri 4×', 36, .55),
    'rv': OriginalHires('UltraSharp 4×', 15, .35),
    'cyber': OriginalHires('NickelbackFS 4×', 12, .30),
}
SD15 = tuple(ORIGINAL_HIRES)
SD15_SIZES = [(768,512), (512,768), (512,512), (640,512), (512,640), (768,432), (432,768), (768,576), (576,768)]
Z_SIZES = [(1920,1080), (1080,1920), (1024,1024), (1024,1536), (1536,1024), (1920,1088), (1088,1920),
           (1152,896), (896,1152), (1152,864), (864,1152), (1248,832), (832,1248),
           (1280,720), (720,1280), (1344,576), (576,1344),
           (1216,832), (832,1216), (1344,768), (768,1344)]
FLUX_SIZES = [(1536,1024), (1024,1536), (1248,832), (832,1248),
              (1024,1024), (1280,720), (720,1280)]
# Steps, CFG, sampler, scheduler and denoise for each ordinary image pass.
BASE = {
    'perfect': (30,6,'euler_ancestral','normal',1),
    'cyberxl': (30,4.5,'dpmpp_2m_sde','karras',1),
    'ponysemi': (24,7,'euler_ancestral','normal',1),
    'ponyrealism': (30,6.5,'dpmpp_2m_sde','karras',1),
    'pony': (30,5,'dpmpp_sde','karras',1), 'illsemi': (30,5,'dpmpp_sde','karras',1),
    'real': (30,7,'dpmpp_sde','karras',1), 'jug': (30,5,'dpmpp_2m_sde','karras',1),
    'ill': (30,5,'dpmpp_sde','karras',1), 'z': (9,1,'euler_ancestral','beta',1),
    'alb': (30,7,'dpmpp_2m_sde','karras',1), 'art': (28,5,'dpmpp_2m_sde','karras',1),
    'night': (30,2.5,'dpmpp_2m_sde','sgm_uniform',1), 'par': (30,4,'dpmpp_3m_sde','exponential',1),
    'zanime': (8,1,'euler_ancestral','beta',1),
    'cyber': (30,5,'dpmpp_sde','karras',1),
    'rev': (30,8.5,'dpmpp_2m','karras',1), 'rv': (25,7,'dpmpp_sde','karras',1),
    'dream': (30,9,'dpmpp_2m_sde','karras',1), 'photon': (20,6,'dpmpp_2m','karras',1),
}
REFINE = {key: (15, *values[1:4], .30) for key,values in BASE.items()}
SD15_PASSES = {SD15_LATENT: (20, .55), SD15_PIXEL: (15, .35)}

METHOD_NAMES = {
    PROCEDURES[0]: 'Base', PROCEDURES[1]: 'Upscale', PROCEDURES[2]: 'Upscale + Refine',
    LATENT: 'Hires Fix · Latent', LATENT_TWO_PASS: LATENT_TWO_PASS, TURBO_BASE: 'DMD2 · Base', TURBO: 'DMD2 · Hires Fix',
    SD15_LATENT: 'Hires Fix · Latent', SD15_PIXEL: 'Hires Fix · Upscaler',
    CLASSIC: 'Hires Fix · Ultimate', Z_HIRES: 'Hires Fix · Real-ESRGAN',
}

def sizes_for(key):
    """The first size is the family default and fallback for incompatible sizes."""
    if key == "flux": return FLUX_SIZES
    return SD15_SIZES if key in SD15 else Z_SIZES if key in Z_MODELS else SIZES

def methods_for(key):
    if key == "z":
        return (*PROCEDURES[:2], Z_HIRES)
    if key in DISTILLED:
        return PROCEDURES[:2]
    if key in SD15:
        return (*PROCEDURES[:2], *SD15_HIRES, CLASSIC)
    return (*PROCEDURES, LATENT, LATENT_TWO_PASS, TURBO_BASE, TURBO)



def use_glasses(recipe):
    return recipe.get('glasses') is True and recipe['model'] in GLASSES_MODELS


def conditioning(recipe, files, turbo=False):
    key = recipe['model']
    if key in Z_MODELS:
        return {'1':node('UNETLoader',unet_name=files['z_model'],weight_dtype='default'),
                '2':node('CLIPLoader',clip_name=files['z_text'],type='lumina2',device='default'),
                '3':node('CLIPTextEncode',clip=['2',0],text=recipe['positive']),
                '4':node('ConditioningZeroOut',conditioning=['3',0]),
                '10':node('ModelSamplingAuraFlow',model=['1',0],shift=3.0),
                '11':node('VAELoader',vae_name=files['z_vae'])}
    graph = {'1': node('CheckpointLoaderSimple', ckpt_name=files['checkpoint'])}
    clip = ['1', 1]
    model = ['1', 0]
    if use_glasses(recipe):
        graph['9'] = node('LoraLoader',model=model,clip=clip,lora_name=files['glasses'],
                          strength_model=1.0,strength_clip=1.0)
        model,clip = ['9',0],['9',1]
    if turbo:
        graph['10'] = node('LoraLoader',model=model,clip=clip,lora_name=files['dmd'],
                           strength_model=.5,strength_clip=.5)
        clip = ['10',1]
    if key in PONY_MODELS or key=='rev':
        graph['2'] = node('CLIPSetLastLayer', clip=clip, stop_at_clip_layer=-2)
        clip = ['2', 0]
    text = recipe['positive']
    if use_glasses(recipe) and not re.search(r'(?i)\b3dglasses\b',text):
        # Keep Pony's score tags and any initial BREAK section in place.
        text = text + ', 3dglasses' if key in PONY_MODELS else '3dglasses, ' + text
    if key == 'ponyrealism' and re.search(r'\bBREAK\b', text):
        sections = [chunk.strip() for chunk in re.split(r'\bBREAK\b', text) if chunk.strip()] or ['']
        parts = []
        for i, section in enumerate(sections):
            part = f'positive_{i}' if len(sections) > 1 else '3'
            graph[part] = node('CLIPTextEncode', clip=clip, text=section)
            parts.append(part)
        previous = parts[0]
        for i, part in enumerate(parts[1:], 1):
            combined = '3' if i == len(parts) - 1 else f'concat_{i}'
            graph[combined] = node('ConditioningConcat', conditioning_to=[previous, 0], conditioning_from=[part, 0])
            previous = combined
    else:
        graph['3'] = node('CLIPTextEncode', clip=clip, text=text)
    graph['4'] = node('CLIPTextEncode', clip=clip, text=recipe['negative'])
    return graph

def sample(recipe, latent, *, second_pass=None, turbo=False, pass_index=0):
    key = recipe['model']
    steps,cfg,sampler,scheduler,denoise = BASE[key]
    if second_pass == CLASSIC:
        preset = ORIGINAL_HIRES[key]
        steps,denoise = preset.steps,preset.denoise
    elif second_pass in SD15_PASSES:
        steps,denoise = SD15_PASSES[second_pass]
    elif second_pass is not None:
        steps,cfg,sampler,scheduler,denoise = REFINE[key]
        if second_pass == LATENT:
            denoise=.6
        elif second_pass == LATENT_TWO_PASS:
            denoise=(.65, .45)[pass_index]
    if turbo:
        steps,cfg,sampler,scheduler,denoise = (4 if second_pass is not None else 8),1.5,'euler_ancestral','beta',(.6 if second_pass is not None else 1)
    return node('KSampler',model=['10' if turbo or key in Z_MODELS else '9' if use_glasses(recipe) else '1',0],positive=['3',0],negative=['4',0],
                latent_image=latent,seed=recipe['seed'],steps=steps,cfg=cfg,sampler_name=sampler,
                scheduler=scheduler,denoise=denoise)

def save(image, prefix):
    return node('SaveImage', images=image, filename_prefix=prefix)

def base_graph(recipe, files):
    if isinstance(files,str):
        files={'checkpoint':files}
    if recipe['model']=='flux':
        width,height=recipe['width'],recipe['height']
        return {
            '1':node('UNETLoader',unet_name=files['flux_model'],weight_dtype='default'),
            '2':node('CLIPLoader',clip_name=files['flux_text'],type='flux2',device='default'),
            '3':node('CLIPTextEncode',clip=['2',0],text=recipe['positive']),
            '4':node('ConditioningZeroOut',conditioning=['3',0]),
            '5':node('EmptyFlux2LatentImage',width=width,height=height,batch_size=1),
            '11':node('VAELoader',vae_name=files['flux_vae']),
            '12':node('RandomNoise',noise_seed=recipe['seed']),
            '13':node('CFGGuider',model=['1',0],positive=['3',0],negative=['4',0],cfg=1.0),
            '14':node('KSamplerSelect',sampler_name='euler'),
            '15':node('Flux2Scheduler',steps=4,width=width,height=height),
            '6':node('SamplerCustomAdvanced',noise=['12',0],guider=['13',0],sampler=['14',0],
                     sigmas=['15',0],latent_image=['5',0]),
            '7':node('VAEDecode',samples=['6',0],vae=['11',0]),
            '99':save(['7',0],'base')}
    turbo=recipe.get('base_pass')=='dmd'
    graph = conditioning(recipe, files, turbo)
    z = recipe['model'] in Z_MODELS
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

def classic_graph(recipe,filename,files,*,fresh=False,final_upscaler="ultra"):
    """Model-specific 2× refinement, tiled Siax pass and selectable output scaling."""
    key=recipe['model']
    if key not in ORIGINAL_HIRES:
        raise ValueError(tr('Hires Fix · Ultimate ist nur für SD 1.5 verfügbar.'))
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
    graph['41']=resize(['39',0],0,recipe['height']*2)
    graph['42']=node('VAEEncode',pixels=['41',0],vae=['1',2])
    graph['10']=sample(recipe,['42',0],second_pass=CLASSIC)
    graph['20']=node('VAEDecode',samples=['10',0],vae=['1',2])
    graph['40']=node('UpscaleModelLoader',model_name=files['siax'])
    preset=ORIGINAL_HIRES[key]
    _,cfg,sampler,scheduler,_=BASE[key]
    graph['47']=node('UltimateSDUpscale',image=['20',0],model=['1',0],positive=['3',0],negative=['4',0],
                     vae=['1',2],upscale_model=['40',0],upscale_by=1.5,seed=recipe['seed'],steps=preset.tile_steps,cfg=cfg,
                     sampler_name=sampler,scheduler=scheduler,denoise=.20,mode_type='Linear',tile_width=768,
                     tile_height=768,mask_blur=8,tile_padding=32,seam_fix_mode='None',seam_fix_denoise=1.,
                     seam_fix_width=64,seam_fix_mask_blur=8,seam_fix_padding=16,force_uniform_tiles=True,
                     tiled_decode=False,batch_size=1)
    return finish_sd15(graph, ['47',0], recipe, files, CLASSIC, 2160, final_upscaler)

def sdxl_hires_size(width, height):
    # LatentUpscaleBy rounds in latent space; SDXL decodes each unit to 8 pixels.
    return tuple(8 * round((edge // 8) * SDXL_HIRES_SCALE) for edge in (width, height))

def hires_size(method, width, height):
    if method == Z_HIRES:
        # Comfy normalizes to 1 MP, scales 4× then 0.5× and crops at VAEEncode.
        ratio = sqrt(1024**2 / (width*height))
        return tuple(2 * round(n*ratio) // 8 * 8 for n in (width, height))
    if method == CLASSIC:
        # Model-specific 2x pass followed by Ultimate SD Upscale at 1.5x.
        return width * 3, height * 3
    if method in (*SD15_HIRES, LATENT_TWO_PASS):
        return width * 2, height * 2
    if method in (LATENT, TURBO):
        return sdxl_hires_size(width, height)
    return width, height

def uses_upscaler(method, width, height, output_height):
    """The SD 1.5 pixel pass uses the selected upscaler BEFORE refinement."""
    if method in (CLASSIC, Z_HIRES, PROCEDURES[0], TURBO_BASE):
        return False
    return method == SD15_PIXEL or output_height > hires_size(method, width, height)[1]

def weight_role(upscaler, width, height, target_w, target_h):
    if upscaler == 'esrplus':
        return 'esrplus2' if target_w <= 2*width and target_h <= 2*height else 'esrplus4'
    return upscaler


def output_scaler(method, width, height, target, choice):
    """Effective output stage after refinement. None means save at working size."""
    working = hires_size(method, width, height)[1]
    if target == working:
        return None
    return choice if target > working else 'lanczos'


def finish_sd15(graph, image, recipe, files, method, height, choice):
    width, base_height = recipe['width'], recipe['height']
    working = hires_size(method, width, base_height)
    target = target_size(width, base_height, height)
    final = output_scaler(method, width, base_height, height, choice)
    if final is not None:
        loader, operation, scale = ('50','49','48') if method == CLASSIC else ('55','56','54')
        image = upscale_stage(graph, image, files, final, *working, *target, recipe,
                              upscale_needed=True, loader=loader, operation=operation, seed_start=60)
        graph[scale] = resize(image, *target)
        image = [scale, 0]
    graph['99'] = save(image, 'variant')
    return graph


def upscale_stage(graph, image, files, upscaler, input_width, input_height, w, h, recipe, *,
                  upscale_needed, loader='20', operation='21', seed_start=40):
    if not upscale_needed or upscaler == 'lanczos':
        return image

    def load(slot, kind, **inputs):
        # Reuse the actual weights, including Ultimate's fixed loaders. Real-ESRGAN
        # can resolve to different files for the two enlargement factors.
        spec = node(kind, **inputs)
        for key, existing in graph.items():
            if existing == spec:
                return [key, 0]
        graph[slot] = spec
        return [slot, 0]

    if upscaler == 'seedvr':
        resized, pre, vae_id, model_id, encode, cond, sampler, decode, post = (
            str(i) for i in range(seed_start, seed_start+9))
        graph[resized] = resize(image, w + w % 2, h + h % 2)
        graph[pre] = node('SeedVR2Preprocess', resized_images=[resized, 0])
        vae = load(vae_id, 'VAELoader', vae_name=files['seed_vae'])
        model = load(model_id, 'UNETLoader', unet_name=files['seed_model'], weight_dtype='default')
        graph[encode] = node('VAEEncode', vae=vae, pixels=[pre, 0])
        graph[cond] = node('SeedVR2Conditioning', model=model, vae_conditioning=[encode, 0])
        graph[sampler] = node('KSampler', model=model, positive=[cond, 0], negative=[cond, 1],
                              latent_image=[encode, 0], seed=recipe['seed'], steps=1, cfg=1,
                              sampler_name='euler', scheduler='simple', denoise=1)
        graph[decode] = node('VAEDecode', vae=vae, samples=[sampler, 0])
        graph[post] = node('SeedVR2PostProcessing', images=[decode, 0],
                           original_resized_images=[resized, 0], color_correction_method='none')
        return [post, 0]
    if upscaler == 'vosr':
        model = load(loader, 'VOSR2ModelLoader', model='VOSR2', dtype='default')
        graph[operation] = node('VOSR2Upscale', model=model, image=image,
                                upscale=max(ceil(w / input_width), ceil(h / input_height)), seed=recipe['seed'],
                                color_alignment='wavelet', tile_size=512, tile_overlap=64,
                                vae_tile_size=1024, vae_tile_overlap=128)
    elif upscaler in UPSCALERS:
        role = weight_role(upscaler, input_width, input_height, w, h)
        model = load(loader, 'UpscaleModelLoader', model_name=files[role])
        graph[operation] = node('ImageUpscaleWithModel', image=image, upscale_model=model)
    else:
        raise ValueError(tr('Unbekannter Upscaler: {}', upscaler))
    return [operation, 0]


def output_graph(recipe, filename, files, upscaler, height, refine, *, method=None, fresh=False,
                 final_upscaler='ultra'):
    if method==CLASSIC:
        return classic_graph(recipe,filename,files,fresh=fresh,final_upscaler=final_upscaler)
    if recipe.get('model') in SD15 and method not in (PROCEDURES[1], *SD15_HIRES):
        raise ValueError(tr('Dieses Modell unterstützt den gewählten Hires-Durchgang nicht.'))
    graph = {'8': node('LoadImage', image=filename)}
    image = ['8', 0]
    input_width, input_height = recipe['width'], recipe['height']
    w, h = target_size(input_width, input_height, height, method)
    if method == Z_HIRES:
        if recipe['model'] != 'z':
            raise ValueError(tr('Dieses Modell unterstützt den gewählten Hires-Durchgang nicht.'))
        # Comfy-Org utility_z_image_turbo_2k_upscaler, using the saved base and seed.
        graph.update(conditioning(dict(recipe, positive='masterpiece, 8k'),files))
        graph['4'] = node('CLIPTextEncode',clip=['2',0],text='')
        graph['18'] = node('ImageScaleToTotalPixels',image=image,upscale_method='lanczos',
                           megapixels=1.0,resolution_steps=1)
        graph['20'] = node('UpscaleModelLoader',model_name=files['esrplus4'])
        graph['21'] = node('ImageUpscaleWithModel',image=['18',0],upscale_model=['20',0])
        graph['22'] = node('ImageScaleBy',image=['21',0],upscale_method='lanczos',scale_by=.5)
        graph['23'] = node('VAEEncode',pixels=['22',0],vae=['11',0])
        graph['24'] = node('KSampler',model=['10',0],positive=['3',0],negative=['4',0],
                           latent_image=['23',0],seed=recipe['seed'],steps=5,cfg=1,
                           sampler_name='dpmpp_2m_sde',scheduler='beta',denoise=.33)
        graph['25'] = node('VAEDecode',samples=['24',0],vae=['11',0])
        image = ['25',0]
        if (w,h) != hires_size(method,input_width,input_height):
            graph['50'] = resize(image,w,h)
            image = ['50',0]
        graph['99'] = save(image,'variant')
        return graph
    if method in LATENT_METHODS:
        turbo=method==TURBO
        if method not in methods_for(recipe['model']):
            raise ValueError(tr('Dieses Modell unterstützt den gewählten Hires-Durchgang nicht.'))
        if fresh:
            graph=base_graph(recipe,files)
            for k in ('7','99'):
                del graph[k]
            latent=['6',0]
        else:
            graph.update(conditioning(recipe,files,turbo))
            graph['14']=node('VAEEncode',pixels=image,vae=['1',2])
            latent=['14',0]
        if method == LATENT_TWO_PASS:
            # Both targets refer to the original canvas. Keep the intermediate result latent.
            for index, stage in enumerate((LATENT, LATENT_TWO_PASS)):
                width_px, height_px = hires_size(stage, input_width, input_height)
                scale_id, sample_id = ('15', '16') if index == 0 else ('18', '19')
                graph[scale_id] = node('LatentUpscale', samples=latent, upscale_method='nearest-exact',
                                       width=width_px, height=height_px, crop='disabled')
                graph[sample_id] = sample(recipe, [scale_id, 0], second_pass=method, pass_index=index)
                latent = [sample_id, 0]
        else:
            graph['15']=node('LatentUpscaleBy',samples=latent,upscale_method='nearest-exact',scale_by=2.0 if method==SD15_LATENT else SDXL_HIRES_SCALE)
            graph['16']=sample(recipe,['15',0],second_pass=method,turbo=turbo)
            latent=['16',0]
        graph['17']=node('VAEDecode',samples=latent,vae=['1',2])
        image=['17',0]
        input_width, input_height = hires_size(method, input_width, input_height)
    if method == SD15_PIXEL:
        working = (input_width * 2, input_height * 2)
        image = upscale_stage(graph, image, files, upscaler, input_width, input_height,
                              *working, recipe, upscale_needed=True)
        graph['50'] = resize(image, *working)
        graph.update(conditioning(recipe, files))
        graph['51'] = node('VAEEncode', pixels=['50',0], vae=['1',2])
        graph['52'] = sample(recipe, ['51',0], second_pass=SD15_PIXEL)
        graph['53'] = node('VAEDecode', samples=['52',0], vae=['1',2])
        return finish_sd15(graph, ['53',0], recipe, files, method, height, final_upscaler)
    image = upscale_stage(graph, image, files, upscaler, input_width, input_height, w, h, recipe,
                          upscale_needed=uses_upscaler(method, recipe['width'], recipe['height'], h))
    if method in (SD15_LATENT, LATENT_TWO_PASS) and (input_width,input_height) == (w,h):
        graph['99'] = save(image, 'variant')
        return graph
    graph['50'] = resize(image, w, h)
    image = ['50', 0]
    if refine and method not in LATENT_METHODS:
        graph.update(conditioning(recipe, files))
        graph['51'] = node('VAEEncode', pixels=image, vae=['1', 2])
        graph['52'] = sample(recipe, ['51', 0], second_pass=PROCEDURES[2])
        graph['53'] = node('VAEDecode', samples=['52', 0], vae=['1', 2])
        graph['54'] = resize(['53', 0], w, h)
        image = ['54', 0]
    graph['99'] = save(image, 'variant')
    return graph
