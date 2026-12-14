"""Open compatible ComfyUI base images and their numbered Dreamhild variants."""
import re
from typing import NamedTuple
from language import tr
from output_names import BASE_STEM, LABEL, UPSCALER_NAMES, result_group, variant_pattern
from dreamhild_workflows import CLASSIC, LATENT, LATENT_TWO_PASS, PROCEDURES, SD15, SD15_LATENT, SD15_PIXEL, TURBO
from seeds import png_values, _json_object
from storage import CAT
from pathlib import Path
from PIL import Image
from dreamhild_workflows import sizes_for, MODELS, GLASSES_MODELS


def checkpoint_key(filename):
    return next((key for key in MODELS if Path(CAT[key][0]['path']).name.casefold()==filename.casefold()),None)


class SettingsOnly(ValueError):
    def __init__(self,values):
        super().__init__(tr('Die PNG enthält kein passendes Grundbild.'))
        self.values=values


def series_marker(info):
    """Only use a local ID. Never follow a file name or path from a PNG."""
    extra = _json_object(info.get('workflow')).get('extra')
    link = extra.get('dreamhild') if isinstance(extra,dict) else None
    if isinstance(link,dict) and link.get('role') in ('base','variant'):
        identifier = link.get('id')
        if isinstance(identifier,str) and re.fullmatch('[a-f0-9]{32}',identifier):
            return identifier,link['role']
    return None,None


_IMAGE_ERRORS = (OSError,ValueError,SyntaxError,Image.DecompressionBombError)


def file_marker(path):
    try:
        with Image.open(path) as source:
            return series_marker(source.info)
    except _IMAGE_ERRORS:
        return None,None


def read_base(path):
    with Image.open(path) as image:
        if image.format!='PNG':
            raise ValueError(tr('Bitte eine PNG-Datei wählen.'))
        image.load()
        values=png_values(image.info)
        group_id, role = series_marker(image.info)
        if role == 'variant':
            raise SettingsOnly(values)
        key=checkpoint_key(values.get('checkpoint',''))
        if (key and values.get('base') and values.get('size')==image.size and image.size in sizes_for(key)
                and 'seed' in values and 'positive' in values and 'negative' in values):
            recipe=dict(model=key,checkpoint=MODELS[key],width=image.width,height=image.height,
                        positive=values['positive'],negative=values['negative'],
                        subject=values['positive'],seed=values['seed'])
            if group_id:
                recipe['group_id'] = group_id
            if values.get('glasses') and key in GLASSES_MODELS:
                recipe['glasses']=True
            if 'base_pass' in values:
                recipe['base_pass']=values['base_pass']
            return recipe,image.convert('RGB')
        raise SettingsOnly(values)


class ImageGroup(NamedTuple):
    base: tuple | None
    image: Image.Image | None
    variants: list
    selected: int
    selected_image: Image.Image | None


_VARIANT = re.compile(rf'(.+)_([0-9]{{2,}})_({LABEL})_[0-9]+x[0-9]+', re.I)


def saved_variant(base, number, label, *, latent=False):
    """Recover the operation for further processing without running an imported graph."""
    recipe = dict(base, file_number=number)
    if label.startswith('LUT-'):
        from looks import catalog
        name, _, strength = label[4:].rpartition('-')
        for key, entry in catalog().items():
            if (strength.isdecimal() and 0 <= int(strength) <= 100 and
                    name in ('-'.join(entry[field].split()) for field in ('name', 'name_en'))):
                return dict(recipe, method='lut', lut={'id':key, 'strength':int(strength)})
        return dict(recipe, method='lut', saved_label=label)
    sd15 = base['model'] in SD15
    method = PROCEDURES[1]
    rest = label
    for prefix, operation in [('Hires-2-Pass',LATENT_TWO_PASS), ('Hires',SD15_LATENT if sd15 else LATENT),
                              ('Ultimate',CLASSIC), ('DMD2',TURBO), ('Refine',PROCEDURES[2])]:
        if label == prefix or label.startswith(prefix+'-'):
            method, rest = operation, label[len(prefix):].lstrip('-')
            break
    # A name may contain a Hires upscaler and a separate output upscaler.
    keys = []
    for _ in range(2):
        if not rest:
            break
        match = next(((key, name) for key, name in UPSCALER_NAMES.items()
                      if rest == name or rest.startswith(name+'-')), None)
        if not match:
            break
        keys.append(match[0])
        rest = rest[len(match[1]):].lstrip('-')
    if rest or (method == CLASSIC and not sd15):
        # Keep older, no longer selectable methods viewable by their file label.
        return dict(recipe, method=method, saved_label=label)
    if method == SD15_LATENT and keys and not latent:
        method = SD15_PIXEL
    if keys and method != CLASSIC:
        recipe['upscaler'] = keys.pop(0)
    if keys:
        recipe['final_upscaler'] = keys[0]
    return dict(recipe, method=method)


def read_group(path):
    """Names group legacy PNGs. New files can also identify a renamed base by ID."""
    path = Path(path)
    group_id, role = file_marker(path)
    chosen = _VARIANT.fullmatch(path.stem)
    numbered = chosen is not None and int(chosen[2]) > 0
    is_variant = role == 'variant' or (not role and numbered)
    group = chosen[1] if is_variant and numbered else result_group(path)
    pattern = variant_pattern(group)
    members = [p for p in path.parent.iterdir() if p.suffix.lower()=='.png'
               and not p.is_symlink() and p.is_file()]
    original = path
    if is_variant:
        bases = [p for p in members if p != path and result_group(p).casefold()==group.casefold()]
        if group_id:
            bases = [p for p in bases if file_marker(p)==(group_id,'base')]
            if not bases:
                # Read only PNG headers on the recovery path. Never match by seed.
                bases = [p for p in members if p!=path and not pattern.fullmatch(p.name)
                         and file_marker(p)==(group_id,'base')]
        original = bases[0] if len(bases)==1 else None
    base = image = None
    if original:
        try:
            recipe,original_image = read_base(original)
            if recipe.get('group_id') == group_id:
                base = (original,recipe,None)
                image = original_image
        except _IMAGE_ERRORS:
            if not is_variant:
                raise
    # A renamed base may have variants under both the old and new names.
    recover = group_id and (not original or not BASE_STEM.fullmatch(original.stem) or (not numbered and is_variant))
    files = []
    for item in members:
        if item == original:
            continue
        match = pattern.fullmatch(item.name)
        if match and int(match[1]) > 0:
            files.append((int(match[1]), item, match[2], (int(match[3]),int(match[4]))))
        elif recover:
            candidate = _VARIANT.fullmatch(item.stem)
            if candidate and int(candidate[2]) > 0 and file_marker(item)==(group_id,'variant'):
                files.append((int(candidate[2]),item,candidate[3],None))
    if is_variant and not numbered and role=='variant':
        files.append((0,path,path.stem,None))
    variants, selected, selected_image = [], 0, None
    for number, item, label, size in sorted(files):
        try:
            with Image.open(item) as source:
                if source.format != 'PNG' or (size and source.size != size):
                    raise ValueError(tr('Die Bildgröße stimmt nicht mit dem Dateinamen überein.'))
                other_id, other_role = series_marker(source.info)
                if other_role=='base' or other_id != group_id:
                    continue
                size = source.size
                # SD 1.5 pixel and latent passes share the old Hires-<upscaler> label.
                latent = (base and base[1]['model'] in SD15 and label.startswith('Hires-') and
                          any(isinstance(node,dict) and node.get('class_type') in ('LatentUpscaleBy','LatentUpscale')
                              for node in _json_object(source.info.get('prompt')).values()))
                if item == path:
                    selected_image = source.convert('RGB')
                    selected = len(variants) + int(base is not None)
        except _IMAGE_ERRORS:
            if item == path:
                raise
            continue
        if base and number:
            details = saved_variant(base[1], number, label, latent=latent)
        else:
            details = dict(method='view',saved_label=label)
            if number:
                details['file_number'] = number
        variants.append(((item, details, None), size))
    if is_variant and selected_image is None:
        raise ValueError(tr('Die gewählte Variante konnte nicht geöffnet werden.'))
    return ImageGroup(base,image,variants,selected,selected_image)
