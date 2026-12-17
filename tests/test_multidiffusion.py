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
    def test_overlap_average_edges_and_flux_positions(self):
        from vendor.hires.DreamhildMultiDiffusion import DreamhildMultiDiffusion

        for stride, alignment in ((8, 1), (8, 2), (16, 1)):
            with self.subTest(stride=stride, alignment=alignment):
                network = (object() if (stride, alignment) == (8, 1)
                           else SimpleNamespace(process_img=True, patch_size=alignment))
                model = Mock()
                model.get_model_object.side_effect = dict(
                    latent_format=SimpleNamespace(spacial_downscale_ratio=stride),
                    diffusion_model=network).__getitem__
                model.clone.return_value.model_options = {}
                api = Mock()
                with patch.dict(sys.modules, {'comfy.model_management': api,
                                              'comfy_execution.utils': api, 'server': api}):
                    patched, = DreamhildMultiDiffusion().patch(model, 512)
                    wrapper = patched.set_model_unet_function_wrapper.call_args.args[0]
                    tile = 512 // stride
                    width = tile + 128 // stride
                    canvas = torch.arange(width).float().expand(1, 1, tile, width)
                    sigma = torch.tensor([.3])
                    def predict(region, timestep, **cond):
                        self.assertIs(timestep, sigma)
                        x = int(region[0, 0, 0, 0])
                        if hasattr(network, 'process_img'):
                            rope = cond['transformer_options']['rope_options']
                            self.assertEqual(rope['shift_x'], x // alignment)
                        return torch.full_like(region, x)
                    result = wrapper(predict, dict(input=canvas, timestep=sigma, c={}))
                offset = width - tile
                expected = torch.zeros_like(canvas)
                expected[..., offset:tile] = offset/2
                expected[..., tile:] = offset
                torch.testing.assert_close(result, expected)
                self.assertEqual(api.throw_exception_if_processing_interrupted.call_count, 2)
