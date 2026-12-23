"""Factory presets and prompt pairs. User files never define or replace these entries."""
from unicodedata import normalize

from dreamhild_workflows import LCM_BASE, LCM_LATENT, LATENT_TWO_PASS, MODELS, PROCEDURES, UPSCALERS
from language import ENGLISH, tr
from prompting import START_PROMPT
from storage import UNIX_RUNTIME


BUILTIN_PROMPTS = {
    'Fee im nächtlichen Wald': {'prompt': START_PROMPT, 'negative': ''},
    'Fuchsfrau': {
        'prompt': "portrait of a 20 year old woman in a victorian dress, upper body visible, standing at the forefront of the scene, fox ears instead of human ears, only fox ears visible above the hair, fox ears with fur blending naturally into her strawberry-blonde hair, long plain hair naturally covering the sides of her head, no jewelry, foxy facial proportions, strawberry-blonde hair, green eyes, delicate freckles across her face, luminous reflective eyes with piercing gaze, enigmatic expression with a subtle defiant smirk, warm yet challenging aura, reaching her hand out of the frame toward the viewer, in front of a dense dark forest with twisted trees and heavy mist, dramatic low key lighting, dark horror, gothic horror, eerie unsettling atmosphere with deep blue shadows and mist, contrasted by radiant amber-golden light illuminating her figure, angelic presence shining through the darkness, strong warm-cold contrast, amber and blue color palette, volumetric lighting",
        'negative': "blurry, cartoon, anime, illustration, painting, text, watermark, cropped, distorted hands, bad anatomy, extra limbs, human ears, visible ears, side ears, extra ears, double ears, deformed ears, misplaced ears, jewelry, tiara, crown, headpiece, ornaments, accessories, hairpins, elaborate hairstyle, low quality, path, trail, road, clearing",
    },
}

CPU_PRESETS = ('CPU · DreamShaper 8 · Base', 'CPU · DreamShaper 8 · Hires Fix')
_STANDARD = dict(model=MODELS['jug'], size='1216 × 832', method=PROCEDURES[0],
                 glasses=False, height='2160 px Höhe', up=UPSCALERS['ultra'],
                 final_up=UPSCALERS['ultra'], seed='', variants=1,
                 **BUILTIN_PROMPTS['Fee im nächtlichen Wald'])
_CPU = dict(model=MODELS['dream'], size='768 × 512', glasses=False,
            height='2160 px Höhe', up=UPSCALERS['clear'], final_up=UPSCALERS['clear'],
            seed='', variants=1, **BUILTIN_PROMPTS['Fuchsfrau'])
BUILTIN_PRESETS = {
    'Standard': _STANDARD,
    CPU_PRESETS[0]: dict(_CPU, method=LCM_BASE),
    CPU_PRESETS[1]: dict(_CPU, method=LCM_LATENT),
    'StereoFine': dict(model=MODELS['illsemi'], size='1216 × 832', method=LATENT_TWO_PASS,
                       glasses=True, detail=True, height='2160 px Höhe', up=UPSCALERS['ultra'],
                       final_up=UPSCALERS['seedvr'], seed='', variants=1,
                       prompt="1girl, looking at viewer, flirty expression, smiling, curly red hair, freckles, decent makeup, chubby, big breasts, big ass, red-white-striped sweater, blue latex leggings, short white gloves, 3dglasses, red lens over right eye, blue lens over left eye, from the top of a hill, meadow, deep valley, colorful flowers, hilly terrain, trees, lake, hills in the background, cowboy shot, sunset, few scattered clouds, layers of depth, sharp background, ray tracing",
                       negative="depth of field, blur, blurry, unsharp, unsharpness, bokeh, deformed, deformed face, low quality, bad quality, bad eyes, bad hands, worst quality, (drawn, furry, illustration, cartoon, anime, comic:1.5), 3d, cgi, extra fingers, deformed teeth, watermark, logo, railing, houses, mountains"),
}

# Native packages use the classic output scaler and omit the Windows-only detail pass.
if UNIX_RUNTIME:
    BUILTIN_PRESETS['StereoFine']['final_up'] = UPSCALERS['ultra']
    del BUILTIN_PRESETS['StereoFine']['detail']


def preset_key(name, *, custom=False):
    return ('custom:' if custom else 'builtin:') + name


def selected_preset(key, custom):
    scope, _, name = key.partition(':')
    if scope == 'builtin':
        return BUILTIN_PRESETS.get(name)
    if scope == 'custom':
        return custom.get(name)
    return None


def saved_preset_key(value, custom):
    return value if isinstance(value, str) and selected_preset(value, custom) is not None else None


def _name_key(name):
    return normalize('NFC', name).casefold()


def reserved_name(name, *, prompt_only=False):
    names = tuple(BUILTIN_PROMPTS if prompt_only else BUILTIN_PRESETS)
    if not prompt_only:
        names += ('Modellvorgabe', 'Eigene Einstellungen')
    return _name_key(name) in {
        _name_key(label) for n in names for label in (n, ENGLISH.get(n, n))
    }


def custom_labels(entries, reserved, *, prompt_only=False):
    """Distinguish imported names which collide with built-ins; keep their files intact."""
    used = {_name_key(name) for name in reserved}
    own = {_name_key(name) for name in entries}
    for name in entries:
        label = name
        if _name_key(label) in used:
            label = tr('{0} (eigener Prompt)', name) if prompt_only else tr('{0} (eigenes Preset)', name)
            number = 2
            while _name_key(label) in used or _name_key(label) in own:
                label = (tr('{0} (eigener Prompt {1})', name, number) if prompt_only
                         else tr('{0} (eigenes Preset {1})', name, number))
                number += 1
        used.add(_name_key(label))
        yield name, label
