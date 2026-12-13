"""Recover a compatible base from ComfyUI PNGs."""
from language import tr
from seeds import png_values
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
            if values.get('glasses') and key in GLASSES_MODELS:
                recipe['glasses']=True
            if 'base_pass' in values:
                recipe['base_pass']=values['base_pass']
            return recipe,image.convert('RGB')
        raise SettingsOnly(values)
