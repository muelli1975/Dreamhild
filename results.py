"""Recover a compatible base from ComfyUI PNGs and earlier Dreamhild files."""
from language import tr
import json
from seeds import parse_seed, png_values
from storage import CAT
from pathlib import Path
from PIL import Image
from dreamhild_workflows import sizes_for, MODELS


def checkpoint_key(filename):
    return next((key for key in MODELS if Path(CAT[key][0]['path']).name.casefold()==filename.casefold()),None)


class SettingsOnly(ValueError):
    def __init__(self,values):
        super().__init__(tr('Die PNG enthält kein passendes Grundbild.'))
        self.values=values


def read_base(path):
    with Image.open(path) as image:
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
            if 'base_pass' in values:
                recipe['base_pass']=values['base_pass']
            return recipe,image.convert('RGB')
        try:
            recipe = json.loads(image.info.get('dreamhild', ''))
        except (ValueError, TypeError, RecursionError):
            recipe = None
        if not isinstance(recipe, dict):
            raise SettingsOnly(values)
        if 'source' in recipe or 'height_output' in recipe:
            raise ValueError(tr('Bitte das ursprüngliche Grundbild wählen. Diese PNG ist eine Ausgabevariante.'))
        if (not isinstance(recipe.get('model'),str) or recipe['model'] not in MODELS or image.size not in sizes_for(recipe['model']) or
                image.size != (recipe.get('width'), recipe.get('height')) or
                type(recipe.get('seed')) is not int or parse_seed(recipe['seed']) is None or
                not all(isinstance(recipe.get(key), str) for key in ('positive', 'negative', 'subject'))):
            raise ValueError(tr('Die Bildgröße oder die gespeicherten Generierungsparameter sind ungültig.'))
        return recipe, image.convert('RGB')
