"""Private ComfyUI node for Dreamhild's optional CCSR v2 upscaler."""
from pathlib import Path
import torch
import folder_paths
import comfy.model_management as mm
from comfy.utils import ProgressBar


def progress(total):
    bar = ProgressBar(total)
    def tick():
        mm.throw_exception_if_processing_interrupted()
        bar.update(1)
    return tick


class CCSR:
    @classmethod
    def INPUT_TYPES(cls):
        edge = ('INT', {'default': 1024, 'min': 1, 'max': 16384})
        return {'required': {'image': ('IMAGE',), 'seed': ('INT', {'default': 0, 'min': 0, 'max': 2**64-1}),
                             'width': edge, 'height': edge}}

    RETURN_TYPES = ('IMAGE',)
    FUNCTION = 'upscale'
    CATEGORY = 'image/upscaling'

    def upscale(self, image, seed, width, height):
        from .restore import restore
        mm.unload_all_models()
        mm.soft_empty_cache()
        root = Path(folder_paths.models_dir) / 'ccsr-v2'
        try:
            return (torch.cat([restore(root, frame[None], width, height, (seed+i) % 2**64,
                                       mm.get_torch_device(), progress) for i, frame in enumerate(image)]),)
        finally:
            mm.soft_empty_cache()


NODE_CLASS_MAPPINGS = {'DreamhildCCSRv2': CCSR}
NODE_DISPLAY_NAME_MAPPINGS = {'DreamhildCCSRv2': 'CCSR v2 · Dreamhild'}
