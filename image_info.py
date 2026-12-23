"""Read the selected file's image dimensions and recorded generation settings."""
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from PIL import Image

from language import tr
from seeds import _json_object, png_values


def _output_nodes(graph):
    """Return only inputs of the saved result, in dependency order."""
    outputs = [key for key, node in graph.items() if node['class_type'] == 'SaveImage']
    if len(outputs) != 1:
        return []
    order = TopologicalSorter()
    seen = set()
    pending = outputs.copy()
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        parents = [str(edge[0]) for edge in graph[key]['inputs'].values()
                   if isinstance(edge, list) and len(edge) == 2 and isinstance(edge[0], (str, int))
                   and str(edge[0]) in graph]
        order.add(key, *parents)
        pending.extend(parents)
    try:
        return [graph[key] for key in order.static_order()]
    except CycleError:
        return []


def _details(metadata):
    graph = {key: node for key, node in _json_object(metadata.get('prompt')).items()
             if isinstance(node, dict) and isinstance(node.get('class_type'), str)
             and isinstance(node.get('inputs'), dict)}
    lines = []
    def add(label, value):
        if type(value) in (str, int, float) and str(value).strip():
            line = f'{label} · {value}'
            if line not in lines:
                lines.append(line)

    def linked(edge):
        if isinstance(edge, list) and len(edge) == 2:
            return graph.get(str(edge[0]), {}).get('inputs', {})
        return {}

    nodes = _output_nodes(graph)
    seedvr_loaders = [linked(n['inputs'].get('model')) for n in nodes
                      if n['class_type'] == 'SeedVR2Conditioning']
    for node in nodes:
        kind, inputs = node['class_type'], node['inputs']
        if kind == 'DreamhildSana':
            add(tr('Modell'), inputs.get('checkpoint'))
        elif kind in ('CheckpointLoaderSimple', 'UNETLoader'):
            add(tr('Upscaler') if inputs in seedvr_loaders else tr('Modell'),
                inputs.get('ckpt_name', inputs.get('unet_name')))
        elif kind in ('UpscaleModelLoader', 'VOSR2ModelLoader'):
            add(tr('Upscaler'), inputs.get('model_name', inputs.get('model')))
        elif kind == 'DreamhildKandinskySR':
            add(tr('Upscaler'), 'Kandinsky ImageSR')
        tiled = kind.startswith('UltimateSDUpscale')
        if not tiled and kind not in ('KSampler', 'SamplerCustomAdvanced', 'DreamhildSana'):
            continue
        seed = inputs.get('seed', linked(inputs.get('noise')).get('noise_seed'))
        add(tr('Seed'), seed)
        steps, denoise = inputs.get('steps'), inputs.get('denoise')
        if 'sigmas' in inputs:
            schedule = linked(inputs['sigmas'])
            if 'sigmas' in schedule and inputs['sigmas'][1] == 1:
                steps = linked(schedule['sigmas']).get('steps')
                cut = schedule.get('step')
                if type(steps) is int and type(cut) is int and 0 <= cut < steps:
                    denoise, steps = (steps - cut) / steps, steps - cut
            else:
                steps = schedule.get('steps')
        fields = []
        if type(steps) is int:
            fields.append(tr('{} Schritte', steps))
        if type(denoise) in (float, int) and 0 <= denoise <= 1:
            fields.append(tr('Denoise {},{}', *f'{denoise:.2f}'.split('.')))
        width, height = inputs.get('tile_width'), inputs.get('tile_height')
        if tiled and type(width) is int and type(height) is int:
            fields.append(tr('Kacheln {} × {} px', width, height))
        mode = inputs.get('mode_type')
        if mode in ('Chess', 'Linear'):
            fields.append(tr('Schachbrett') if mode == 'Chess' else tr('Zeilenweise'))
        if fields:
            label = tr('Kacheldurchgang') if tiled else tr('Sampler')
            lines.append(' · '.join([label, *fields]))
    if not lines and (not graph or nodes):
        values = png_values(metadata)
        add(tr('Modell'), values.get('checkpoint'))
        add(tr('Seed'), values.get('seed'))
        add(tr('Upscaler'), values.get('upscale_file'))
        for key in ('Hires upscaler', 'Ultimate SD upscale upscaler', 'Steps', 'Denoising strength',
                    'Ultimate SD upscale tile_width', 'Ultimate SD upscale tile_height'):
            add(key, values.get('forge', {}).get(key))
    return lines


def image_information(path):
    path = Path(path)
    with Image.open(path) as image:
        header = [path.name, f'{image.format} · {image.width} × {image.height} px']
        details = _details(image.info) if image.format == 'PNG' else []
    return '\n'.join(header + ['', *(details or [tr('Keine auslesbaren Generierungsdaten.')])])
