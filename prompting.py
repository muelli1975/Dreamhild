"""Model-specific prompt defaults and offline examples from Cyberdelia's release galleries."""
import re

GALLERY_IDS = {
    'dream': (1777043, 1778547, 1778544),
    'pony': (128392606, 128394093, 128394251),
    'alb': (39093382, 39692269, 39700991),
    'photon': (1044332, 1044353, 1044402),
    'rev': (506097, 506107, 506111),
    'rv': (2375288, 1804580, 1804583),
    'real': (27027056, 27027055, 27027095),
    'jug': (74821807, 74851030, 74821598),
    'ponyrealism': (75043946, 75043952, 75043948),
    'semi11': (109941975, 109942000, 113386687),
    'ill': (125881106, 128529875, 128394483),
    'z': (111679194, 111679198, 111679196),
    'zanime': (1, 3, 7),
    'flux': (119138982, 129694053, 128248032),
    'art': (119700945, 119700935, 129876223),
    'par': (10974524, 10974531, 10976111),
    'night': (16068098, 16068101, 16068104),
}


def gallery_links(model):
    ids = GALLERY_IDS[model]
    if model == 'zanime':
        base = 'https://huggingface.co/SeeSee21/Z-Anime/resolve/main/images'
        return 'Hugging Face', tuple(f'{base}/{n}.png' for n in ids)
    return 'CivitAI', tuple(f'https://civitai.com/images/{n}' for n in ids)


POSITIVE = {
    'ponyrealism': 'score_9, score_8_up, score_7_up\nBREAK\n',
    'pony': 'score_9, score_8_up, score_7_up',
    'semi11': 'masterpiece, best quality, high quality, ultra-detailed',
    'ill': '(masterpiece, best quality), ultra-detailed',
    'real': '', 'flux': '', 'jug': '', 'dream': '', 'photon': '', 'rev': '', 'rv': '', 'z': '',
}
NEGATIVE = {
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

# These two general negative prompts recur in the version-specific gallery.
PONY_EXAMPLE_NEG = 'lowres, worst quality, low quality, bad anatomy, bad hands, jpeg artifacts, extra digits, censored'
SEMI_EXAMPLE_NEG = 'bad quality, worst quality, lowres, deformed, bad hands, simple background, watermark'

# The original crystal-ball pair is short. Other motifs are identified as
# excerpts in the interface. Applying one changes only the two prompt fields.
EXAMPLES = {
    'pony': [
        ('Kristallkugel', 'crystal ball, cracked, broken glass, in hand, holding, close up, reflective surface, transparent',
         PONY_EXAMPLE_NEG, 128392619, False),
        ('Verlassene Raumkolonie', 'photorealistic, masterpiece, best quality, absurdres, ultra detailed, abandoned space colony, distant planet, science fiction, ruined colony, damaged dome',
         PONY_EXAMPLE_NEG, 128392620, True),
    ],
    'semi11': [
        ('Porträt im Kimono', 'masterpiece, best quality, high quality, ultra-detailed, realistic, japanese woman, full body, long black hair, messy bun, porcelain skin, looking back, red black kimono',
         SEMI_EXAMPLE_NEG, 109214273, True),
        ('Porträt mit Fliegerbrille', 'masterpiece, best quality, high quality, ultra-detailed, realistic, 1girl, blue hair, serious, sitting, denim overalls, tank top, goggles on head',
         SEMI_EXAMPLE_NEG, 109214267, True),
    ],
}


EXAMPLES.update({'jug': [('Römischer Senator',
          'A classical oil painting recreation of a Roman senator, laurel crown, toga, candlelight lighting, '
          'chiaroscuro realism.',
          '',
          None,
          False)],
 'ill': [('Modefotografie',
          '(masterpiece, photorealistic), editorial fashion photo, close-up, dramatic side lighting, '
          'textured skin, shallow depth of field, soft shadows',
          '',
          None,
          False)]})
EXAMPLE_SOURCES = {
    'pony':'Promptpaare von Cyberdelia', 'semi11':'Promptpaare von Cyberdelia',
    'jug':'Aus Kandoos Modellgalerie', 'ill':'Aus Cyberdelias Modellbeschreibung',

    'real':'Aus deinem RealVisXL-Workflow', 'photon':'Aus deinem Photon-Workflow',
}


# Distilled text-to-image template from Comfy-Org/workflow_templates.
EXAMPLE_SOURCES['flux'] = 'ComfyUI · FLUX.2 [klein] Text to Image'
EXAMPLES['flux'] = [('Igel mit Partyhut',
    'A hedgehog wearing a tiny party hat surrounded by confetti, early digital camera style, slight noise',
    '', None, True)]


# Original Dreamhild motifs. Named gallery examples retain their own attribution.
MOTIFS = {
    'alb': [
        ('Raumstation', 'An astronaut looks through a circular station window at the blue curve of Earth, light reflected in the glass.'),
        ('Baumbibliothek', 'A reading room carved inside a colossal tree, spiralling wooden galleries, warm lamplight, detailed fantasy illustration.')],
    'art': [
        ('Fahrt durchs All', 'An old motorcycle races across a bridge of stardust between two moons, retro screen print, indigo and coral.'),
        ('Roboter im Frühling', 'A small brass robot collecting fallen petals under a flowering cherry tree, soft gouache washes.')],
    'par': [
        ('Wäscheberg', 'A sleeping tabby cat nestled between folded towels, one ear poking out, soft morning light.'),
        ('Versunkenes Raumschiff', 'A diver shines a narrow beam into the submerged wreck of a spaceship covered in coral.')],
    'night': [
        ('Neonplakat', 'Rainy midnight street, reflected neon advertisement of a robot in a puddle, low-angle urban photograph.'),
        ('Im Türrahmen', 'A figure silhouetted against the open door of a dimly lit train carriage, candid night photography.')],
    'zanime': [
        ('Nachtflug', 'Anime illustration of a young witch flying across a full moon on her broom. Her cloak billows behind her in bold indigo shapes.'),
        ('Die Wolkenstadt', 'A hand-painted anime panorama shows a floating city at dawn. A tiny green airship slips between its towers.')],
    'ponyrealism': [
        ('Die letzte Fähre', 'adult female ferry pilot, raincoat, profile, wheelhouse, wet glass, harbor lights, blue hour, candid photograph'),
        ('Werkstatt im Morgengrauen', 'elderly male violin maker, apron, wood shavings, workbench, tall window, rim lighting, documentary photography'),
        ('Riesenrad im Nebel', 'empty ferris wheel, waterfront, morning fog, red gondola, muted colors, medium format photograph'),
    ],
    'dream': [
        ('Mechanischer Kranich', 'A brass clockwork crane unfolds its wings on a mapmaker’s desk, amber lamplight, detailed oil painting.'),
        ('Das wandernde Haus', 'A crooked house on long wooden legs crosses a field of pale reeds, storm clouds, storybook gouache.'),
    ],
    'rev': [
        ('Die Mondfähre', 'A ferryman poles a slender boat through a sea of clouds, passengers holding paper moons, wide fantasy illustration, indigo shadows and amber lanterns.'),
        ('Die letzte Seite', 'A paper dragon climbs out of an open book on a library table, its folded wings casting a huge shadow across the shelves, low angle, hand-painted animation still.'),
    ],
    'rv': [
        ('Vor dem ersten Zug', 'Documentary photo of a railway worker adjusting the hands of a station clock from a ladder, empty platform, cold dawn light, eye-level view.'),
        ('Im Spiegel der Scheibe', 'Close portrait of an elderly woman looking through a rain-streaked café window, reflected streetlights on the glass, warm side light, shallow depth of field.'),
    ],
    'photon': [
        ('Porzellanwerkstatt', 'Documentary photograph of a potter trimming the foot of a porcelain bowl, soft window light, clay dust on worn sleeves.'),
        ('Kiosk am Morgen', 'Street photograph of a small newspaper kiosk at dawn, a single yellow lamp, stacked papers and damp cobblestones.'),
    ],
    'real': [
        ('Nach der Vorstellung', 'Photograph from the back row of an empty theatre, a stagehand rolling up a red cable, a single work light on the bare stage.'),
        ('Salzwiese', 'Low-angle landscape photograph of a tidal creek winding across a salt marsh, a line of distant sheep, pale October sunlight.'),
    ],
    'z': [
        ('Regen im Zugfenster', 'Inside an almost empty evening train, a red knitted scarf rests on the blue seat. Raindrops on the window catch the lights of a passing station.'),
        ('Papierplanetarium', 'A small planetarium made from folded paper sits on a walnut table. Pinholes cast constellations onto the ceiling as a hand turns the brass crank.'),
    ],
    'jug': [('Badehaus im Winter', 'Wide architectural photograph of a deserted art deco swimming hall, pale winter sun reflected on turquoise tiles, a red cap on a diving board.')],
    'ill': [('Schwalben am Dachfirst', 'ink illustration, rooftops, three swallows in flight, narrow alley, indigo shadows, coral sky, fine crosshatching')],
    'flux': [('Das rote Fahrrad', 'A red bicycle leans against a green tiled wall outside a bakery. Early sunlight casts the shadow of its front wheel across the open door.')],
}
def example_groups(model):
    if model in EXAMPLES:
        yield EXAMPLE_SOURCES[model], EXAMPLES[model]
    if model in MOTIFS:
        prefix = POSITIVE[model]
        if prefix and not prefix.endswith('\n'):
            prefix += ', '
        yield 'Dreamhild · eigene Beispielprompts', [
            (name, prefix + text, NEGATIVE[model], None, False) for name, text in MOTIFS[model]
        ]


def expose_saved_tags(state, model):
    """Expand a previously saved automatic prefix once, into the editable field."""
    automatic=state.pop('auto_tags',False)
    if not automatic or model not in ('pony','semi11'):
        return
    subject=state.get('prompt','')
    existing={re.sub(r'^\(([^():]+):[+\-\d.]+\)$',r'\1',tag.strip().lower()) for tag in subject.split(',')}
    tags=[tag for tag in POSITIVE[model].split(', ') if tag not in existing]
    state['prompt']=', '.join([*tags,*([subject] if subject else [])])
