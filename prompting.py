"""Model-specific prompt defaults and three offline examples per checkpoint."""
import json
from pathlib import Path

EXAMPLES = json.loads((Path(__file__).parent / 'assets' / 'examples.json').read_text(encoding='utf-8'))

POSITIVE = {
    'ponyrealism': 'score_9, score_8_up, score_7_up\nBREAK\n',
    'pony': 'score_9, score_8_up, score_7_up',
    'semi11': 'masterpiece, best quality, high quality, ultra-detailed',
    'ill': '(masterpiece, best quality), ultra-detailed',
    'real': '', 'flux': '', 'jug': '', 'dream': '', 'photon': '', 'rev': '', 'rv': '', 'cyber': '', 'z': '',
}
NEGATIVE = {
    'cyber': 'lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry',
    'real': 'bad hands, bad anatomy, ugly, deformed',
    'rev': 'low quality, bad anatomy, extra limbs, watermark',
    'rv': 'cartoon, illustration, 3d render, distorted anatomy, blurry, watermark',
    'flux': '', 'jug': '', 'ill': '', 'z': '', 'dream': '', 'photon': 'cartoon, painting, illustration, (worst quality, low quality, normal quality:2)',
    'ponyrealism': 'score_4, score_5, score_6',
    'pony': 'lowres, worst quality, low quality, bad anatomy, bad hands, jpeg artifacts, extra digits, watermark',
    'semi11': '(worst quality:1.2), (low quality:1.2), lowres, bad anatomy, bad hands',
}

for key in ('alb','art','night','par','zanime'):
    POSITIVE[key] = ''
    NEGATIVE[key] = ''
