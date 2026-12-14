"""Optional local SR nodes. Only Dreamhild's checked packages are added to sys.path."""
import gc
import os
from pathlib import Path
import sys

import torch
import comfy.model_management as mm
from comfy.utils import ProgressBar

sys.path.insert(0, os.environ['DREAMHILD_SR_TOOLS'])


def tick(progress):
    mm.throw_exception_if_processing_interrupted()
    progress.update(1)


class Restore:
    CATEGORY = 'Dreamhild'
    RETURN_TYPES = ('IMAGE',)
    FUNCTION = 'upscale'

    def upscale(self, image, **settings):
        mm.unload_all_models()
        try:
            with torch.inference_mode(False), torch.no_grad():
                restored = self.run(image[..., :3].movedim(-1, 1).cpu(), mm.get_torch_device(), **settings)
                result = restored.movedim(1, -1).float().cpu().contiguous()
                if not torch.isfinite(result).all():
                    raise ValueError('Non-finite pixels in restored image')
                return (result.clamp_(0, 1),)
        finally:
            gc.collect()
            mm.soft_empty_cache()


class Kandinsky(Restore):
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'image': ('IMAGE',), 'factor': ('INT', {'min': 2, 'max': 4}),
                             'creativity': ('INT', {'min': 0, 'max': 8, 'default': 4})}}

    def run(self, images, device, factor, creativity):
        if device.type != 'cuda' or torch.version.hip or not torch.cuda.is_bf16_supported(including_emulation=False):
            raise RuntimeError('Kandinsky ImageSR 2.0 Q8 requires an NVIDIA GPU with native BF16 support.')
        from kandinsky_image_sr.quantization import load_quantized_pipeline
        from kandinsky_image_sr.tiling import tile_positions
        root = Path(os.environ['DREAMHILD_KANDINSKY_ROOT'])
        pipe = load_quantized_pipeline(str(root), root/'Kandinsky-ImageSR-2.0-x1-Q8_0.gguf', device)
        size = pipe.config.tile_size // factor
        stride = int(size * (1 - pipe.config.overlap))
        rows, cols = (len(tile_positions(max(n, size), size, stride)) for n in images.shape[-2:])
        bar = ProgressBar(len(images) * rows * cols)
        hook = pipe.transformer.register_forward_hook(lambda *_: tick(bar))
        try:
            return torch.cat([pipe(x, upscale_factor=factor, creativity=creativity,
                                   output_type='pt').images for x in images.split(1)])
        finally:
            hook.remove()


class Hypir(Restore):
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'image': ('IMAGE',), 'width': ('INT', {'min': 1}),
                             'height': ('INT', {'min': 1}), 'prompt': ('STRING', {'multiline': True}),
                             'seed': ('INT', {'min': 0, 'max': 0xffffffffffffffff})}}

    def run(self, images, device, width, height, prompt, seed):
        from .hypir import restore
        return restore(Path(os.environ['DREAMHILD_HYPIR_ROOT']), images, device, width, height,
                       prompt, seed, ProgressBar, tick)


NODE_CLASS_MAPPINGS = {'DreamhildKandinskySR': Kandinsky, 'DreamhildHYPIR': Hypir}
