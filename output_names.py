"""Readable PNG names shared by generation and later processing."""
from datetime import date
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from threading import Lock

from language import lut_label
from dreamhild_workflows import BASE_METHODS, SIGNATURE, ULTIMATE, LATENT, LATENT_TWO_PASS, PROCEDURES, SD15_LATENT, SD15_PIXEL, TURBO, LCM_LATENT, LCM_PIXEL

MODEL_NAMES = {
    'realanima':'RealDream-Anima-V5', 'beyond':'BeyondReality-3.0-FP8',
    'flux3':'FLUX3-Klein', 'qwen2512':'Qwen-Image-2512', 'anima':'Anima-Turbo',
    'dreamxl': 'DreamShaperXL', 
    'perfect': 'PerfectDeliberate', 'cyberxl': 'CyberRealisticXL', 'ponysemi': 'CyberRealistic-Pony-Semi',
    'ponyultra': 'PonyRealism-V23ULTRA',
    'dream': 'DreamShaper8', 'photon': 'Photon', 'rev': 'ReVAnimated',
    'cyber': 'CyberRealistic', 'real': 'RealVisXL',
    'jug': 'JuggernautXL', 'art': 'ArtUniverse',
    'night': 'NightVisionXL', 'illsemi': 'CyberIllustrious-Semi',
    'ill': 'CyberIllustrious', 'pony': 'CyberRealistic-Pony', 
    'z': 'Z-Image-Turbo', 'zanime': 'Z-Anime', 'flux': 'FLUX.2-Klein-4B', 'schnell': 'FLUX.1-Schnell',
}
UPSCALER_NAMES = {
    'clear': 'ClearRealityV1-SPAN-4x', 'pure': 'PurePhoto-SPAN-4x',
    'multi': 'NomosUni-SPAN-MultiJPG-4x', 'nomos8': 'Nomos8kDAT-4x',
    'lite': 'UltraSharp-V2-Lite', 'animeplus': 'RealESRGAN-Anime-4x',
    'anime': 'AnimeSharp-4x', 'remacri': 'Remacri', 'webphoto': 'RealWebPhoto-v4',
    'siax': 'Siax', 'nomos2': 'Nomos2-HQ-MoSR', 'face': 'FaceUpDAT',
    'swin': 'SwinIR-S-4x', 'sharpv2': 'UltraSharp-V2', 'esrplus': 'RealESRGAN',
    'seedvr7': 'SeedVR2-7B-INT8', 'kandinsky': 'Kandinsky-ImageSR-2.0-Q8',
    'vosr': 'VOSR-2.0', 'seedvr': 'SeedVR2-3B-INT8', 'ultra': 'UltraSharp-4x',
    'esr4': 'RealESRGAN-4x',
    'lanczos': 'Lanczos', 'nickel': 'NickelbackFS-4x', 'supersp': 'NMKD-Superscale-4x',
    'nmkd8': 'NMKD-8x',
}
# Keep underscores as field separators. Localized LUT names can contain accents and &.
LABEL = r'(?:[^\W_]|[.&-])+'
BASE_STEM = re.compile(rf'([0-9]{{8}}_[0-9]{{3,}}_{LABEL})_00_Base(?:-DMD2|-LCM)?_[0-9]+x[0-9]+', re.I)


def result_group(base):
    stem = Path(base).stem
    match = BASE_STEM.fullmatch(stem)
    # Imported images keep their literal stem, leaving room for the suffix.
    return match[1] if match else stem.encode('utf-8')[:180].decode('utf-8', 'ignore')


def variant_pattern(group):
    return re.compile(rf'{re.escape(group)}_([0-9]{{2,}})_({LABEL})_([0-9]+)x([0-9]+)\.png', re.I)


def variant_label(recipe):
    method = recipe['method']
    if method == 'lut':
        from looks import catalog
        name = lut_label(catalog()[recipe['lut']['id']])
        return f"LUT-{'-'.join(name.split())}-{recipe['lut']['strength']}"
    if recipe.get('detail') or recipe.get('feet'):
        name = {BASE_METHODS[0]: 'Base', BASE_METHODS[1]: 'Base-LCM', BASE_METHODS[2]: 'Base-DMD2'}.get(method)
        prefix = ('Detail-' if recipe.get('detail') else '') + ('Feet-' if recipe.get('feet') else '')
        return prefix + (name or variant_label(dict(recipe, detail=False, feet=False)))
    final = recipe.get('final_upscaler')
    suffix = '-' + UPSCALER_NAMES[final] if final else ''
    if method == ULTIMATE:
        primary = recipe['upscaler']
        hires = '' if primary == 'ultra' else '-Hires-' + UPSCALER_NAMES[primary]
        return 'UltimateSDUpscale' + hires + suffix
    if method == SIGNATURE:
        return 'Signature' + suffix
    up = UPSCALER_NAMES[recipe.get('upscaler') or 'lanczos']
    if method == PROCEDURES[1]:
        return 'Direct' if recipe.get('direct') else up
    if method == PROCEDURES[2]:
        return 'Refine-' + up + suffix
    if method == LCM_PIXEL:
        return 'LCM-Hires-Upscaler-' + up + suffix
    if method == LCM_LATENT:
        return 'LCM-Hires-Latent' + suffix
    if method == SD15_PIXEL:
        return 'Hires-' + up + suffix
    prefix = {LATENT: 'Hires', LATENT_TWO_PASS: 'Hires-2-Pass', SD15_LATENT: 'Hires', TURBO: 'DMD2'}[method]
    return prefix + suffix


# Serialize only the short reservation/rename phase within this process.
# Lock directories still protect against other running instances.
_publish_lock = Lock()


def save_png(source, folder, recipe, size):
    """Publish a PNG under the next free number in this folder."""
    width, height = size
    base = recipe.get('original_base') or recipe.get('source')
    if base:
        group = result_group(base)
        pattern = variant_pattern(group)
        label = variant_label(recipe)
    else:
        group = date.today().strftime('%Y%m%d')
        pattern = re.compile(rf'{group}_([0-9]{{3,}})_{LABEL}_[0-9]{{2,}}_{LABEL}_[0-9]+x[0-9]+\.png', re.I)
        label = {'dmd':'Base-DMD2','lcm':'Base-LCM'}.get(recipe.get('base_pass'),'Base')

    def next_number():
        with os.scandir(folder) as entries:
            return 1 + max((int(m[1]) for item in entries
                            if (m := pattern.fullmatch(item.name)) and item.is_file()), default=0)

    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder, prefix='.dreamhild-') as scratch:
        staged = Path(scratch) / 'image.png'
        shutil.copyfile(source, staged)
        with _publish_lock:
            number = next_number()
            while True:
                # Reserve the number across different models, methods and resolutions.
                reservation = folder / f'.dreamhild-{group}-{number}.lock'
                try:
                    reservation.mkdir()
                except FileExistsError:
                    number += 1
                    continue
                except PermissionError as exc:
                    # Windows returns ACCESS_DENIED while another instance's
                    # reservation is pending deletion. Only skip a published number.
                    if getattr(exc, 'winerror', None) != 5:
                        raise
                    available = next_number()
                    if available <= number:
                        raise
                    number = available
                    continue
                try:
                    # A concurrent export may have finished just before the reservation.
                    available = next_number()
                    if available > number:
                        number = available
                        continue
                    prefix = (f'{group}_{number:02d}' if base else
                              f"{group}_{number:03d}_{MODEL_NAMES[recipe['model']]}_00")
                    output = folder / f'{prefix}_{label}_{width}x{height}.png'
                    if os.name == 'nt':
                        staged.rename(output)  # Windows refuses to replace an existing file.
                    else:
                        os.link(staged, output)
                    return output
                except FileExistsError:
                    number += 1
                finally:
                    reservation.rmdir()
