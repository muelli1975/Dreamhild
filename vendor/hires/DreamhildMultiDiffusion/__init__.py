"""MultiDiffusion for still-image img2img: average overlapping denoiser predictions."""
from math import ceil

import torch


def tile_starts(length, tile, overlap):
    """Cover both edges and distribute windows evenly on the latent grid."""
    span = length - tile
    if span <= 0:
        return (0,)
    intervals = ceil(span / (tile - overlap))
    return tuple(round(i * span / intervals) for i in range(intervals + 1))


class DreamhildMultiDiffusion:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("MODEL",),
                             "tile_size": ("INT", {"default": 1024, "min": 512, "max": 1024, "step": 512})}}

    RETURN_TYPES = ("MODEL",)
    FUNCTION = "patch"
    CATEGORY = "Dreamhild"

    def patch(self, model, tile_size):
        from comfy.model_management import throw_exception_if_processing_interrupted
        from comfy_execution.utils import get_executing_context
        from server import PromptServer

        patched = model.clone()
        stride = model.get_model_object("latent_format").spacial_downscale_ratio
        tile = tile_size // stride
        overlap = 128 // stride
        previous = patched.model_options.get("model_function_wrapper")

        def denoise(apply_model, args):
            canvas, sigma, cond = args["input"], args["timestep"], args["c"]
            height, width = canvas.shape[-2:]
            rows = tile_starts(height, tile, overlap)
            columns = tile_starts(width, tile, overlap)
            total = len(rows) * len(columns)
            prediction = torch.zeros_like(canvas, dtype=torch.float32)
            weights = canvas.new_zeros((height, width), dtype=torch.float32)
            context = get_executing_context()
            server = getattr(PromptServer, "instance", None)
            for row, y in enumerate(rows):
                for column, x in enumerate(columns):
                    throw_exception_if_processing_interrupted()
                    if context is not None and server is not None and server.client_id is not None:
                        server.send_sync("dreamhild_multidiffusion_tile", {
                            "prompt_id": context.prompt_id, "node": context.node_id,
                            "tile": row * len(columns) + column + 1, "tiles": total,
                        }, server.client_id)
                    window = (..., slice(y, y + tile), slice(x, x + tile))
                    region = canvas[window]
                    if previous is None:
                        result = apply_model(region, sigma, **cond)
                    else:
                        result = previous(apply_model, dict(args, input=region))
                    prediction[window] += result
                    weights[window] += 1
            return prediction.div_(weights).to(canvas.dtype)

        patched.set_model_unet_function_wrapper(denoise)
        return (patched,)


NODE_CLASS_MAPPINGS = {"DreamhildMultiDiffusion": DreamhildMultiDiffusion}
