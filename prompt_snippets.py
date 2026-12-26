"""Prompt fragments and their reference sources. Families group the menu entries."""
from dataclasses import dataclass
import re

from prompting import PONY_SCORES


@dataclass(frozen=True)
class Snippet:
    text: str
    source: str
    kind: str = 'tags'
    label: str = ''


SOURCES = {
    'Lykon · Modellkarte': 'https://huggingface.co/Lykon/dreamshaper-8',
    'Fooocus · SAI-Stile': 'https://github.com/lllyasviel/Fooocus/blob/main/sdxl_styles/sdxl_styles_sai.json',
    'Community · Promptgalerie': 'https://stablediffusion.fr/prompts',
    'Onoma AI · Modellkarte': 'https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0',
    'Community · PonyXL-Leitfaden': 'https://docs.moescape.ai/image-and-video-generation-guide/ponyxl-model-guide',
    'Cyberdelia · Pony v18': 'https://cyberdelia.nl/models/cyberrealistic-pony',
    'Cyberdelia · CyberRealistic Final': 'https://civitai.com/models/15003?modelVersionId=2681234',
    'Photon · Modellbeschreibung': 'https://civitai.com/models/84728?modelVersionId=90072',
    'SG161222 · RealVisXL v5': 'https://huggingface.co/SG161222/RealVisXL_V5.0',
    'SG161222 · Realistic Vision v5': 'https://huggingface.co/SG161222/Realistic_Vision_V5.0_noVAE',
    'Black Forest Labs · Promptbeispiel': 'https://help.bfl.ai/articles/7592221790-how-do-i-generate-quickly-with-flux-2-klein',
    'Black Forest Labs · Promptleitfaden': 'https://github.com/black-forest-labs/skills/blob/master/skills/flux-image-best-practices/AGENTS.md',
    'Black Forest Labs · T2I-Leitfaden': 'https://github.com/black-forest-labs/skills/blob/master/skills/flux-image-best-practices/rules/t2i-prompting.md',
    'Chroma · Promptleitfaden': 'https://github.com/easydiffusion/chromaforge/blob/main/levzzz_chroma_guide.md#prompting',
    'Mage · Chroma-Promptleitfaden': 'https://www.mage.space/models/chroma/prompting-guide',
    'CircleStone Labs · Anima': 'https://huggingface.co/circlestone-labs/Anima',
    'CircleStone Labs · Anima Turbo 1.2': 'https://civitai.com/models/2458426?modelVersionId=3497765',
    'Dreamhild · Modellbeispiele': 'https://github.com/muelli1975/Dreamhild/blob/v1.0/assets/examples.json',
}

WATERMARK = Snippet('watermark, text, signature, logo', 'Community · Promptgalerie')
PORTRAIT = Snippet(
    'weird eyes, mutated hands, ugly, drawing, illustration, low quality, watermark, tiling, mutation, '
    'poorly drawn hands, poorly drawn face, bad anatomy, missing fingers, crooked teeth, extra fingers, '
    'disfigured, error, abstract, 3d render, cgi, fused fingers',
    'Dreamhild · Projektbeispiel', label='weird eyes, mutated hands, ugly, …')
# Compact, consciously selected medium prefixes adapted from the referenced
# guides and templates. They are not claims of identical effects on every model.
CATALOG = {
    'Allgemein': {
        'Bildmedium': (
            Snippet('A photograph of', 'Chroma · Promptleitfaden', 'medium'),
            Snippet('A 35mm film photograph of', 'Black Forest Labs · T2I-Leitfaden', 'medium'),
            Snippet('A cinematic film still showing', 'Fooocus · SAI-Stile', 'medium'),
            Snippet('A black and white photograph of', 'Black Forest Labs · T2I-Leitfaden', 'medium'),
            Snippet('An oil painting depicting', 'Black Forest Labs · T2I-Leitfaden', 'medium'),
            Snippet('A watercolor painting of', 'Black Forest Labs · T2I-Leitfaden', 'medium'),
            Snippet('A gouache illustration of', 'Mage · Chroma-Promptleitfaden', 'medium'),
            Snippet('A digital illustration of', 'Black Forest Labs · T2I-Leitfaden', 'medium'),
            Snippet('Concept art depicting', 'Mage · Chroma-Promptleitfaden', 'medium'),
            Snippet('A comic book illustration of', 'Fooocus · SAI-Stile', 'medium'),
            Snippet('An anime illustration of', 'Black Forest Labs · T2I-Leitfaden', 'medium'),
            Snippet('A 3D render of', 'Fooocus · SAI-Stile', 'medium'),
        ),
        'Positiv': (
            Snippet('sharp focus', 'Lykon · Modellkarte'),
            Snippet('highly detailed', 'Fooocus · SAI-Stile'),
            Snippet('shallow depth of field', 'Fooocus · SAI-Stile'),
            Snippet('film grain', 'Fooocus · SAI-Stile'),
            Snippet('soft lighting', 'Lykon · Modellkarte'),
            Snippet('at golden hour', 'Black Forest Labs · Promptbeispiel', 'phrase'),
            Snippet('captured with soft studio lighting', 'Black Forest Labs · Promptleitfaden', 'phrase'),
            Snippet('natural skin texture', 'Black Forest Labs · Promptleitfaden'),
            Snippet('rim light', 'Black Forest Labs · Promptleitfaden'),
            Snippet('Rembrandt lighting', 'Black Forest Labs · Promptleitfaden'),
            Snippet('volumetric light', 'Black Forest Labs · T2I-Leitfaden'),
            Snippet('high contrast', 'Dreamhild · Modellbeispiele'),
            Snippet('close-up', 'Dreamhild · Modellbeispiele'),
            Snippet('full body', 'Onoma AI · Modellkarte'),
        ),
        'Negativ': (
            WATERMARK,
            Snippet('bad anatomy, bad hands', 'Onoma AI · Modellkarte'),
            Snippet('lowres, blurry, jpeg artifacts', 'Cyberdelia · CyberRealistic Final'),
            # Combined from CyberRealistic Final / Onoma AI (finger-count errors)
            # and Realistic Vision v5 / the retained portrait fragment (fused fingers).
            Snippet('missing fingers, extra digits, fused fingers', 'SG161222 · Realistic Vision v5'),
            PORTRAIT,
        ),
    },
    'SD 1.5': {
        'Negativ': (
            Snippet('worst quality, low quality, normal quality', 'Photon · Modellbeschreibung'),
            Snippet('cartoon, painting, illustration', 'Photon · Modellbeschreibung'),
        ),
    },
    'SDXL': {
        'Positiv': (
            Snippet('RAW photography', 'Dreamhild · Modellbeispiele'),
        ),
        'Negativ': (
            Snippet('drawing, painting, crayon, sketch', 'Fooocus · SAI-Stile'),
            Snippet('face asymmetry, eyes asymmetry, deformed eyes, deformed mouth', 'SG161222 · RealVisXL v5'),
        ),
    },
    'Illustrious': {
        'Positiv': (
            Snippet('masterpiece, best quality', 'Onoma AI · Modellkarte'),
            Snippet('solo', 'Dreamhild · Modellbeispiele'),
            Snippet('looking at viewer', 'Onoma AI · Modellkarte'),
            Snippet('upper body', 'Onoma AI · Modellkarte'),
        ),
        'Negativ': (
            Snippet('bad quality, low quality, lowres', 'Onoma AI · Modellkarte'),
            Snippet('multiple views', 'Onoma AI · Modellkarte'),
        ),
    },
    'Pony': {
        'Positiv': (
            Snippet(PONY_SCORES, 'Cyberdelia · Pony v18', 'prefix'),
        ),
        'Negativ': (
            Snippet('score_4, score_5, score_6', 'Community · PonyXL-Leitfaden'),
        ),
    },
    'Anima': {
        'Positiv': (
            Snippet('anime coloring', 'CircleStone Labs · Anima Turbo 1.2'),
            Snippet('anime screenshot', 'CircleStone Labs · Anima'),
        ),
    },
}


def insertion(text, cursor, item):
    """Return one insertion (offset, text), preserving every existing character."""
    if item.kind == 'medium':
        # The selected medium belongs at the very beginning of the positive
        # prompt, not at the caret. Never rewrite the user's original text.
        tail = text[len(item.text):]
        if text.startswith(item.text) and (not tail or tail[0].isspace()):
            return len(item.text), ''
        return 0, item.text + (' ' if not text or not text[0].isspace() else '')
    if item.kind == 'prefix':
        start = len(text) - len(text.lstrip())
        # Reuse a matching leading chain, including hand-edited comma spacing.
        tags = item.text.split(', ')
        for i, tag in enumerate(tags):
            match = re.match(re.escape(tag) + r'(?=\s*(?:,|$|\n))', text[start:])
            if not match:
                return start, ', '.join(tags[i:]) + (', ' if text[start:] else '')
            end = start + match.end()
            if i == len(tags) - 1:
                return end, ''
            separator = re.match(r'[ \t]*,[ \t]*', text[end:])
            if not separator:
                return end, ', ' + ', '.join(tags[i + 1:])
            start = end + separator.end()
    # Keep words and existing spacing intact when the caret is inside a word
    # or immediately after the separator between two tags.
    if 0 < cursor < len(text) and text[cursor - 1].isalnum() and text[cursor].isalnum():
        while cursor < len(text) and text[cursor].isalnum():
            cursor += 1
    if item.kind == 'tags':
        cursor = len(text[:cursor].rstrip(' \t'))
    before, after = text[:cursor], text[cursor:]
    left = ''
    if before and not before[-1].isspace():
        left = ' ' if item.kind == 'phrase' or before[-1] in ',.;:!?' else ', '
    right = ''
    tail = after.lstrip(' \t')
    if tail and tail[0] not in ',.;:!?\n':
        if item.kind == 'tags':
            right = ','
        if not after[0].isspace():
            right += ' '
    return cursor, left + item.text + right


def insert_snippet(field, item):
    text = field.get('1.0', 'end-1c')
    offset, addition = insertion(text, len(field.get('1.0', 'insert')), item)
    if addition:
        # Count Tcl index units for supplementary Unicode characters on Windows.
        units = field.tk.call('string', 'length', text[:offset])
        field.edit_separator()
        field.insert(f'1.0 + {units} indices', addition)
        field.edit_separator()
        field.tag_remove('sel', '1.0', 'end')
        field.see('insert')
    field.focus_set()
