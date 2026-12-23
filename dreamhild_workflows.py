"""Comfy API graphs for the original workflows and the RestoRenate upscalers."""
from language import tr
from math import ceil
from typing import NamedTuple
import re
from generation_models import NEW_MODELS, NEW_SIZES, NEW_ROLES, modern_graph

SANA_MODELS = {'sana15': 'SANA 1.5 · 1.6B', 'sprint': 'SANA-Sprint · 1.6B'}
MODELS = {'pony': 'CyberRealistic Pony · v18.0 CoreShift',
          'ponysemi': 'CyberRealistic Pony Semi-Realistic · v5',
          'ponyultra': 'Pony Realism · v2.3 ULTRA',
          'cyberxl': 'CyberRealistic XL · v10.0',
          'perfect': 'PerfectDeliberate · v10',
          'illsemi': 'CyberIllustrious Semi-Realistic · V1.1',
          'ill': 'CyberIllustrious · V10', 'real': 'RealVisXL · V5.0',
          'jug': 'Juggernaut XL · Ragnarok',
          'art': 'Art Universe · 8 SDXL',
          'night': 'NightVision XL · V900',
          'dream': 'DreamShaper 8 · SD 1.5', 'photon': 'Photon V1 · SD 1.5',
          'rev': 'ReV Animated V2 Rebirth · SD 1.5',
          'cyber': 'CyberRealistic Final · SD 1.5',
          'dreamxl': 'DreamShaper XL · 1.0 Alpha 2',
          'z': 'Z-Image Turbo',
          'zanime': 'Z-Anime · Distill 8-Step FP8', 'flux': 'FLUX.2 [klein] 4B',
          'schnell': 'FLUX.1 [schnell]',
          **NEW_MODELS, **SANA_MODELS}
SDXL_MODELS = ('real','jug','art','night','cyberxl','dreamxl')
ILLUSTRIOUS_MODELS = ('illsemi','ill','perfect')
PONY_MODELS = ('pony','ponysemi','ponyultra')
GLASSES_MODELS = frozenset((*SDXL_MODELS, *ILLUSTRIOUS_MODELS, *PONY_MODELS))
Z_MODELS = ('z','zanime')
FLUX_MODELS = ('schnell', 'flux', 'flux3')
DISTILLED = (*Z_MODELS, *FLUX_MODELS, 'qwen2512', 'anima', 'sprint')
from upscale_sizes import upscale_size
from upscalers import UPSCALERS
PROCEDURES = ('Nur Grundbild', 'Hochskalieren', 'Hochskalieren und verfeinern')
SIZES = [(1216, 832), (832, 1216), (1024, 1024), (1152, 896), (896, 1152),
         (1344, 768), (768, 1344), (1536, 640), (640, 1536)]
WORK_SIZE = '2× Grundgröße'  # Stable settings key. The menu displays the localized Hires size.
def output_size(method, choice, width, height, side_pixels='2160'):
    if method in BASE_METHODS:
        return width, height
    if choice == WORK_SIZE and method in HIRES_SIZES:
        return hires_size(method, width, height)
    return upscale_size((width, height), choice, side_pixels)


def selected_height(method, choice, width, height):
    if method in BASE_METHODS:
        return 0
    return output_size(method, choice, width, height)[1]


def target_size(width, height, output_height):
    return (round(width * output_height / height), output_height) if output_height else (width, height)

def node(kind, **inputs):
    return {'class_type': kind, 'inputs': inputs}

SDXL_HIRES_SCALE = 1.5
SEEDVR_VAE_TILES = dict(tile_size=512, overlap=128, temporal_size=4096, temporal_overlap=8)
SDXL_HIRES_VAE_TILES = dict(tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8)
LATENT = 'Latent verfeinern und hochskalieren'
LATENT_TWO_PASS = 'Hires Fix · Latent 2-Pass'
TURBO = 'DMD2 · Hires Fix'
SIGNATURE = 'Hires Fix · Signature'
ULTIMATE = 'Ultimate SD Upscale'
TURBO_BASE = 'DMD2 · Base'
SD15_LATENT = 'Latent vergrößern und verfeinern'
SD15_PIXEL = 'Bild vergrößern und verfeinern'
LCM_BASE = 'LCM · Base'
LCM_LATENT = 'LCM · Hires Fix · Latent'
LCM_PIXEL = 'LCM · Hires Fix · Upscaler'
LCM_METHODS = (LCM_BASE, LCM_LATENT, LCM_PIXEL)
LCM_HIRES = (LCM_LATENT, LCM_PIXEL)
LCM_REFINE_STEPS = {SD15_LATENT: 4, SD15_PIXEL: 4}
SD15_HIRES = (SD15_LATENT, SD15_PIXEL, *LCM_HIRES)

def ordinary_method(method):
    return {LCM_BASE: PROCEDURES[0], LCM_LATENT: SD15_LATENT, LCM_PIXEL: SD15_PIXEL}.get(method, method)

def use_lcm(recipe):
    return recipe['model'] in SD15 and recipe.get('base_pass') == 'lcm'

LATENT_METHODS = (LATENT, LATENT_TWO_PASS, TURBO, SD15_LATENT, LCM_LATENT)
HIRES_SIZES = (SIGNATURE, ULTIMATE, *SD15_HIRES, LATENT, LATENT_TWO_PASS, TURBO)


class OriginalHires(NamedTuple):
    first: str
    steps: int
    denoise: float


# Individual workflows keep the checkpoint's sampler, scheduler and CFG.
ORIGINAL_HIRES = {
    'dream': OriginalHires('NMKD 8×', 15, .50),
    'photon': OriginalHires('RealESRGAN 4×', 10, .45),
    'rev': OriginalHires('Remacri 4×', 36, .55),

    'cyber': OriginalHires('NickelbackFS 4×', 12, .30),
}
SD15 = tuple(ORIGINAL_HIRES)
SD15_ULTIMATE_TILE = 512
SD15_SIZES = [(768,512), (512,768), (512,512), (640,512), (512,640), (768,576), (576,768), (768,432), (432,768)]
# Selection order: 3:2 first (model default pair), square, then other ratios
# from narrower to wider. Each supported landscape/portrait pair stays together.
Z_SIZES = [(1536,1024), (1024,1536), (1216,832), (832,1216), (1248,832), (832,1248),
           (1024,1024), (1152,896), (896,1152), (1152,864), (864,1152),
           (1280,720), (720,1280), (1344,768), (768,1344), (1920,1088), (1088,1920),
           (1344,576), (576,1344)]
FLUX_SIZES = [(1536,1024), (1024,1536), (1248,832), (832,1248), (1024,1024),
              (1280,720), (720,1280)]
# Steps, CFG, sampler, scheduler and denoise for each ordinary image pass.
BASE = {
    'dreamxl': (30,8,'dpmpp_2s_ancestral','normal',1),

    'perfect': (30,6,'euler_ancestral','normal',1),
    'cyberxl': (30,4.5,'dpmpp_2m_sde','karras',1),
    'ponysemi': (24,7,'euler_ancestral','normal',1),
    'ponyultra': (30,6.5,'dpmpp_2m_sde','karras',1),

    'pony': (30,5,'dpmpp_2m_sde','karras',1), 'illsemi': (30,5,'dpmpp_sde','karras',1),
    'real': (30,7,'dpmpp_sde','karras',1), 'jug': (30,5,'dpmpp_2m_sde','karras',1),
    'ill': (30,5,'dpmpp_2m_sde','exponential',1), 'z': (9,1,'euler_ancestral','beta',1),
    'art': (28,5,'dpmpp_2m_sde_heun','exponential',1),
    'night': (30,2.5,'dpmpp_2m_sde','sgm_uniform',1),
    'zanime': (8,1,'euler_ancestral','beta',1),
    'cyber': (30,5,'dpmpp_sde','karras',1),
    'rev': (30,8.5,'dpmpp_2m','karras',1),
    'dream': (30,9,'dpmpp_2m_sde','karras',1), 'photon': (20,6,'dpmpp_2m','karras',1),
}
REFINE = {key: (15, *values[1:4], .30) for key,values in BASE.items()}
SD15_PASSES = {SD15_LATENT: (20, .55), SD15_PIXEL: (15, .35)}

METHOD_NAMES = {
    PROCEDURES[0]: 'Base', PROCEDURES[1]: 'Skalieren', PROCEDURES[2]: 'Hires Fix · Upscaler',
    LATENT: 'Hires Fix · Latent', LATENT_TWO_PASS: LATENT_TWO_PASS, TURBO_BASE: 'DMD2 · Base', TURBO: 'DMD2 · Hires Fix',
    SD15_LATENT: 'Hires Fix · Latent', SD15_PIXEL: 'Hires Fix · Upscaler',
    SIGNATURE: SIGNATURE, ULTIMATE: ULTIMATE,
    **{method: method for method in LCM_METHODS},
}

def sizes_for(key):
    """The first size is the family default and fallback for incompatible sizes."""
    if key in NEW_SIZES: return NEW_SIZES[key]
    if key in FLUX_MODELS: return FLUX_SIZES
    return SD15_SIZES if key in SD15 else Z_SIZES if key in Z_MODELS else SIZES

def methods_for(key):
    if key in DISTILLED or key in SANA_MODELS:
        return PROCEDURES[:2]
    if key in SD15:
        return (*PROCEDURES[:2], SD15_LATENT, SD15_PIXEL, *LCM_METHODS, ULTIMATE, SIGNATURE)
    return (*PROCEDURES, LATENT, LATENT_TWO_PASS, ULTIMATE, TURBO_BASE, TURBO)


def method_groups(key):
    """Presentation only: split ordinary and optionally accelerated workflows."""
    methods = methods_for(key)
    accelerated = tuple(method for method in methods if method in (*LCM_METHODS, TURBO_BASE, TURBO))
    if not accelerated:
        return ((None, methods),)
    ordinary = tuple(method for method in methods if method not in accelerated)
    # Place pixel-space refinement before latent refinement in every family.
    # Keep methods_for() and all canonical workflow keys unchanged.
    if key in SD15:
        ordinary = (*PROCEDURES[:2], SD15_PIXEL, SD15_LATENT, ULTIMATE, SIGNATURE)
        accelerated = (LCM_BASE, LCM_PIXEL, LCM_LATENT)
    return (('Standardverfahren', ordinary), ('Beschleunigte Verfahren', accelerated))



def use_glasses(recipe):
    return recipe.get('glasses') is True and recipe['model'] in GLASSES_MODELS


def conditioning(recipe, files, turbo=False):
    key = recipe['model']
    if key in Z_MODELS:
        return {'1':node('UNETLoader',unet_name=files['z_model'],weight_dtype='default'),
                '2':node('CLIPLoader',clip_name=files['z_text'],type='lumina2',device='default'),
                '3':node('CLIPTextEncode',clip=['2',0],text=recipe['positive']),
                '4':node('ConditioningZeroOut',conditioning=['3',0]),
                '10':node('ModelSamplingAuraFlow',model=['1',0],shift=3.5 if key=='zanime' else 3.0),
                '11':node('VAELoader',vae_name=files['z_vae'])}
    graph = {'1': node('CheckpointLoaderSimple', ckpt_name=files['checkpoint'])}
    clip = ['1', 1]
    model = ['1', 0]
    if use_glasses(recipe):
        graph['9'] = node('LoraLoader',model=model,clip=clip,lora_name=files['glasses'],
                          strength_model=1.0,strength_clip=1.0)
        model,clip = ['9',0],['9',1]
    if use_lcm(recipe):
        graph['80'] = node('LoraLoaderModelOnly', model=model, lora_name=files['lcm'],
                           strength_model=1.0)
        graph['81'] = node('ModelSamplingDiscrete', model=['80',0], sampling='lcm', zsnr=False)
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
    graph['3'] = node('CLIPTextEncode', clip=clip, text=text)
    graph['4'] = node('CLIPTextEncode', clip=clip, text=recipe['negative'])
    return graph

def sample(recipe, latent, *, second_pass=None, turbo=False, pass_index=0):
    key = recipe['model']
    steps,cfg,sampler,scheduler,denoise = BASE[key]
    if second_pass == SIGNATURE:
        preset = ORIGINAL_HIRES[key]
        steps,denoise = preset.steps,preset.denoise
    elif second_pass in SD15_PASSES:
        steps,denoise = SD15_PASSES[second_pass]
    elif second_pass is not None:
        steps,cfg,sampler,scheduler,denoise = REFINE[key]
        if second_pass == LATENT:
            denoise=.6
        elif second_pass == LATENT_TWO_PASS:
            denoise=(.55, .45)[pass_index]
    if turbo:
        steps,cfg,sampler,scheduler,denoise = (4 if second_pass is not None else 8),1.5,'euler_ancestral','beta',(.6 if second_pass is not None else 1)
    if use_lcm(recipe):
        steps,cfg,sampler,scheduler = (6 if second_pass is None else LCM_REFINE_STEPS[second_pass]),1.0,'lcm','sgm_uniform'
    return node('KSampler',model=['81' if use_lcm(recipe) else '10' if turbo or key in Z_MODELS else '9' if use_glasses(recipe) else '1',0],positive=['3',0],negative=['4',0],
                latent_image=latent,seed=recipe['seed'],steps=steps,cfg=cfg,sampler_name=sampler,
                scheduler=scheduler,denoise=denoise)

def save(image, prefix):
    return node('SaveImage', images=image, filename_prefix=prefix)

def base_graph(recipe, files):
    if isinstance(files,str):
        files={'checkpoint':files}
    if recipe['model'] in SANA_MODELS:
        key = recipe['model']
        if (recipe['width'], recipe['height']) not in sizes_for(key):
            raise ValueError(tr('Das gewählte Verfahren ist für dieses Modell nicht verfügbar.'))
        return {
            '6': node('DreamhildSana', checkpoint=f'diffusion_pytorch_model.{key}.safetensors',
                      text=recipe['positive'], negative='' if key=='sprint' else recipe['negative'],
                      width=recipe['width'], height=recipe['height'], seed=recipe['seed'],
                      steps=2 if key=='sprint' else 18, guidance=4.5 if key=='sprint' else 5.0),
            '99': save(['6', 0], 'base'),
        }
    if recipe['model'] in NEW_MODELS:
        return modern_graph(recipe, files)
    if recipe['model'] == 'schnell':
        return {
            '1': node('UNETLoader', unet_name=files['flux_model'], weight_dtype='default'),
            '2': node('DualCLIPLoader', clip_name1=files['flux_clip'], clip_name2=files['flux_text'],
                      type='flux', device='default'),
            '3': node('CLIPTextEncode', clip=['2', 0], text=recipe['positive']),
            '4': node('ConditioningZeroOut', conditioning=['3', 0]),
            '5': node('EmptySD3LatentImage', width=recipe['width'], height=recipe['height'], batch_size=1),
            '6': node('KSampler', model=['1', 0], seed=recipe['seed'], steps=4, cfg=1.0,
                      sampler_name='euler', scheduler='simple', denoise=1.0,
                      positive=['3', 0], negative=['4', 0], latent_image=['5', 0]),
            '11': node('VAELoader', vae_name=files['flux_vae']),
            '7': node('VAEDecode', samples=['6', 0], vae=['11', 0]),
            '99': save(['7', 0], 'base')}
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
    if z and (width % 16 or height % 16):
        raise ValueError(f'Z-Image: {width} × {height} is not aligned to 16 pixels')
    graph['5'] = node('EmptySD3LatentImage' if z else 'EmptyLatentImage',
                      width=width, height=height, batch_size=1)
    graph['6'] = sample(recipe, ['5', 0], turbo=turbo)
    graph['7'] = node('VAEDecode', samples=['6', 0], vae=['11',0] if z else ['1',2])
    graph['99'] = save(['7',0], 'base')
    return graph

def resize(image, width, height):
    return node('ImageScale', image=image, width=width, height=height, upscale_method='lanczos', crop='disabled')

BASE_METHODS = (PROCEDURES[0], LCM_BASE, TURBO_BASE)
DETAIL_MODELS = frozenset((*SD15, *GLASSES_MODELS))


def detail_regions(graph, image, recipe, files):
    regions = ['hand', 'face'] if recipe.get('detail') else []
    if recipe.get('feet'):
        regions.append('foot')
    if not regions:
        return image
    key = recipe['model']
    if key not in DETAIL_MODELS:
        raise ValueError('Unsupported detailer checkpoint')
    # Use the original checkpoint and text conditioning even for LCM/DMD2 base images.
    # A separate namespace keeps accelerated sampling patches out of the local redraw.
    original = dict(recipe, base_pass=None)
    if 'detail-1' not in graph:
        for slot, spec in conditioning(original, files).items():
            inputs = {field: ['detail-' + value[0], value[1]] if isinstance(value, list) else value
                      for field, value in spec['inputs'].items()}
            graph['detail-' + slot] = node(spec['class_type'], **inputs)
    _, cfg, sampler, scheduler, _ = BASE[key]
    guide = 512 if key in SD15 else 1024
    for region in regions:
        detector = 'detect-' + region
        output = 'redraw-' + region
        graph[detector] = node('UltralyticsDetectorProvider', model_name='bbox/' + files['detail_'+region])
        graph[output] = node('FaceDetailer', image=image,
                             model=['detail-9' if use_glasses(original) else 'detail-1', 0],
                             clip=graph['detail-3']['inputs']['clip'], vae=['detail-1', 2],
                             positive=['detail-3', 0], negative=['detail-4', 0],
                             bbox_detector=[detector, 0], seed=recipe['seed'], steps=20, cfg=cfg,
                             sampler_name=sampler, scheduler=scheduler, denoise={'hand':.50, 'face':.35, 'foot':.40}[region],
                             guide_size=guide, guide_size_for=region=='face', max_size=guide,
                             feather=8, noise_mask=True, force_inpaint=region!='face',
                             bbox_threshold=.5, bbox_dilation=10, bbox_crop_factor=1.5 if region=='face' else 2.5,
                             sam_detection_hint='center-1', sam_dilation=0, sam_threshold=.93,
                             sam_bbox_expansion=0, sam_mask_hint_threshold=.7, sam_mask_hint_use_negative='False',
                             drop_size=10, wildcard='', cycle=1)
        if region == 'face':
            graph['face-sam'] = node('SAMLoader', model_name=files['detail_sam'], device_mode='AUTO')
            graph[output]['inputs']['sam_model_opt'] = ['face-sam', 0]
        image = [output, 0]
    return image


def signature_graph(recipe,filename,files,*,fresh=False,final_upscaler="ultra",height=2160,upscale_target=None):
    """Model-specific 2× refinement, tiled Siax pass and selectable output scaling."""
    key=recipe['model']
    if key not in ORIGINAL_HIRES:
        raise ValueError(tr('Hires Fix · Signature ist nur für SD 1.5 verfügbar.'))
    if fresh:
        graph=base_graph(recipe,files)
        del graph['99']
        image=['7',0]
    else:
        graph=conditioning(recipe,files)
        graph['8']=node('LoadImage',image=filename)
        image=['8',0]
    graph['45']=node('UpscaleModelLoader',model_name=files['signature_first'])
    graph['39']=node('ImageUpscaleWithModel',image=image,upscale_model=['45',0])
    graph['41']=resize(['39',0],0,recipe['height']*2)
    graph['42']=node('VAEEncode',pixels=['41',0],vae=['1',2])
    graph['10']=sample(recipe,['42',0],second_pass=SIGNATURE)
    graph['20']=node('VAEDecode',samples=['10',0],vae=['1',2])
    graph['40']=node('UpscaleModelLoader',model_name=files['siax'])
    _,cfg,sampler,scheduler,_=BASE[key]
    image = detail_regions(graph, ['20',0], recipe, files)
    graph['47'] = ultimate_node(image=image, model=['1',0], positive=['3',0], negative=['4',0],
                                vae=['1',2], upscale_model=['40',0], upscale_by=1.5, seed=recipe['seed'],
                                steps=20, cfg=cfg, sampler_name=sampler, scheduler=scheduler,
                                denoise=.20, tile_size=SD15_ULTIMATE_TILE)
    image = ['47',0]
    return finish_hires(graph, image, recipe, files, SIGNATURE, height, final_upscaler, upscale_target)

def ultimate_node(*, tile_size, kind='UltimateSDUpscale', **inputs):
    return node(kind, **inputs, mode_type='Chess', tile_width=tile_size, tile_height=tile_size,
                mask_blur=8, tile_padding=32, seam_fix_mode='None', seam_fix_denoise=1.,
                seam_fix_width=64, seam_fix_mask_blur=8, seam_fix_padding=16,
                force_uniform_tiles=True, tiled_decode=False, batch_size=1)


def ultimate_graph(recipe, filename, files, upscaler, height, final_upscaler, target):
    key = recipe['model']
    if ULTIMATE not in methods_for(key):
        raise ValueError(tr('Das gewählte Verfahren ist für dieses Modell nicht verfügbar.'))
    # Use the checkpoint's own conditioning, guidance and VAE. The actual saved
    # base image is the input, including when opening a previous generation.
    graph = base_graph(dict(recipe, base_pass=None), files)
    vae = graph.pop('7')['inputs']['vae']
    sampling = graph.pop('6')['inputs']
    del graph['5'], graph['99']
    tile = SD15_ULTIMATE_TILE if key in SD15 else 1024
    denoise = .25
    graph['8'] = node('LoadImage', image=filename)
    kind = 'UltimateSDUpscale'
    params = {name: sampling[name] for name in
              ('model', 'positive', 'negative', 'cfg', 'sampler_name', 'scheduler')}
    params.update(steps=20, denoise=denoise)
    source_size = recipe['width'], recipe['height']
    working = hires_size(ULTIMATE, *source_size)
    if upscaler in ('lanczos', 'seedvr', 'seedvr7', 'vosr', 'kandinsky'):
        # These choices produce an image, while the combined Ultimate node takes model weights.
        image = upscale_stage(graph, ['8', 0], files, upscaler, *source_size, *working, recipe,
                              upscale_needed=True, seed_start=100)
        graph['39'] = resize(image, *working)
        kind += 'NoUpscale'
        params['upscaled_image'] = ['39', 0]
    else:
        role = weight_role(upscaler, *source_size, *working)
        graph['40'] = node('UpscaleModelLoader', model_name=files[role])
        params.update(image=['8', 0], upscale_by=2., upscale_model=['40', 0])
    graph['47'] = ultimate_node(kind=kind, vae=vae, seed=recipe['seed'], tile_size=tile, **params)
    image = detail_regions(graph, ['47',0], recipe, files)
    return finish_hires(graph, image, recipe, files, ULTIMATE, height, final_upscaler, target)


def sdxl_hires_size(width, height):
    # LatentUpscaleBy rounds in latent space; SDXL decodes each unit to 8 pixels.
    return tuple(8 * round((edge // 8) * SDXL_HIRES_SCALE) for edge in (width, height))

def hires_size(method, width, height):
    if method == PROCEDURES[2]:
        return target_size(width, height, 2160)
    if method == SIGNATURE:
        # Model-specific 2x pass followed by Ultimate SD Upscale at 1.5x.
        return width * 3, height * 3
    if method in (*SD15_HIRES, LATENT_TWO_PASS, ULTIMATE):
        return width * 2, height * 2
    if method in (LATENT, TURBO):
        return sdxl_hires_size(width, height)
    return width, height

def enlarges(source, target):
    return target[0] > source[0] or target[1] > source[1]


def uses_upscaler(method, width, height, output_height, output_width=0):
    """Whether the primary upscaler is needed for this procedure."""
    method = ordinary_method(method)
    if method == PROCEDURES[1]:
        return enlarges((width, height), (output_width, output_height))
    if method in (SIGNATURE, PROCEDURES[0], TURBO_BASE):
        return False
    if method == PROCEDURES[2]:
        return height < hires_size(method, width, height)[1]
    working = hires_size(method, width, height)
    return method in (SD15_PIXEL, ULTIMATE) or enlarges(working, (output_width, output_height))

def weight_role(upscaler, width, height, target_w, target_h):
    if upscaler == 'esrplus':
        return 'esrplus2' if target_w <= 2*width and target_h <= 2*height else 'esrplus4'
    return upscaler


def output_scaler(method, width, height, target, choice):
    """Effective output stage after refinement. None means save at working size."""
    working = hires_size(method, width, height)
    if target == working:
        return None
    return choice if enlarges(working, target) else 'lanczos'


def finish_hires(graph, image, recipe, files, method, height, choice, target=None):
    width, base_height = recipe['width'], recipe['height']
    working = hires_size(method, width, base_height)
    target = target or target_size(width, base_height, height)
    final = output_scaler(method, width, base_height, target, choice)
    if final is not None:
        loader, operation, scale = ('50','49','48') if method == SIGNATURE else ('55','56','54')
        image = upscale_stage(graph, image, files, final, *working, *target, recipe,
                              upscale_needed=True, loader=loader, operation=operation, seed_start=60)
        graph[scale] = resize(image, *target)
        image = [scale, 0]
    elif method == PROCEDURES[2] and (working[0] // 8 * 8, working[1]) != target:
        # The SDXL VAE crops to whole latent pixels. Restore the exact export width.
        graph['54'] = resize(image, *target)
        image = ['54', 0]
    graph['99'] = save(image, 'variant')
    return graph


def upscale_stage(graph, image, files, upscaler, input_width, input_height, w, h, recipe, *,
                  upscale_needed, loader='20', operation='21', seed_start=40):
    if not upscale_needed or upscaler == 'lanczos':
        return image

    def load(slot, kind, **inputs):
        # Reuse weights shared by the Hires and output stages. Real-ESRGAN
        # can resolve to different files for the two enlargement factors.
        spec = node(kind, **inputs)
        for key, existing in graph.items():
            if existing == spec:
                return [key, 0]
        graph[slot] = spec
        return [slot, 0]

    if upscaler == 'kandinsky':
        # The model provides native 2x and 4x. Avoid a 4x pass when 2x suffices.
        factor = 2 if w <= 2*input_width and h <= 2*input_height else 4
        graph[operation] = node('DreamhildKandinskySR', image=image, factor=factor, creativity=4)
        return [operation, 0]
    if upscaler in ('seedvr', 'seedvr7'):
        resized, pre, vae_id, model_id, encode, cond, sampler, decode, post = (
            str(i) for i in range(seed_start, seed_start+9))
        graph[resized] = resize(image, w + w % 2, h + h % 2)
        graph[pre] = node('SeedVR2Preprocess', resized_images=[resized, 0])
        vae = load(vae_id, 'VAELoader', vae_name=files['seed_vae'])
        model = load(model_id, 'UNETLoader', unet_name=files['seed_model7' if upscaler=='seedvr7' else 'seed_model'], weight_dtype='default')
        graph[encode] = node('VAEEncodeTiled', vae=vae, pixels=[pre, 0], **SEEDVR_VAE_TILES)
        graph[cond] = node('SeedVR2Conditioning', model=model, vae_conditioning=[encode, 0])
        graph[sampler] = node('KSampler', model=model, positive=[cond, 0], negative=[cond, 1],
                              latent_image=[encode, 0], seed=recipe['seed'], steps=1, cfg=1,
                              sampler_name='euler', scheduler='simple', denoise=1)
        graph[decode] = node('VAEDecodeTiled', vae=vae, samples=[sampler, 0], **SEEDVR_VAE_TILES)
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
                 final_upscaler='ultra', upscale_target=None):
    if recipe.get('model') in SANA_MODELS and (refine or method not in (None, PROCEDURES[1])):
        raise ValueError(tr('Das gewählte Verfahren ist für dieses Modell nicht verfügbar.'))
    if method is not None and method not in METHOD_NAMES:
        raise ValueError(tr('Unbekanntes Verfahren: {}', method))
    if method in BASE_METHODS and (recipe.get('detail') or recipe.get('feet')):
        graph = {'8': node('LoadImage', image=filename)}
        image = detail_regions(graph, ['8', 0], recipe, files)
        graph['99'] = save(image, 'variant')
        return graph
    if method == ULTIMATE:
        return ultimate_graph(recipe, filename, files, upscaler, height, final_upscaler, upscale_target)
    if method in LCM_METHODS:
        if recipe['model'] not in SD15 or method == LCM_BASE:
            raise ValueError(tr('Dieses Modell unterstützt den gewählten Hires-Durchgang nicht.'))
        recipe = dict(recipe, base_pass='lcm')
    elif recipe.get('base_pass') == 'lcm':
        # The selected procedure, not the source PNG, controls refinement.
        recipe = dict(recipe)
        recipe.pop('base_pass')
    method = ordinary_method(method)
    if method==SIGNATURE:
        return signature_graph(recipe,filename,files,fresh=fresh,final_upscaler=final_upscaler,height=height,upscale_target=upscale_target)
    if recipe.get('model') in SD15 and method not in (PROCEDURES[1], *SD15_HIRES):
        raise ValueError(tr('Dieses Modell unterstützt den gewählten Hires-Durchgang nicht.'))
    if method is None:
        method = PROCEDURES[2] if refine else PROCEDURES[1]
    graph = {'8': node('LoadImage', image=filename)}
    image = ['8', 0]
    if method == PROCEDURES[1]:
        image = detail_regions(graph, image, recipe, files)
    input_width, input_height = recipe['width'], recipe['height']
    w, h = upscale_target or target_size(input_width, input_height, height)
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
        image = detail_regions(graph, ['17',0], recipe, files)
        input_width, input_height = hires_size(method, input_width, input_height)
        upscaler = final_upscaler
    if method in (SD15_PIXEL, PROCEDURES[2]):
        working = hires_size(method, input_width, input_height)
        image = upscale_stage(graph, image, files, upscaler, input_width, input_height,
                              *working, recipe, upscale_needed=working[1] > input_height)
        graph['50'] = resize(image, *working)
        graph.update(conditioning(recipe, files))
        tiles = SDXL_HIRES_VAE_TILES if recipe['model'] in SDXL_MODELS else {}
        graph['51'] = node('VAEEncodeTiled' if tiles else 'VAEEncode', pixels=['50',0], vae=['1',2], **tiles)
        graph['52'] = sample(recipe, ['51',0], second_pass=method)
        graph['53'] = node('VAEDecodeTiled' if tiles else 'VAEDecode', samples=['52',0], vae=['1',2], **tiles)
        image = detail_regions(graph, ['53',0], recipe, files)
        return finish_hires(graph, image, recipe, files, method, height, final_upscaler, upscale_target)
    image = upscale_stage(graph, image, files, upscaler, input_width, input_height, w, h, recipe,
                          upscale_needed=uses_upscaler(method, recipe['width'], recipe['height'], h, w))
    if (input_width,input_height) == (w,h):
        graph['99'] = save(image, 'variant')
        return graph
    graph['50'] = resize(image, w, h)
    image = ['50', 0]
    graph['99'] = save(image, 'variant')
    return graph
