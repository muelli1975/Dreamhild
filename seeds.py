"""Seed parsing and variation sequence follow RestoRenate 1.5."""
import json
import secrets

MAX_SEED=2**64-1
MAX_VARIANTS=100
VARIANT_COUNTS={str(n):n for n in range(1,MAX_VARIANTS+1)}

def variation_seeds(seed,count):
    if seed is None:
        return secrets.SystemRandom().sample(range(2**63-1),count)
    return [(seed+offset)%(MAX_SEED+1) for offset in range(count)]

def parse_seed(value):
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 20:
        value = int(value)
    return value if type(value) is int and 0 <= value <= MAX_SEED else None


def seed_from_metadata(metadata):
    try:
        recipe=json.loads(metadata.get('dreamhild',''))
    except (ValueError,TypeError,RecursionError):
        recipe=None
    if isinstance(recipe,dict) and parse_seed(recipe.get('seed')) is not None:
        return parse_seed(recipe['seed'])
    # The API graph preserves the exact seed, including values above 2**53.
    for field in ('prompt', 'workflow'):
        raw = metadata.get(field)
        if not isinstance(raw, str):
            continue
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        if not isinstance(data, dict):
            continue
        nodes = data.values() if field == 'prompt' else data.get('nodes', [])
        if field == 'workflow' and not isinstance(nodes, list):
            continue
        seeds = set()
        for node in nodes:
            if not isinstance(node, dict):
                continue
            kind = node.get('class_type' if field == 'prompt' else 'type')
            if kind not in ('KSampler', 'KSamplerAdvanced', 'RandomNoise'):
                continue
            if field == 'prompt':
                inputs = node.get('inputs')
                value = inputs.get('seed' if kind == 'KSampler' else 'noise_seed') if isinstance(inputs, dict) else None
            else:
                widgets = node.get('widgets_values')
                slot = int(kind == 'KSamplerAdvanced')
                value = widgets[slot] if isinstance(widgets, list) and len(widgets) > slot else None
            seed = parse_seed(value)
            if seed is not None:
                seeds.add(seed)
        if len(seeds) > 1:
            return None
        if seeds:
            return seeds.pop()
    return None
