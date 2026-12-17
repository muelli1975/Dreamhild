"""Small CPU-only numerical regression for the bundled Comfy model wrapper."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

try:
    import torch
except ImportError:
    torch = None


@unittest.skipIf(torch is None, "requires the image backend's PyTorch")
class MultiDiffusion(unittest.TestCase):
    def test_overlap_average_at_both_tile_sizes(self):
        from vendor.hires.DreamhildMultiDiffusion import DreamhildMultiDiffusion

        for tile_size in (512, 1024):
            with self.subTest(tile_size=tile_size):
                stride = 8
                model = Mock()
                model.get_model_object.return_value = SimpleNamespace(spacial_downscale_ratio=stride)
                model.clone.return_value.model_options = {}
                api = Mock()
                with patch.dict(sys.modules, {'comfy.model_management': api,
                                              'comfy_execution.utils': api, 'server': api}):
                    patched, = DreamhildMultiDiffusion().patch(model, tile_size)
                    wrapper = patched.set_model_unet_function_wrapper.call_args.args[0]
                    tile = tile_size // stride
                    width = tile + 128 // stride
                    canvas = torch.arange(width).float().expand(1, 1, tile, width)
                    sigma = torch.tensor([.3])
                    def predict(region, timestep, **cond):
                        self.assertIs(timestep, sigma)
                        x = int(region[0, 0, 0, 0])
                        return torch.full_like(region, x)
                    result = wrapper(predict, dict(input=canvas, timestep=sigma, c={}))
                offset = width - tile
                expected = torch.zeros_like(canvas)
                expected[..., offset:tile] = offset/2
                expected[..., tile:] = offset
                torch.testing.assert_close(result, expected)
                self.assertEqual(api.throw_exception_if_processing_interrupted.call_count, 2)
