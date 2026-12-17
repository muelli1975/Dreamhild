"""Export a separate copy of a saved Dreamhild result."""
import io
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile

from PIL import Image, ImageCms

FORMATS = {
    'PNG': ('.png', {}),
    'JPEG 90 · 4:4:4': ('.jpg', dict(quality=90, subsampling=0)),
    'JPEG 95 · 4:4:4': ('.jpg', dict(quality=95, subsampling=0)),
    'TIFF': ('.tif', dict(compression='tiff_lzw')),
    'AVIF': ('.avif', dict(quality=60, subsampling='4:4:4', speed=6, codec='aom')),
    'WebP Standard': ('.webp', dict(quality=75, method=4, alpha_quality=100)),
    'WebP verlustfrei': ('.webp', dict(lossless=True, method=6, exact=True)),
}
ENCODINGS = {'.jpg':'JPEG', '.webp':'WEBP', '.tif':'TIFF', '.avif':'AVIF'}
SUFFIX_ALIASES = {'.jpeg':'.jpg', '.tiff':'.tif'}


def export_copy(source, destination, profile, cancelled):
    if source.resolve() == destination.resolve() or (destination.exists() and source.samefile(destination)):
        raise ValueError('source is destination')
    suffix, options = FORMATS[profile]
    with NamedTemporaryFile(dir=destination.parent, prefix='.dreamhild-export-', delete=False) as temp:
        stage = Path(temp.name)
    try:
        if profile == 'PNG':
            shutil.copyfile(source, stage)
        else:
            srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB'))
            with Image.open(source) as image:
                embedded = image.info.get('icc_profile')
                if embedded:
                    pixels = ImageCms.profileToProfile(image, io.BytesIO(embedded), srgb, outputMode='RGB')
                else:
                    pixels = image.convert('RGB')
                with pixels:
                    pixels.info.clear()
                    pixels.save(stage, ENCODINGS[suffix], icc_profile=srgb.tobytes(), **options)
        cancelled()
        os.replace(stage,destination)
    finally:
        stage.unlink(missing_ok=True)
