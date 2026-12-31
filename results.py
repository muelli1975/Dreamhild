"""Open compatible ComfyUI base images and their numbered Dreamhild variants."""
import os
import re
from collections import OrderedDict
from contextlib import nullcontext
from typing import NamedTuple
from language import tr
from output_names import LABEL, UPSCALER_NAMES, result_group, variant_pattern
from dreamhild_workflows import BASE_METHODS, DETAIL_MODELS, SIGNATURE, ULTIMATE, LATENT, LATENT_METHODS, LATENT_TWO_PASS, PROCEDURES, SD15, SD15_LATENT, SD15_PIXEL, TURBO, LCM_LATENT, LCM_PIXEL
from seeds import png_values, _json_object
from storage import CAT
from pathlib import Path
from PIL import Image, ImageOps
from dreamhild_workflows import sizes_for, MODELS, GLASSES_MODELS, methods_for


class ResultImageCache:
    """Keep recently decoded RGB images for navigation within one result series."""

    def __init__(self, max_bytes=256 * 1024**2):
        self.max_bytes = max_bytes
        self.entries = OrderedDict()

    @staticmethod
    def _stamp(stat):
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns

    def clear(self):
        self.entries.clear()

    def read(self, path):
        path = Path(path)
        # Compare the identity of the open file so replacements and deletions
        # are visible even when the previous image is still cached.
        with path.open('rb') as stream:
            stamp = self._stamp(os.fstat(stream.fileno()))
            previous = self.entries.pop(path, None)
            if previous is not None and previous[0] == stamp:
                self.entries[path] = previous
                return previous[1]
            with Image.open(stream) as source:
                image = source.convert('RGB')
        # Pillow's RGB pixel buffer uses four bytes per pixel.
        size = image.width * image.height * 4
        if size <= self.max_bytes:
            self.entries[path] = (stamp, image, size)
            used = sum(entry[2] for entry in self.entries.values())
            while used > self.max_bytes or len(self.entries) > 4:
                _, (_, _, evicted_size) = self.entries.popitem(last=False)
                used -= evicted_size
        return image


def checkpoint_key(filename):
    name = filename.casefold()
    return next((key for key in MODELS if Path(CAT[key][0]['path']).name.casefold()==name),None)


def forge_checkpoint(filename, digest):
    matches = []
    for key in MODELS:
        entry = CAT[key][0]
        path = Path(entry['path'])
        name_matches = filename.casefold() in (path.name.casefold(), path.stem.casefold())
        if re.fullmatch(r'[0-9a-fA-F]{10,64}', digest):
            if entry.get('sha256','').startswith(digest.lower()):
                matches.append(key)
        elif name_matches:
            matches.append(key)
    return matches[0] if len(matches) == 1 else None


class SettingsOnly(ValueError):
    def __init__(self,values):
        super().__init__(tr('Die PNG enthält kein passendes Grundbild.'))
        self.values=values


def read_base(path):
    with Image.open(path) as image:
        return _read_base(image)


def _read_base(image):
    if image.format!='PNG':
        raise ValueError(tr('Bitte eine PNG-Datei wählen.'))
    image.load()
    values=png_values(image.info)
    key=checkpoint_key(values.get('checkpoint',''))
    if (key and values.get('base') and values.get('size')==image.size and image.size in sizes_for(key)
            and 'seed' in values and 'positive' in values and 'negative' in values):
        recipe=dict(model=key,checkpoint=MODELS[key],width=image.width,height=image.height,
                    positive=values['positive'],negative=values['negative'],
                    subject=values['positive'],seed=values['seed'])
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
        return dict(method='view', file_number=number, saved_label=label)
    if base['model'] in DETAIL_MODELS and label.startswith(('Detail-', 'Feet-')):
        for prefix, field in (('Detail-', 'detail'), ('Feet-', 'feet')):
            if label.startswith(prefix):
                recipe[field] = True
                label = label[len(prefix):]
        base_method = dict(zip(('Base', 'Base-LCM', 'Base-DMD2'), BASE_METHODS)).get(label)
        if base_method in methods_for(base['model']):
            return dict(recipe, method=base_method)
    if label == 'Direct':
        return dict(recipe,method=PROCEDURES[1],direct=True)
    sd15 = base['model'] in SD15
    method = PROCEDURES[1]
    rest = label
    for prefix, operation in [('LCM-Hires-Latent',LCM_LATENT), ('LCM-Hires-Upscaler',LCM_PIXEL), ('Hires-2-Pass',LATENT_TWO_PASS), ('Hires',SD15_LATENT if sd15 else LATENT),
                              ('UltimateSDUpscale',ULTIMATE), ('Signature',SIGNATURE), ('DMD2',TURBO), ('Refine',PROCEDURES[2])]:
        if label == prefix or label.startswith(prefix+'-'):
            method, rest = operation, label[len(prefix):].lstrip('-')
            break
    # A name may contain a Hires upscaler and a separate output upscaler.
    explicit_hires = method == ULTIMATE and rest.startswith('Hires-')
    if explicit_hires:
        rest = rest[len('Hires-'):]
    keys = []
    for _ in range(2):
        if not rest:
            break
        match = next(((key, name) for key, name in sorted(UPSCALER_NAMES.items(), key=lambda item: -len(item[1]))
                      if rest == name or rest.startswith(name+'-')), None)
        if not match:
            break
        keys.append(match[0])
        rest = rest[len(match[1]):].lstrip('-')
    if rest or method not in methods_for(base['model']) or (explicit_hires and not keys):
        # Unrecognized file labels are view-only, never mapped to a current operation.
        return dict(method='view', file_number=number, saved_label=label)
    if method == SD15_LATENT and keys and not latent:
        method = SD15_PIXEL
    if method == ULTIMATE:
        recipe['upscaler'] = keys.pop(0) if explicit_hires else 'ultra'
    elif keys and method not in (SIGNATURE, *LATENT_METHODS):
        recipe['upscaler'] = keys.pop(0)
    if keys:
        recipe['final_upscaler'] = keys[0]
    return dict(recipe, method=method)


def read_group(path, *, selected_source=None):
    """Open one PNG group in numeric order. Keep only the selected pair in memory."""
    path = Path(path)
    chosen = _VARIANT.fullmatch(path.stem)
    is_variant = chosen is not None and int(chosen[2]) > 0
    group = chosen[1] if is_variant else result_group(path)
    pattern = variant_pattern(group)
    bases, files = [], []
    for item in path.parent.iterdir():
        if item.suffix.lower() != '.png' or not item.stem.casefold().startswith(group.casefold()):
            continue
        if item.is_symlink() or not item.is_file():
            continue
        match = pattern.fullmatch(item.name)
        if match and int(match[1]) > 0:
            files.append((int(match[1]), item, match[2], (int(match[3]), int(match[4]))))
        elif is_variant and result_group(item).casefold() == group.casefold():
            bases.append(item)
    original = path if not is_variant else (bases[0] if len(bases)==1 else None)
    base = image = None
    if original is not None:
        try:
            if original == path and selected_source is not None:
                recipe, image = _read_base(selected_source)
            else:
                recipe, image = read_base(original)
            base = (original,recipe,None)
        except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):
            if not is_variant:
                raise
    variants, selected, selected_image = [], 0, None
    for number, item, label, size in sorted(files):
        try:
            opened = nullcontext(selected_source) if item == path and selected_source is not None else Image.open(item)
            with opened as source:
                if source.format != 'PNG' or source.size != size:
                    raise ValueError(tr('Die Bildgröße stimmt nicht mit dem Dateinamen überein.'))
                # SD 1.5 pixel and latent passes share the Hires-<upscaler> label.
                method_label = label.removeprefix('Detail-').removeprefix('Feet-')
                latent = (base and base[1]['model'] in SD15 and method_label.startswith('Hires-') and
                          any(isinstance(node,dict) and node.get('class_type') in ('LatentUpscaleBy','LatentUpscale')
                              for node in _json_object(source.info.get('prompt')).values()))
                if item == path:
                    selected_image = source.convert('RGB')
                    selected = len(variants) + int(base is not None)
        except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):
            if item == path:
                raise
            continue
        if base:
            details = saved_variant(base[1], number, label, latent=latent)
        else:
            details = dict(method='view',saved_label=label,file_number=number)
        variants.append(((item, details, None), size))
    if is_variant and selected_image is None:
        raise ValueError(tr('Die gewählte Variante konnte nicht geöffnet werden.'))
    return ImageGroup(base,image,variants,selected,selected_image)

def open_image(path):
    """Recognize saved series first. All other supported images are pixel inputs."""
    with Image.open(path) as source:
        if source.format in ('AVIF', 'WEBP', 'GIF', 'PNG') and getattr(source, 'n_frames', 1) != 1:
            raise ValueError('Ein Einzelbild wählen. / Select a still image.')
        if path.suffix.lower() == '.png':
            try:
                group = read_group(path, selected_source=source)
            except ValueError:
                group = None
            if group and group.base and (not group.selected or group.variants[group.selected-1][0][1].get('method') != 'view'):
                return group
        if source.mode.startswith('I;16'):
            source = source.convert('I').point(lambda value: value * (1.0 / 257) + 0.5).convert('L')
        image = ImageOps.exif_transpose(source).convert('RGB')
    recipe = dict(width=image.width, height=image.height)
    return ImageGroup((path, recipe, None), image, [], 0, None)
