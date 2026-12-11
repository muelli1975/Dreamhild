"""Comfy API graphs for the original workflows and the RestoRenate upscalers."""
from math import ceil

MODELS = {'pony': 'CyberRealistic Pony · v18.0 CoreShift',
          'semi11': 'CyberIllustrious Semi-Realistic · V1.1'}
UPSCALERS = {'ultra': '4× UltraSharp', 'vosr': 'VOSR 2.0', 'seedvr': 'SeedVR2 3B INT8'}
PROCEDURES = ('Nur Grundbild', 'Hochskalieren', 'Hochskalieren und verfeinern')
SIZES = [(1216, 832), (832, 1216), (1152, 896), (896, 1152), (1024, 1024),
         (1344, 768), (768, 1344)]
HEIGHTS = {'1080 px Höhe': 1080, '2160 px Höhe': 2160}

def target_size(width, height, output_height):
    return (round(width * output_height / height), output_height) if output_height else (width, height)

def node(kind, **inputs):
    return {'class_type': kind, 'inputs': inputs}

def conditioning(recipe, checkpoint):
    graph = {'1': node('CheckpointLoaderSimple', ckpt_name=checkpoint)}
    clip = ['1', 1]
    if recipe['model'] == 'pony':
        graph['2'] = node('CLIPSetLastLayer', clip=clip, stop_at_clip_layer=-2)
        clip = ['2', 0]
    graph['3'] = node('CLIPTextEncode', clip=clip, text=recipe['positive'])
    graph['4'] = node('CLIPTextEncode', clip=clip, text=recipe['negative'])
    return graph

def sample(recipe, latent, *, refine=False):
    return node('KSampler', model=['1', 0], positive=['3', 0], negative=['4', 0],
                latent_image=latent, seed=recipe['seed'], steps=15 if refine else 30,
                cfg=5.0, sampler_name='dpmpp_2m_sde' if refine else 'dpmpp_sde',
                scheduler='beta' if recipe['model'] == 'semi11' and not refine else 'karras',
                denoise=0.30 if refine else 1.0)

def save(image, prefix):
    return node('SaveImage', images=image, filename_prefix=prefix)

def base_graph(recipe, checkpoint):
    graph = conditioning(recipe, checkpoint)
    graph['5'] = node('EmptyLatentImage', width=recipe['width'], height=recipe['height'], batch_size=1)
    graph['6'] = sample(recipe, ['5', 0])
    graph['7'] = node('VAEDecode', samples=['6', 0], vae=['1', 2])
    graph['99'] = save(['7', 0], 'base')
    return graph

def resize(image, width, height):
    return node('ImageScale', image=image, width=width, height=height, upscale_method='lanczos', crop='disabled')

def output_graph(recipe, filename, files, upscaler, height, refine):
    graph = {'8': node('LoadImage', image=filename)}
    image = ['8', 0]
    w, h = target_size(recipe['width'], recipe['height'], height)
    if h > recipe['height']:
        if upscaler == 'ultra':
            graph['20'] = node('UpscaleModelLoader', model_name=files['ultra'])
            graph['21'] = node('ImageUpscaleWithModel', image=image, upscale_model=['20', 0])
            image = ['21', 0]
        elif upscaler == 'vosr':
            graph['20'] = node('VOSR2ModelLoader', model='VOSR2', dtype='default')
            graph['21'] = node('VOSR2Upscale', model=['20', 0], image=image,
                               upscale=max(2, ceil(h / recipe['height'])), seed=recipe['seed'],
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
    if refine:
        graph.update(conditioning(recipe, files['checkpoint']))
        tiles = dict(tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8)
        graph['51'] = node('VAEEncodeTiled', pixels=image, vae=['1', 2], **tiles)
        graph['52'] = sample(recipe, ['51', 0], refine=True)
        graph['53'] = node('VAEDecodeTiled', samples=['52', 0], vae=['1', 2], **tiles)
        graph['54'] = resize(['53', 0], w, h)
        image = ['54', 0]
    graph['99'] = save(image, 'variant')
    return graph

def prompts(model, subject):
    if model == 'pony':
        return 'score_9, score_8_up, score_7_up, ' + subject, 'lowres, bad anatomy, bad hands, watermark, signature'
    return 'masterpiece, best quality, ' + subject, 'low quality, lowres, watermark, signature'
