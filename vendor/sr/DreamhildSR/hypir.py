"""Dreamhild's local inference adapter for the HYPIR SD2 checkpoint.

Method and inference settings: https://github.com/XPixelGroup/HYPIR
Weights are separate, subject to the authors' non-commercial terms.
"""
import torch
import torch.nn.functional as F


def merge_adapter(net, path):
    # The SD2 release uses rank = alpha = 256, so the LoRA multiplier is 1.
    weights = torch.load(path, weights_only=True, map_location='cpu', mmap=True)
    a, b = '.lora_A.default.weight', '.lora_B.default.weight'
    targets = [name[:-len(a)] for name in weights if name.endswith(a)]
    if not targets or set(weights) != {name + suffix for name in targets for suffix in (a, b)}:
        raise ValueError('Unexpected HYPIR SD2 adapter keys')
    for name in targets:
        param = net.get_submodule(name).weight
        down = weights[name + a].flatten(1).float()
        up = weights[name + b].flatten(1).float()
        delta = (up @ down).view_as(param)
        param.add_(delta.to(param))


def offsets(n):
    return [*range(0, n - 512, 256), n - 512]


def tiled(x, positions, src, dst, process, advance):
    """Blend overlap at the output resolution of each of the three passes."""
    side = 512 // dst
    axis = (torch.arange(side, device=x.device) - (side - 1) / 2) / side
    g = torch.exp(-0.5 * (axis / .1).square())
    mask = torch.outer(g, g)
    total = None
    for top, left in positions:
        i, j = top // src, left // src
        part = process(x[..., i:i+512//src, j:j+512//src])
        if total is None:
            h, w = (n * src // dst for n in x.shape[-2:])
            total = torch.zeros((*part.shape[:2], h, w), device=x.device)
            denom = torch.zeros((h, w), device=x.device)
        y, z = top // dst, left // dst
        total[..., y:y+side, z:z+side].addcmul_(part.float(), mask)
        denom[y:y+side, z:z+side].add_(mask)
        advance()
    return total.div_(denom)


def match_colors(result, ref):
    # Replace the low-frequency residual with the input's colors.
    diff = ref - result
    taps = result.new_tensor([.25, .5, .25])
    kernel = torch.outer(taps, taps).expand(3, 1, 3, 3)
    for radius in (1, 2, 4, 8, 16):
        diff = F.conv2d(F.pad(diff, [radius]*4, mode='replicate'), kernel,
                        groups=3, dilation=radius)
    return result + diff


def restore(root, images, device, width, height, prompt, seed, progress, tick):
    from diffusers import AutoencoderKL, DDPMScheduler, UNet2DConditionModel
    from transformers import CLIPTokenizer, CLIPTextModel
    base = root / 'sd21'
    dtype = torch.bfloat16 if device.type == 'cuda' and torch.cuda.is_bf16_supported() else torch.float32
    tokenizer = CLIPTokenizer.from_pretrained(str(base/'tokenizer'), local_files_only=True)
    tokens = tokenizer(prompt, padding='max_length', max_length=77, truncation=True, return_tensors='pt')
    local = dict(local_files_only=True, use_safetensors=True)
    encoder = CLIPTextModel.from_pretrained(str(base/'text_encoder'), **local).eval()
    context = encoder(tokens.input_ids)[0].to(device, dtype)
    del encoder
    net = UNet2DConditionModel.from_pretrained(str(base/'unet'), variant='fp16', **local).eval()
    merge_adapter(net, root/'HYPIR_sd2.pth')
    net.to(device, dtype)
    vae = AutoencoderKL.from_pretrained(str(base/'vae'), **local).eval().to(device, dtype)
    schedule = DDPMScheduler.from_pretrained(str(base/'scheduler'), local_files_only=True)
    alpha = schedule.alphas_cumprod[200].to(device)
    scale = vae.config.scaling_factor
    rng = torch.Generator(device=device).manual_seed(seed)

    def predict(tile):
        latent = tile * scale
        noise = net(latent, 200, encoder_hidden_states=context).sample
        return (latent.float() - (1 - alpha).sqrt() * noise.float()) / (alpha.sqrt() * scale)

    def encode(tile):
        return vae.encode(tile).latent_dist.sample(generator=rng)

    ratio = max(1, 512 / min(width, height))
    h, w = round(height * ratio), round(width * ratio)
    bottom, right = -h % 8, -w % 8
    positions = [(i, j) for i in offsets(h+bottom) for j in offsets(w+right)]
    bar = progress(3 * len(positions) * len(images))

    def advance():
        tick(bar)

    results = []
    for image in images.split(1):
        ref = F.interpolate(image, (height, width), mode='bicubic').to(device)
        src = F.interpolate(ref, (h, w), mode='bicubic') if ratio > 1 else ref
        src = F.pad(src * 2 - 1, (0, right, 0, bottom))
        z = tiled(src.to(dtype), positions, 1, 8, encode, advance)
        pred = tiled(z.to(dtype), positions, 8, 8, predict, advance)
        out = tiled(pred.to(dtype), positions, 8, 1, lambda t: vae.decode(t).sample, advance)
        rgb = (out[..., :h, :w] + 1) / 2
        rgb = F.interpolate(rgb, (height, width), mode='bicubic', antialias=True)
        results.append(match_colors(rgb, ref).cpu())
    return torch.cat(results)
