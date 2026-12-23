"""Offline SANA sampling in Dreamhild's private ComfyUI process."""
import os
from pathlib import Path
import sys

import torch
import comfy.model_management as mm
from comfy.utils import ProgressBar

WEIGHTS = Path(os.environ['DREAMHILD_SANA_MODEL'])
sys.path.insert(0, os.environ['DREAMHILD_SANA_TOOLS'])


def load_pipeline(device):
    from diffusers import (AutoencoderDC, DPMSolverMultistepScheduler, SanaPipeline,
                           SanaSprintPipeline, SanaTransformer2DModel, SCMScheduler)
    from transformers import AutoTokenizer, Gemma2Model

    directory = WEIGHTS.parents[1]
    shared = directory.parent / 'shared'
    sprint = directory.name == 'sprint'
    pipe_type = SanaSprintPipeline if sprint else SanaPipeline
    schedule = SCMScheduler if sprint else DPMSolverMultistepScheduler
    dtype = torch.bfloat16
    if device.type == 'cuda' and not torch.cuda.is_bf16_supported():
        dtype = torch.float32
    options = dict(local_files_only=True, use_safetensors=True)
    tokenizer = AutoTokenizer.from_pretrained(str(shared/'tokenizer'), local_files_only=True)
    text = Gemma2Model.from_pretrained(str(shared/'text_encoder'), dtype=dtype, **options)
    mm.throw_exception_if_processing_interrupted()
    model = SanaTransformer2DModel.from_pretrained(
        str(directory/'transformer'), variant=directory.name, torch_dtype=dtype, **options)
    mm.throw_exception_if_processing_interrupted()
    vae = AutoencoderDC.from_pretrained(str(shared/'vae'), torch_dtype=dtype, **options)
    pipe = pipe_type(tokenizer=tokenizer, text_encoder=text, transformer=model, vae=vae,
                     scheduler=schedule.from_pretrained(str(directory/'scheduler'),local_files_only=True))
    pipe.set_progress_bar_config(disable=True)
    if device.type in ('cuda', 'mps'):
        # Keep only the active component on the accelerator. Loading all three
        # at once exceeds Metal's allocation limit on smaller Macs.
        pipe.enable_model_cpu_offload(device=device)
    return pipe


class Sana:
    @classmethod
    def INPUT_TYPES(cls):
        dim = ('INT', {'min': 64, 'max': 2048, 'step': 32})
        return {'required': {
            'checkpoint': ([WEIGHTS.name],),
            'text': ('STRING', {'multiline': True}),
            'negative': ('STRING', {'multiline': True}),
            'width': dim, 'height': dim,
            'seed': ('INT', {'min':0, 'max':0xffffffffffffffff}),
            'steps': ('INT', {'min':1, 'max':50}),
            'guidance': ('FLOAT', {'min':0.0, 'max':20.0}),
        }}

    RETURN_TYPES = ('IMAGE',)
    FUNCTION = 'generate'
    CATEGORY = 'Dreamhild'
    pipe = None

    def generate(self, checkpoint, text, negative, width, height, seed, steps, guidance):
        if checkpoint != WEIGHTS.name:
            raise ValueError('Unexpected SANA checkpoint')
        device = mm.get_torch_device()
        mm.unload_all_models()
        mm.soft_empty_cache()
        progress = ProgressBar(steps)
        def advance(pipe, index, timestep, kwargs):
            mm.throw_exception_if_processing_interrupted()
            progress.update_absolute(index + 1, steps)
            return kwargs

        if self.pipe is None:
            self.pipe = load_pipeline(device)
        mm.throw_exception_if_processing_interrupted()
        options = {} if WEIGHTS.parents[1].name=='sprint' else {'negative_prompt':negative}
        try:
            image = self.pipe(prompt=text, width=width, height=height, num_inference_steps=steps,
                              guidance_scale=guidance, generator=torch.Generator('cpu').manual_seed(seed),
                              callback_on_step_end=advance, use_resolution_binning=False,
                              output_type='pt', **options).images
            mm.throw_exception_if_processing_interrupted()
            return (image.permute(0, 2, 3, 1).float().cpu().contiguous(),)
        except Exception:
            self.pipe = None
            raise


NODE_CLASS_MAPPINGS = {'DreamhildSana': Sana}
