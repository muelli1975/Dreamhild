"""Portable platform contracts. Unix targets are an isolated engineering preview."""
from pathlib import Path
import os
import sys

NVIDIA, AMD, CPU, MPS = 'nvidia', 'amd', 'cpu', 'mps'
COMFY_COMMIT = '2c75dc1b379a59e0880619d029607af5169a62ef'
TORCH_VERSION = '2.14.0'
VISION_VERSION = '0.29.0'
LINUX_TORCH_INDEX = {NVIDIA: 'cu130', AMD: 'rocm7.2', CPU: 'cpu'}

def platform_for(system):
    if system.startswith('linux'):
        return 'linux'
    if system == 'darwin':
        return 'macos'
    if system == 'win32':
        return 'windows'
    raise ValueError(system)

def device_config(platform):
    if platform == 'windows':
        return ({NVIDIA: 'NVIDIA', AMD: 'AMD (ROCm) · experimentell', CPU: 'CPU'},
                NVIDIA, {NVIDIA: 'runtime', CPU: 'runtime', AMD: 'runtime_amd'})
    if platform == 'linux':
        return ({CPU: 'CPU', NVIDIA: 'NVIDIA (CUDA) · experimentell', AMD: 'AMD (ROCm) · experimentell'},
                CPU, {CPU: 'runtime_linux_cpu', NVIDIA: 'runtime_linux_cuda', AMD: 'runtime_linux_rocm'})
    if platform == 'macos':
        return ({MPS: 'Apple Metal (MPS)', CPU: 'CPU'}, MPS,
                {MPS: 'runtime_macos_mps', CPU: 'runtime_macos_cpu'})
    raise ValueError(platform)

def target_platform(code):
    # Source checkout tests historically exercise the Windows runtime. Packaged
    # Unix apps select their native platform; source preview requires explicit opt-in.
    return platform_for(sys.platform) if (sys.platform == 'win32' or
        code.name == '_internal' or os.environ.get('DREAMHILD_UNIX_PREVIEW') == '1') else 'windows'

def python_path(root, platform):
    return root / ('python_embeded/python.exe' if platform == 'windows' else 'venv/bin/python')

def device_type(compute):
    return {CPU: 'cpu', MPS: 'mps', AMD: 'cuda', NVIDIA: 'cuda'}[compute]

def compute_probe(compute):
    if compute == CPU:
        return 'import torch; assert (torch.ones(1, device="cpu") + 1).item() == 2'
    if compute == MPS:
        return ('import torch; assert torch.backends.mps.is_available(); '
                'assert (torch.ones(1, device="mps") + 1).item() == 2; print("Apple Metal (MPS)")')
    kind = 'hip' if compute == AMD else 'cuda'
    return (f'import torch; assert torch.version.{kind} and torch.cuda.is_available(); '
            'assert (torch.ones(1, device="cuda") + 1).item() == 2; print(torch.cuda.get_device_name(0))')

def supported_models(models, platform):
    # Standard checkpoints are the first integration candidates. Native kernel /
    # precision / memory checks on the modern pipelines are still outstanding.
    from dreamhild_workflows import DISTILLED
    return {k:v for k,v in models.items() if platform == 'windows' or k not in DISTILLED}

def supported_upscalers(upscalers, platform, compute):
    restricted = {'vosr', 'seedvr', 'seedvr7', 'kandinsky'} if platform != 'windows' else set()
    if compute != NVIDIA:
        restricted.add('kandinsky')
    return {k:v for k,v in upscalers.items() if k not in restricted}
