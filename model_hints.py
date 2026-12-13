"""Bilingual descriptions for the upscaler menu."""
import tkinter as tk
from dreamhild_workflows import MODELS

# Match Scalerina’s wording for models available in both applications.
DESCRIPTIONS = {
    MODELS['perfect']: (
        'Anime, halbrealistische Motive und 3D-Illustrationen. Stil, Motiv und Bildaufbau als Tags angeben.',
        'Anime, semi-realism and 3D illustration. Use tags for style, subject and composition.'),
    MODELS['cyberxl']: (
        'Fotorealistische Porträts und Szenen. Bildausschnitt, Licht und Oberflächen beschreiben.',
        'Photorealistic portraits and scenes. Describe framing, light and textures.'),
    MODELS['ponysemi']: (
        'Stilisierte Porträts und halbrealistische Szenen. Nach den Score-Tags Motiv, Ausdruck und Licht angeben.',
        'Stylized portraits and semi-realistic scenes. Follow the score tags with subject, expression and lighting.'),
    MODELS['pony']: (
        'Fotorealistische Motive. Kurze englische Tags zu Motiv, Pose und Licht.',
        'Photorealism. Use short tags for subject, pose and lighting.'),
    MODELS['ponyrealism']: (
        'Fotografie. Score-Tags und Motiv mit BREAK trennen.',
        'Photography. Separate score tags and subject with BREAK.'),
    MODELS['semi11']: (
        'Halbrealistische Illustrationen. Pose, Kleidung und Licht als Tags angeben.',
        'Semi-realistic illustration. Use tags for pose, clothing and light.'),
    MODELS['ill']: (
        'Anime und Illustration. Kurze Tags für Motiv, Stil und Komposition.',
        'Anime and illustration. Use concise subject, style and composition tags.'),
    MODELS['real']: (
        'Realistische Fotografie. Perspektive, Licht und Bildausschnitt beschreiben.',
        'Realistic photography. Describe viewpoint, lighting and framing.'),
    MODELS['jug']: (
        'Fotografie und filmische Szenen. Medium und Lichtstimmung angeben.',
        'Photography and cinematic scenes. Specify medium and lighting.'),
    MODELS['alb']: (
        'SDXL für Fotos und Illustration. Material, Licht und Perspektive beschreiben.',
        'SDXL for photos and illustrations. Describe materials, lighting and perspective.'),
    MODELS['par']: (
        'Fantasie und surreale Szenen. Motiv und Umgebung präzise beschreiben.',
        'Fantasy and surreal scenes. Specify the subject and setting.'),
    MODELS['art']: (
        'Künstlerische SDXL-Motive. Technik und Farbpalette angeben.',
        'Artistic SDXL images. Name the technique and palette.'),
    MODELS['night']: (
        'Fotografie und Porträts. Lichtquelle und Kameraposition angeben.',
        'Photography and portraits. Specify light source and camera position.'),
    MODELS['dream']: (
        'SD 1.5 für Illustrationen und Fantasie. Mit dem Hauptmotiv beginnen.',
        'SD 1.5 illustration and fantasy. Start with the main subject.'),
    MODELS['photon']: (
        'SD 1.5 für Fotografie. Bildausschnitt und Licht kurz beschreiben.',
        'SD 1.5 photography. Briefly describe framing and light.'),
    MODELS['rev']: (
        'SD 1.5 für Fantasy und stilisierte Illustrationen. Motiv und Handlung zuerst, danach Stil und Bildaufbau.',
        'SD 1.5 for fantasy and stylized illustration. Start with the subject and action, then describe style and composition.'),
    MODELS['rv']: (
        'SD 1.5 für realistische Fotos. Perspektive, Licht und Material kurz beschreiben. Der VAE ist enthalten.',
        'SD 1.5 for realistic photographs. Briefly describe perspective, light and materials. Includes the VAE.'),
    MODELS['cyber']: (
        'SD 1.5 für fotorealistische Porträts und Szenen. Motiv, Umgebung und Licht zuerst beschreiben. Der VAE ist enthalten.',
        'SD 1.5 for photorealistic portraits and scenes. Describe the subject, setting and light first. Includes the VAE.'),
    MODELS['z']: (
        'Schnelle Generierung in 9 Schritten. Die Szene in ganzen Sätzen beschreiben.',
        'Fast generation in 9 steps. Describe the scene in full sentences.'),
    MODELS['zanime']: (
        'Anime in 8 Schritten. Pose, Gesichtsausdruck und Farben beschreiben.',
        'Anime in 8 steps. Describe pose, expression and colors.'),
    MODELS['flux']: (
        'Generierung in 4 Schritten. Räumliche Zusammenhänge in ganzen Sätzen beschreiben.',
        'Generation in 4 steps. Describe spatial relationships in full sentences.'),

    # https://openmodeldb.info/models/4x-ClearRealityV1
    '4× ClearRealityV1': (
        "Für relativ klare Aufnahmen mit wenig Korn, besonders Gesichter, Haare und Naturmotive. Ziel ist ein weiches, natürliches Ergebnis. Bei geringer Schärfentiefe oder Bokeh können Artefakte entstehen.",
        "For fairly clear shots with little grain, especially faces, hair and nature scenes. Aims for a soft, natural look. Shallow depth of field or bokeh can produce artifacts."),
    # https://openmodeldb.info/models/4x-PurePhoto-span
    '4× PurePhoto SPAN': (
        "Für Amateur- und Profifotos, besonders für Haare und Tierfell. Auch kleine Fotos können gelingen. Als Richtwert nennt der Autor je nach Motiv etwa 300 Pixel an der kürzeren Seite.",
        "For amateur and professional photos, especially hair and fur. Small photos can also work. The author suggests roughly 300 pixels on the shorter side, depending on the subject."),
    # https://openmodeldb.info/models/4x-NomosUni-span-multijpg
    '4× NomosUni SPAN MultiJPG': (
        "Schneller 4×-Allrounder für JPEG-komprimiertes und bereits skaliertes Bildmaterial. Trainiert mit JPEG-Qualitäten bis hinunter zu 40 und mehreren Verfahren zum Verkleinern und Vergrößern.",
        "Fast general-purpose 4× upscaler for JPEG-compressed and previously resized images. Trained with JPEG quality down to 40 and several downsampling and upsampling methods."),
    # https://openmodeldb.info/models/4x-Nomos2-hq-mosr
    '4× Nomos2 HQ MoSR': (
        "Für saubere Fotos, trainiert auf Vorlagen ohne künstliche Qualitätsverluste. Bei sichtbaren JPEG-Artefakten empfiehlt der Autor, sie vor dem Vergrößern zu reduzieren.",
        "For clean photos, trained on inputs without added degradation. For visible JPEG artifacts, the author recommends reducing them before enlargement."),
    # https://openmodeldb.info/models/4x-FaceUpDAT
    '4× FaceUpDAT': (
        "Spezialisiert auf Gesichter in Fotos guter Ausgangsqualität. Auf dem FaceUp-Datensatz trainiert.",
        "Specializes in faces in good-quality photos. Trained on the FaceUp dataset."),
    # https://github.com/csslc/CCSR/tree/CCSR-v2.0
    'CCSR v2': (
        "Rekonstruiert feine Details in einem Diffusionsschritt. Verarbeitet überlappende Kacheln und gleicht die Farben an die Vorlage an. Kann Texturen verändern.",
        "Reconstructs fine detail in one diffusion step. Processes overlapping tiles and matches the original colors. May change textures."),
    # https://huggingface.co/ByteDance-Seed/SeedVR2-3B
    'SeedVR2 3B INT8': (
        "Generatives Modell zur Restaurierung von Bildern und Videos in einem Diffusionsschritt. Hier kommt die quantisierte 3B-Variante zum Einsatz.",
        "Generative model for restoring images and video in a single diffusion step. This app uses the quantized 3B variant."),
    # https://github.com/cswry/VOSR
    'VOSR 2.0': (
        "Generatives Modell für Einzelbilder. Rekonstruiert feine Strukturen in einem Schritt allein aus der Bildvorlage.",
        "Generative model for still images. Reconstructs fine structures in one step using the image alone."),
    # https://openmodeldb.info/models/4x-Nomos8kDAT
    '4× Nomos8kDAT': (
        "Für die vierfache Vergrößerung von Fotos. Beim Training wurden JPEG-Kompression, Unschärfe und Größenänderungen kombiniert.",
        "For 4× photo enlargement. Training combined JPEG compression, blur and resizing."),
    # https://openmodeldb.info/models/4x-RealWebPhoto-v4-dat2
    '4× RealWebPhoto v4 DAT2': (
        "Für Webfotos, auch nach mehrfachem Verkleinern und erneuter JPEG- oder WebP-Kompression. Berücksichtigt außerdem Rauschen und optische Unschärfe.",
        "For web photos, including repeated resizing and JPEG or WebP recompression. Also addresses noise and lens blur."),
    # https://github.com/xinntao/Real-ESRGAN
    'Real-ESRGAN 2×/4× Plus': (
        "Allrounder für die Restaurierung und Vergrößerung realer Aufnahmen. Auf synthetisch erzeugten Bildstörungen trainiert, darunter Unschärfe, Rauschen und Kompression.",
        "General-purpose restoration and enlargement for real-world imagery. Trained with synthetic degradation, including blur, noise and compression."),
    # https://openmodeldb.info/models/4x-NMKD-Siax-CX
    '4× NMKD Siax': (
        "Allrounder für saubere oder leicht komprimierte Vorlagen. Für JPEG nennt der Autor eine Qualitätseinstellung ab etwa 75.",
        "General-purpose upscaler for clean or lightly compressed inputs. For JPEG, the author suggests a quality setting of about 75 or higher."),
    # https://openmodeldb.info/models/4x-Remacri
    '4× Foolhardy Remacri': (
        "Kombiniert mehrere Modelle, darunter Siax und Superscale. Ziel sind mehr Details und weniger Glättung, besonders bei Hautstrukturen.",
        "Blends several models, including Siax and Superscale. Aims for more detail and less smoothing, particularly on skin."),
    # https://openmodeldb.info/models/4x-UltraSharp
    '4× UltraSharp': (
        "Erzeugt ausgeprägte Details und Texturen. Hauptsächlich auf JPEG-Kompression trainiert, auch für stark komprimierte Vorlagen geeignet.",
        "Produces pronounced detail and texture. Trained mainly on JPEG compression and can also handle heavily compressed inputs."),
    # https://openmodeldb.info/models/4x-UltraSharpV2
    '4× UltraSharp V2': (
        "Für realistische Motive, Anime, Cartoons, Illustrationen und Kunstwerke. Die Vollversion verwendet DAT2.",
        "For realistic imagery, anime, cartoons, illustrations and artwork. The full model uses DAT2."),
    # https://openmodeldb.info/models/4x-UltraSharpV2
    '4× UltraSharp V2 Lite': (
        "Lite-Variante der V2-Reihe für realistische Motive, Anime, Cartoons und Illustrationen. Verwendet die kompaktere RealPLKSR-Architektur.",
        "Lite variant of the V2 family for realistic imagery, anime, cartoons and illustrations. Uses the smaller RealPLKSR architecture."),
    # https://github.com/JingyunLiang/SwinIR
    'SwinIR-S 4×': (
        "Leichte SwinIR-Variante für klassische 4×-Vergrößerung. Auf DIV2K trainiert, für bikubisch verkleinerte Vorlagen.",
        "Lightweight SwinIR variant for classical 4× enlargement. Trained on DIV2K for inputs reduced with bicubic downsampling."),
    # https://github.com/xinntao/Real-ESRGAN/blob/master/docs/model_zoo.md
    'Real-ESRGAN 4× Plus Anime 6B': (
        "Für Anime-Illustrationen optimierte 4×-Variante. Verwendet ein kleineres Netz mit sechs Modellblöcken.",
        "A 4× variant optimized for anime illustrations. Uses a smaller network with six model blocks."),
    # https://openmodeldb.info/models/4x-AnimeSharp
    '4× AnimeSharp': (
        "Für Anime, auch für Schrift einsetzbar. Kombiniert UltraSharp und TextSharp. Laut Autor liegen die Stärken vor allem bei Anime.",
        "For anime, with support for text as well. Blends UltraSharp and TextSharp. The author reports better results on anime than on text."),
    'Lanczos': (
        "Klassische Skalierung ohne KI. Interpoliert vorhandene Bildpunkte und eignet sich auch für schnelle Größenanpassungen.",
        "Traditional scaling without AI. Interpolates existing pixels and is useful for quick resizing."),
    '4× NickelbackFS': ('Für saubere Bilder und realistische Texturen.', 'For clean images and realistic textures.'),
    '4× NMKD Superscale SP': ('Für realistische Bilder mit Rauschen oder Kompressionsartefakten.', 'For realistic images with noise or compression artifacts.'),
    '8× NMKD Superscale': ('Erster Upscaler bei Hires Fix · Ultimate für DreamShaper 8.', 'First upscaler in Hires Fix · Ultimate for DreamShaper 8.'),
}


def pointer_work_area(widget, x, y):
    if widget.tk.call('tk', 'windowingsystem') == 'win32':
        import ctypes
        from ctypes import wintypes

        class MonitorInfo(ctypes.Structure):
            _fields_ = [('size', wintypes.DWORD), ('monitor', wintypes.RECT),
                        ('work', wintypes.RECT), ('flags', wintypes.DWORD)]

        user32 = ctypes.windll.user32
        nearest = user32.MonitorFromPoint
        nearest.argtypes = (wintypes.POINT, wintypes.DWORD)
        nearest.restype = wintypes.HANDLE
        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        monitor = nearest(wintypes.POINT(x, y), 2)
        if monitor and user32.GetMonitorInfoW(wintypes.HANDLE(monitor), ctypes.byref(info)):
            return info.work.left, info.work.top, info.work.right, info.work.bottom
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()


class ModelHints:
    """Show a non-focusable hint beside the highlighted row or selected control."""
    def __init__(self, control, selected, language, describe=None):
        self.control = control
        self.selected = selected
        self.language = language
        self.describe = describe
        self.timer = self.window = self.key = None
        control.bind("<Enter>", lambda e: self.schedule(self.selected()), add="+")
        for event in ("<Leave>", "<ButtonPress>", "<Unmap>", "<Destroy>"):
            control.bind(event, self.hide, add="+")

    def schedule(self, key):
        if key == self.key:
            return
        self.hide()
        if key is not None and (self.describe or key in DESCRIPTIONS):
            self.key = key
            self.timer = self.control.after(450, self.show)

    def hide(self, *_):
        self.key = None
        if self.timer is not None:
            self.control.after_cancel(self.timer)
            self.timer = None
        if self.window is not None:
            self.window.destroy()
            self.window = None

    def show(self):
        self.timer = None
        control = self.control
        window = self.window = tk.Toplevel(control)
        window.withdraw()
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        text = self.describe(self.key) if self.describe else DESCRIPTIONS[self.key][int(self.language() == "en")]
        tk.Label(window, text=text, fg="#eee9df", bg="#25231f", padx=10, pady=7,
                 wraplength=325, justify="left").pack()
        window.update_idletasks()
        width, height = window.winfo_reqwidth(), window.winfo_reqheight()
        pointer_x, pointer_y = control.winfo_pointerxy()
        left, top, right, bottom = pointer_work_area(control, pointer_x, pointer_y)
        x, y = pointer_x + 12, pointer_y + 18
        if x + width > right:
            x = pointer_x - width - 12
        if y + height > bottom:
            y = pointer_y - height - 12
        x = max(left, min(x, right - width))
        y = max(top, min(y, bottom - height))
        window.geometry(f"+{x}+{y}")
        window.deiconify()

    def bind_choices(self, values):
        # The ttk dropdown is a Tcl listbox, without a Python widget wrapper.
        combo = self.control
        tkapp = combo.tk
        popup = tkapp.call('ttk::combobox::PopdownWindow', combo)
        rows = str(popup) + '.f.l'
        if not tkapp.call('winfo', 'exists', rows):
            return

        def hover(y):
            index = tkapp.call(rows, 'nearest', y)
            options = values()
            if index != '' and 0 <= int(index) < len(options):
                self.schedule(options[int(index)])
            else:
                self.hide()

        tkapp.call('bind', rows, '<Motion>', '+' + combo.register(hover) + ' %y')
        dismiss = combo.register(self.hide)
        for event in ('<Leave>', '<Unmap>', '<ButtonRelease-1>', '<Escape>'):
            tkapp.call('bind', rows, event, '+' + dismiss)

    def bind_menu(self, menu):
        def active(_event):
            index = menu.index("active")
            key = menu.entrycget(index, "value") if index is not None and menu.type(index) == "radiobutton" else None
            self.schedule(key)
        menu.bind("<<MenuSelect>>", active, add="+")
        for event in ("<Unmap>", "<Leave>", "<ButtonRelease-1>", "<Escape>"):
            menu.bind(event, self.hide, add="+")
