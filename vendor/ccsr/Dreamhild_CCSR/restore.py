"""CCSR-v2 single-step inference adapted from csslc/CCSR (Apache-2.0).

Use the SD 2.1 base U-Net, the latent-conditioned CCSR ControlNet and the
stage-two CCSR VAE. Model paths are local and verified by Dreamhild.
"""
import json
from pathlib import Path
import sys

import torch
from safetensors.torch import load_file

# Portable builds ship these pure Python modules outside Comfy's installation.
_lib = Path(__file__).resolve().parents[2] / 'ccsr_lib'
if _lib.is_dir() and str(_lib) not in sys.path:
    sys.path.insert(0, str(_lib))

from diffusers import AutoencoderKL, ControlNetModel, DDPMScheduler, UNet2DConditionModel
from transformers import CLIPTokenizer
from comfy.clip_model import CLIPTextModel
from comfy.ops import disable_weight_init


def config(path):
    return json.loads(path.read_text(encoding='utf-8'))


def component(root, name, device, dtype):
    directory = root / name
    settings = config(directory / 'config.json')
    filename = {'text_encoder':'model.fp16', 'unet':'diffusion_pytorch_model.fp16'}.get(name,'diffusion_pytorch_model')
    state = load_file(str(directory / (filename+'.safetensors')))
    with torch.device('meta'):
        if name == 'text_encoder':
            # Use the pinned Comfy implementation. SD 2.1 needs only token
            # features, not a pooled projection or stored position indices.
            model = CLIPTextModel(settings, dtype, 'meta', disable_weight_init).text_model
            state.pop('text_model.embeddings.position_ids')
            state = {k.removeprefix('text_model.'): v for k,v in state.items()}
        elif name == 'controlnet':
            for key in ('use_vae_encode_condition','use_image_cross_attention','use_image_cross_attention_only_decoder'):
                settings.pop(key)
            model = ControlNetModel.from_config(settings)
            model.controlnet_cond_embedding = torch.nn.Conv2d(4, 320, 3, padding=1)
            state = {k.replace('condition_conv_in.', 'controlnet_cond_embedding.'): v for k,v in state.items()}
        elif name == 'unet':
            model = UNet2DConditionModel.from_config(settings)
        else:
            model = AutoencoderKL.from_config(settings)
            model.enable_tiling()
    model.load_state_dict(state, strict=True, assign=True)
    return model.eval().to(device=device, dtype=dtype)


def starts(length, size=64, stride=32):
    last = max(0, length-size)
    return [*range(0, last, stride), last]


def predict(control, unet, noisy, condition, t, text, tick):
    # Overlap 512 px tiles by 256 px and normalize Gaussian weights at edges.
    height, width = noisy.shape[-2:]
    y, x = [torch.linspace(-.5, .5, min(64, n), device=noisy.device) for n in (height, width)]
    weight = torch.exp(-(y[:, None].square()+x.square())/.02)
    total = torch.zeros_like(noisy, dtype=torch.float32)
    count = torch.zeros_like(total[:, :1])
    for top in starts(height):
        for left in starts(width):
            area = (..., slice(top, top+64), slice(left, left+64))
            tile = noisy[area]
            down, mid = control(tile, t, encoder_hidden_states=text, controlnet_cond=condition[area],
                                return_dict=False)
            noise = unet(tile, t, encoder_hidden_states=text, down_block_additional_residuals=down,
                         mid_block_additional_residual=mid, return_dict=False)[0]
            total[area] += weight * noise.float()
            count[area] += weight
            tick()
    return total / count


@torch.inference_mode()
def restore(root, image, width, height, seed, device, progress):
    dtype = torch.float16 if device.type == 'cuda' else torch.float32
    generator = torch.Generator(device=device).manual_seed(seed)
    scale = max(1, 512/min(height, width))
    size = tuple(int(n*scale)//8*8 for n in (height, width))
    tick = progress(4 + len(starts(size[0]//8))*len(starts(size[1]//8)))
    tokenizer = CLIPTokenizer.from_pretrained(str(root/'tokenizer'), local_files_only=True)
    tokens = tokenizer('clean, high-resolution, 8k', padding='max_length', max_length=77, return_tensors='pt')
    encoder = component(root, 'text_encoder', device, dtype)
    text = encoder(tokens.input_ids.to(device), dtype=dtype)[0]
    del encoder
    tick()
    rgb = torch.nn.functional.interpolate(image[..., :3].movedim(-1,1).float(), size,
                                          mode='bicubic', antialias=True).clamp(0,1).to(device)
    vae = component(root, 'vae', device, torch.float32)
    factor = vae.config.scaling_factor
    latent = vae.encode(rgb*2-1).latent_dist.sample(generator=generator) * factor
    tick()
    schedule = DDPMScheduler.from_config(config(root/'scheduler/scheduler_config.json'))
    t = schedule.config.num_train_timesteps - 1
    alpha = schedule.alphas_cumprod[t].to(device)
    sigma = (1-alpha).sqrt()
    noisy = alpha.sqrt()*latent + sigma*torch.randn(latent.shape, generator=generator, device=device)
    control = component(root, 'controlnet', device, dtype)
    unet = component(root, 'unet', device, dtype)
    tick()
    epsilon = predict(control, unet, noisy.to(dtype), latent.to(dtype), t, text, tick)
    del unet, control
    x0 = (noisy - sigma*epsilon) / alpha.sqrt()
    decoded = (vae.decode(x0/factor).sample*.5+.5).clamp(0,1)
    # AdaIN aligns channel statistics to the resized input.
    def stats(x):
        var, mean = torch.var_mean(x, dim=(-2,-1), keepdim=True)
        return (var+1e-5).sqrt(), mean
    src_std, src_mean = stats(rgb)
    out_std, out_mean = stats(decoded)
    aligned = (decoded-out_mean) * (src_std/out_std) + src_mean
    if not torch.isfinite(aligned).all():
        raise RuntimeError('CCSR v2 produced non-finite pixel values.')
    tick()
    return aligned.clamp(0,1).movedim(1,-1).cpu()
