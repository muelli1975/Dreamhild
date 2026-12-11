"""Model-specific prompt defaults and offline examples from Cyberdelia's release galleries."""
import re

PREFIX = {
    'pony': ('score_9', 'score_8_up', 'score_7_up'),
    'semi11': ('masterpiece', 'best quality', 'high quality', 'ultra-detailed'),
}
NEGATIVE = {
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


def positive(model, subject, automatic=True):
    subject = subject.strip()
    if not subject or not automatic:
        return subject
    # Match complete tags, including a user's manually weighted form.
    existing = {re.sub(r'^\(([^():]+):[+\-\d.]+\)$', r'\1', tag.strip().lower())
                for tag in subject.split(',')}
    return ', '.join([*(tag for tag in PREFIX[model] if tag not in existing), subject])
