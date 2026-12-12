"""Read the base recipe from a Dreamhild PNG, including version 0.1.0."""
from language import tr
import json
from seeds import parse_seed
from PIL import Image
from dreamhild_workflows import sizes_for, MODELS


def read_base(path):
    with Image.open(path) as image:
        try:
            recipe = json.loads(image.info.get('dreamhild', ''))
        except (ValueError, TypeError):
            recipe = None
        if image.format != 'PNG' or not isinstance(recipe, dict):
            raise ValueError(tr('Diese Datei enthält kein Dreamhild-Grundbild.'))
        if 'source' in recipe or 'height_output' in recipe:
            raise ValueError(tr('Bitte das ursprüngliche Grundbild wählen. Diese PNG ist eine Ausgabevariante.'))
        if (not isinstance(recipe.get('model'),str) or recipe['model'] not in MODELS or image.size not in sizes_for(recipe['model']) or
                image.size != (recipe.get('width'), recipe.get('height')) or
                type(recipe.get('seed')) is not int or parse_seed(recipe['seed']) is None or
                not all(isinstance(recipe.get(key), str) for key in ('positive', 'negative', 'subject'))):
            raise ValueError(tr('Die Bildgröße oder die gespeicherten Generierungsparameter sind ungültig.'))
        return recipe, image.convert('RGB')
