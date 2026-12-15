"""Editable model defaults and the selected, source-attributed prompt examples."""
import json
from pathlib import Path

EXAMPLES = json.loads((Path(__file__).parent / 'assets/examples.json').read_text(encoding='utf-8'))

START_PROMPT = (
    'A breathtakingly beautiful fairy, radiating an ethereal glow, stands amidst a dense, mystical nocturnal forest. '
    'She is encircled by clusters of luminous, bioluminescent mushrooms and a multitude of drifting fireflies. '
    'The scene is bathed in an enchanting and magical atmosphere, dramatic lighting, detailed environment, '
    'hyperdetailed, intricate details'
)

PONY_SCORES = 'score_9, score_8_up, score_7_up'
PONY_EXCLUSIONS = ('(worst quality:1.2), (low quality:1.2), (normal quality:1.2), lowres, bad anatomy, '
                   'bad hands, signature, watermarks, ugly, imperfect eyes, skewed eyes, unnatural face, '
                   'unnatural body, error, extra limb, missing limbs')

POSITIVE = {
    'perfect': '', 'cyberxl': '', 'ponysemi': PONY_SCORES,
    'ponyrealism': 'score_9, score_8_up, score_7_up\nBREAK\n',
    'ponyv6': PONY_SCORES + ', score_6_up, score_5_up, score_4_up',
    'pony': PONY_SCORES,
    'illsemi': 'masterpiece, best quality, high quality, ultra-detailed',
    'ill': '(masterpiece, best quality), ultra-detailed',
    'real': '', 'flux': '', 'jug': '', 'dream': '', 'photon': '', 'rev': '', 'rv': '', 'cyber': '', 'z': '',
}
NEGATIVE = {
    'ponyv6': '',
    'perfect': '',
    'cyberxl': 'cartoon, illustration, anime, painting, CGI, 3D render, low quality, watermark, logo, label',
    'ponysemi': 'score_6, score_5, score_4, lowres, worst quality, low quality, bad anatomy, bad hands, jpeg artifacts, extra digits, censored',
    'cyber': 'lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry',
    'real': 'bad hands, bad anatomy, ugly, deformed, (face asymmetry, eyes asymmetry, deformed eyes, deformed mouth, open mouth)',
    'rev': '(worst quality, low quality:1.4)',
    'rv': '(deformed iris, deformed pupils, semi-realistic, cgi, 3d, render, sketch, cartoon, drawing, anime, mutated hands and fingers:1.4), (deformed, distorted, disfigured:1.3), poorly drawn, bad anatomy, wrong anatomy, extra limb, missing limb, floating limbs, disconnected limbs, mutation, mutated, ugly, disgusting, amputation',
    'flux': '', 'jug': '', 'z': '',
    'ill': 'worst quality, bad quality, 3 fingers, bad hands, missing fingers',
    'dream': 'embedding:BadDream',
    'photon': 'cartoon, painting, illustration, (worst quality, low quality, normal quality:2)',
    'ponyrealism': 'score_4, score_5, score_6',
    'pony': 'score_6, score_5, score_4, ' + PONY_EXCLUSIONS,
    'illsemi': '(worst quality:1.2), (low quality:1.2), lowres, bad anatomy, bad hands',
}

for key in ('alb','art','night','par','zanime','dreamxl','zavy'):
    POSITIVE[key] = ''
    NEGATIVE[key] = ''
