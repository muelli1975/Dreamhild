"""Prompt fragments and their reference sources. Families group the menu entries."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Snippet:
    text: str
    source: str
    kind: str = 'tags'
    label: str = ''


SOURCES = {
    'Lykon · Modellkarte': 'https://huggingface.co/Lykon/dreamshaper-8',
    'SG161222 · Modellkarte': 'https://huggingface.co/SG161222/Realistic_Vision_V5.1_noVAE',
    'Fooocus · SAI-Stile': 'https://github.com/lllyasviel/Fooocus/blob/main/sdxl_styles/sdxl_styles_sai.json',
    'Community · Promptgalerie': 'https://stablediffusion.fr/prompts',
    'Onoma AI · Modellkarte': 'https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0',
    'Pony V6 XL · Modellkarte': 'https://huggingface.co/relimount/Pony_Diffusion_V6_XL/blob/main/README.md',
    'Community · Pony-Workflow': 'https://github.com/zombiehausAI/ComfyUI-Zombiehaus/blob/main/docs/guides/pony-v6-faces-and-quality.md',
    'Community · PonyXL-Leitfaden': 'https://docs.moescape.ai/image-and-video-generation-guide/ponyxl-model-guide',
    'Black Forest Labs · Promptbeispiel': 'https://help.bfl.ai/articles/7592221790-how-do-i-generate-quickly-with-flux-2-klein',
    'Black Forest Labs · Promptleitfaden': 'https://github.com/black-forest-labs/skills/blob/master/skills/flux-image-best-practices/AGENTS.md',
    'Community · Z-Image-Galerie': 'https://telegram.piratediffusion.com/en/examples/?page=8&s=rnu9tusdt7',
}

SHORT = 'score_9, score_8_up, score_7_up'
PORTRAIT = Snippet(
    'weird eyes, mutated hands, ugly, drawing, illustration, low quality, watermark, tiling, mutation, '
    'poorly drawn hands, poorly drawn face, bad anatomy, missing fingers, crooked teeth, extra fingers, '
    'disfigured, error, abstract, 3d render, cgi, fused fingers',
    'Dreamhild · Projektbeispiel', label='Fotoporträt · ausführlich')
CATALOG = {
    'SD 1.5': {
        'Positiv': (
            Snippet('sharp focus', 'Lykon · Modellkarte'),
            Snippet('soft lighting', 'Lykon · Modellkarte'),
        ),
        'Negativ': (
            Snippet('worst quality, low quality', 'SG161222 · Modellkarte'),
            Snippet('extra fingers, mutated hands, poorly drawn hands', 'SG161222 · Modellkarte'),
            PORTRAIT,
        ),
    },
    'SDXL': {
        'Positiv': (
            Snippet('highly detailed', 'Fooocus · SAI-Stile'),
            Snippet('shallow depth of field', 'Fooocus · SAI-Stile'),
            Snippet('film grain', 'Fooocus · SAI-Stile'),
        ),
        'Negativ': (
            Snippet('drawing, painting, crayon, sketch', 'Fooocus · SAI-Stile'),
            Snippet('watermark, text, signature, logo', 'Community · Promptgalerie'),
            PORTRAIT,
        ),
    },
    'Illustrious': {
        'Positiv': (
            Snippet('masterpiece, best quality', 'Onoma AI · Modellkarte'),
        ),
        'Negativ': (
            Snippet('bad quality, low quality, lowres', 'Onoma AI · Modellkarte'),
            Snippet('bad anatomy, bad hands', 'Onoma AI · Modellkarte'),
        ),
    },
    'Pony': {
        'Positiv': (
            Snippet(SHORT + ', score_6_up, score_5_up, score_4_up', 'Pony V6 XL · Modellkarte', 'prefix'),
            Snippet(SHORT, 'Community · Pony-Workflow', 'prefix'),
            Snippet('source_anime', 'Pony V6 XL · Modellkarte'),
            Snippet('source_cartoon', 'Pony V6 XL · Modellkarte'),
            Snippet('source_furry', 'Pony V6 XL · Modellkarte'),
            Snippet('source_pony', 'Pony V6 XL · Modellkarte'),
            Snippet('rating_safe', 'Pony V6 XL · Modellkarte'),
            Snippet('rating_questionable', 'Pony V6 XL · Modellkarte'),
            Snippet('rating_explicit', 'Pony V6 XL · Modellkarte'),
        ),
        'Negativ': (
            Snippet('score_4, score_5, score_6', 'Community · PonyXL-Leitfaden'),
        ),
    },
    'FLUX': {
        'Positiv': (
            Snippet('at golden hour', 'Black Forest Labs · Promptbeispiel', 'phrase'),
            Snippet('captured with soft studio lighting', 'Black Forest Labs · Promptleitfaden', 'phrase'),
        ),
    },
    'Z-Image': {
        'Positiv': (
            Snippet('during golden hour', 'Community · Z-Image-Galerie', 'phrase'),
            Snippet('shallow depth of field', 'Community · Z-Image-Galerie'),
        ),
    },
}


def insertion(text, cursor, item):
    """Return one insertion (offset, text), preserving every existing character."""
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
