"""Shared output choices for Hires and standalone upscaling. Preserve the requested edge exactly."""
from language import tr

DOUBLE, QUADRUPLE = '2×', '4×'
FULL_HD, QHD, UHD, UHD_8K = '1080 px Höhe', '1440 px Höhe', '2160 px Höhe', '4320 px Höhe'
FIXED_HEIGHTS = {FULL_HD: 1080, QHD: 1440, UHD: 2160, UHD_8K: 4320}
LONG, SHORT = 'Lange Seite', 'Kurze Seite'
CUSTOM = (LONG, SHORT)
CHOICES = (DOUBLE, QUADRUPLE, *FIXED_HEIGHTS, LONG, SHORT)
MAX_SIDE, MAX_PIXELS = 16384, 60_000_000


def upscale_size(source, choice, pixels='2160', *, allow_reduction=False, allow_equal=False):
    width, height = source
    if choice in (DOUBLE, QUADRUPLE):
        factor = 2 if choice == DOUBLE else 4
        target = width * factor, height * factor
    else:
        if choice in CUSTOM:
            value = str(pixels).strip()
            if not (value.isascii() and value.isdecimal() and len(value) <= 5 and 1 <= int(value) <= MAX_SIDE):
                raise ValueError(tr('Seitenlänge von 1 bis 16384 px eingeben.'))
            edge = int(value)
            horizontal = (width >= height) == (choice == LONG)
        elif choice in FIXED_HEIGHTS:
            edge, horizontal = FIXED_HEIGHTS[choice], False
        else:
            raise ValueError(tr('Bitte eine Zielgröße wählen.'))
        target = (edge, round(height * edge / width)) if horizontal else (round(width * edge / height), edge)
    if allow_reduction and target[0] <= width and target[1] <= height:
        if min(target) < 1 or (target == (width, height) and not allow_equal):
            raise ValueError(tr('Bitte eine andere Zielgröße wählen.'))
    elif target[0] <= width or target[1] <= height:
        raise ValueError(tr('Ziel muss größer als {} × {} px sein.', width, height))
    if max(target) > MAX_SIDE or target[0] * target[1] > MAX_PIXELS:
        raise ValueError(tr('Maximal 16384 px je Seite und 60 Megapixel.'))
    return target


def available(source, choice, *, allow_reduction=False, allow_equal=False):
    # Custom choices remain editable even while the field is empty or invalid.
    if choice in CUSTOM:
        return True
    try:
        upscale_size(source, choice, allow_reduction=allow_reduction, allow_equal=allow_equal)
    except ValueError:
        return False
    return True
