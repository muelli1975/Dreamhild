"""Model-specific prompt defaults and offline examples from Cyberdelia's release galleries."""
import re

POSITIVE = {
    'pony': 'score_9, score_8_up, score_7_up',
    'semi11': 'masterpiece, best quality, high quality, ultra-detailed',
    'ill': '(masterpiece, best quality), ultra-detailed',
    'real': '', 'flux': '', 'jug': '', 'dream': '', 'photon': '', 'z': '',
}
NEGATIVE = {
    'real': 'bad hands, bad anatomy, ugly, deformed',
    'flux': '', 'jug': '', 'ill': '', 'z': '', 'dream': '', 'photon': 'cartoon, painting, illustration, (worst quality, low quality, normal quality:2)',
    'pony': 'lowres, worst quality, low quality, bad anatomy, bad hands, jpeg artifacts, extra digits, watermark',
    'semi11': '(worst quality:1.2), (low quality:1.2), lowres, bad anatomy, bad hands',
}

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


EXAMPLES.update({'dream': [('Vampirkönigin',
            'Vampire Queen, backlit, intricate details, highly detailed, slate atmosphere, cinematic, dimmed '
            'colors, dark shot, muted colors, film grain, lut, spooky, depth blur, blurry background dof, '
            'bokeh, realistic, realistic skin',
            'BadDream, (UnrealisticDream:1.2)',
            None,
            False)],
 'photon': [('Porträt im Neonlicht',
             'A photo of a woman in a public bathroom captures the allure of a tall, skinny figure with '
             'short hair, wearing a sexy black dress with an open back, standing in front of '
             'graffiti-covered walls; the dimly lit space accentuates the wet hair glistening under a neon '
             'sign, while her red lips add a touch of intrigue',
             'cartoon, painting, illustration, (worst quality, low quality, normal quality:2)',
             None,
             False)],
 'real': [('Unterirdische Stadt',
           'underground ancient city, glowing mushrooms, breathtaking, vibrant, magic, fantasy',
           'lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, '
           'cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, '
           'username, blurry',
           None,
           False)],
 'z': [('Gläsernes Gewächshaus',
        'A miniature glass conservatory floating inside a hollowed-out giant mushroom in a misty twilight '
        'forest, warm golden lantern light glowing through curved glass panes, delicate bioluminescent ferns '
        'and tiny crystal wind chimes hanging from mossy branches, rich tactile textures, soft volumetric '
        'fog, cinematic depth of field, magical realism, detailed fantasy illustration',
        '',
        None,
        False)],
 'jug': [('Römischer Senator',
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
    'z':'Aus deinem Z-Image-Workflow', 'dream':'Aus deinem DreamShaper-Workflow',
    'real':'Aus deinem RealVisXL-Workflow', 'photon':'Aus deinem Photon-Workflow',
}


# Distilled text-to-image template from Comfy-Org/workflow_templates.
EXAMPLE_SOURCES['flux'] = 'ComfyUI · FLUX.2 [klein] Text to Image'
EXAMPLES['flux'] = [('Igel mit Partyhut',
    'A hedgehog wearing a tiny party hat surrounded by confetti, early digital camera style, slight noise',
    '', None, True)]


def expose_saved_tags(state, model):
    """Expand a previously saved automatic prefix once, into the editable field."""
    automatic=state.pop('auto_tags',False)
    if not automatic or model not in ('pony','semi11'):
        return
    subject=state.get('prompt','')
    existing={re.sub(r'^\(([^():]+):[+\-\d.]+\)$',r'\1',tag.strip().lower()) for tag in subject.split(',')}
    tags=[tag for tag in POSITIVE[model].split(', ') if tag not in existing]
    state['prompt']=', '.join([*tags,*([subject] if subject else [])])
