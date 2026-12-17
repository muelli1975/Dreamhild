"""MultiDiffusion for still-image img2img: average overlapping denoiser predictions."""
from math import ceil

import torch


def tile_starts(length, tile, overlap, alignment):
    """Cover both edges and distribute windows evenly on the model's patch grid."""
    span = length - tile
    if span <= 0:
        return (0,)
    intervals = ceil(span / (tile - overlap))
    return tuple(round(i * (span // alignment) / intervals) * alignment for i in range(intervals + 1))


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
        network = model.get_model_object("diffusion_model")
        # FLUX denotes image positions in patch units. SD UNets have no such grid.
        flux = hasattr(network, "process_img")
        alignment = network.patch_size if flux else 1
        tile = tile_size // stride
        overlap = 128 // stride
        previous = patched.model_options.get("model_function_wrapper")

        def denoise(apply_model, args):
            canvas, sigma, cond = args["input"], args["timestep"], args["c"]
            height, width = canvas.shape[-2:]
            rows = tile_starts(height, tile, overlap, alignment)
            columns = tile_starts(width, tile, overlap, alignment)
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
                    local = cond
                    if flux:
                        options = cond.get("transformer_options", {})
                        rope = dict(options.get("rope_options", {}))
                        rope["shift_y"] = rope.get("shift_y", 0) + y // alignment
                        rope["shift_x"] = rope.get("shift_x", 0) + x // alignment
                        local = dict(cond, transformer_options=dict(options, rope_options=rope))
                    if previous is None:
                        result = apply_model(region, sigma, **local)
                    else:
                        result = previous(apply_model, dict(args, input=region, c=local))
                    prediction[window] += result
                    weights[window] += 1
            return prediction.div_(weights).to(canvas.dtype)

        patched.set_model_unet_function_wrapper(denoise)
        return (patched,)


NODE_CLASS_MAPPINGS = {"DreamhildMultiDiffusion": DreamhildMultiDiffusion}
