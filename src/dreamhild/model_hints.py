"""Bilingual descriptions for the upscaler menu."""
import tkinter as tk
import ui_standard as ui
from dreamhild_workflows import MODELS, UPSCALERS

# Adapt documented model strengths to the choice of a generated image.
DESCRIPTIONS = {
    MODELS['flux3']: ('Fotografie und komplexe Szenen. Bildaufbau, räumliche Beziehungen und Schrift präzise beschreiben.',
                      'Photography and complex scenes. Describe layout, spatial relationships and lettering precisely.'),
    MODELS['qwen2512']: ('Fotografie, Illustrationen und Schrift. Motiv und Bildaufbau in ganzen Sätzen beschreiben.',
                         'Photography, illustrations and lettering. Describe the subject and composition in full sentences.'),
    MODELS['beyond']: ('Fotografie und Fantasy. Motiv, Umgebung, Licht und Farben beschreiben.',
                       'Photography and fantasy. Describe the subject, setting, light and colors.'),
    MODELS['realanima']: ('Fotorealistische Porträts und Szenen. Perspektive, Licht und Oberflächen beschreiben.',
                          'Photorealistic portraits and scenes. Describe perspective, lighting and textures.'),
    MODELS['anima']: ('Anime, 2,5D und künstlerische Illustrationen. Stil, Linienführung und Schattierung beschreiben.',
                      'Anime, 2.5D and artistic illustrations. Describe style, linework and shading.'),
    MODELS['dreamxl']: (
        'Fotografie, Malerei und Fantasy-Illustrationen. Medium und Licht im Prompt bestimmen den Bildeindruck mit.',
        'Photography, painting and fantasy illustration. The medium and lighting in the prompt help shape the look.'),
    MODELS['perfect']: (
        'Anime, halbrealistische Motive und 3D-Illustrationen. Stil, Motiv und Bildaufbau als Tags angeben.',
        'Anime, semi-realism and 3D illustration. Use tags for style, subject and composition.'),
    MODELS['cyberxl']: (
        'Fotorealistische Porträts und Szenen. Bildausschnitt, Licht und Oberflächen beschreiben.',
        'Photorealistic portraits and scenes. Describe framing, light and textures.'),
    MODELS['ponyultra']: (
        'Fotorealistische Porträts und Szenen mit natürlichem Licht und detaillierter Hautstruktur. Motiv, Pose und Licht als Tags angeben.',
        'Photorealistic portraits and scenes with natural light and detailed skin texture. Use tags for subject, pose and lighting.'),
    MODELS['ponysemi']: (
        'Stilisierte Porträts und halbrealistische Szenen. Nach den Score-Tags Motiv, Ausdruck und Licht angeben.',
        'Stylized portraits and semi-realistic scenes. Follow the score tags with subject, expression and lighting.'),
    MODELS['pony']: (
        'Fotorealistische Motive. Kurze englische Tags zu Motiv, Pose und Licht.',
        'Photorealism. Use short tags for subject, pose and lighting.'),
    MODELS['illsemi']: (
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
    MODELS['cyber']: (
        'SD 1.5 für fotorealistische Porträts und Szenen. Motiv, Umgebung und Licht zuerst beschreiben. Der VAE ist enthalten.',
        'SD 1.5 for photorealistic portraits and scenes. Describe the subject, setting and light first. Includes the VAE.'),
    MODELS['z']: (
        'Schnelle Generierung in 9 Schritten. Die Szene in ganzen Sätzen beschreiben.',
        'Fast generation in 9 steps. Describe the scene in full sentences.'),
    MODELS['zanime']: (
        'Anime in 8 Schritten. Pose, Gesichtsausdruck und Farben beschreiben.',
        'Anime in 8 steps. Describe pose, expression and colors.'),
    MODELS['schnell']: (
        'Vier Schritte. Motiv, Umgebung und Licht in ganzen Sätzen beschreiben.',
        'Four steps. Describe the subject, setting and lighting in full sentences.'),
    MODELS['flux']: (
        'Generierung in 4 Schritten. Räumliche Zusammenhänge in ganzen Sätzen beschreiben.',
        'Generation in 4 steps. Describe spatial relationships in full sentences.'),

    # https://openmodeldb.info/models/4x-UltraSharp
    UPSCALERS['ultra']: (
        'Betont feine Strukturen wie Stofffasern, Stein oder Baumrinde. Gut, wenn die Oberflächen im Grundbild zu glatt wirken.',
        'Brings out fine textures such as fabric, stone and bark. Useful when surfaces in the base image look too smooth.'),
    # https://huggingface.co/ai-forever/Real-ESRGAN
    UPSCALERS['esr4']: (
        'Für fotorealistische Porträts. Das Modell arbeitet Gesichtszüge heraus, die auf kleinen Bildern weich erscheinen.',
        'For photorealistic portraits. Brings out facial features that look soft in small images.'),
    # https://github.com/xinntao/Real-ESRGAN
    UPSCALERS['esrplus']: (
        'Für realistische Szenen mit leichtem Rauschen oder unscharfen Konturen. Kann dabei auch gewolltes Filmkorn abschwächen.',
        'For realistic scenes with slight noise or soft edges. It may also reduce intentional film grain.'),
    # https://openmodeldb.info/models/4x-NMKD-Siax-CX
    UPSCALERS['siax']: (
        'Allrounder für klare Grundbilder. Eignet sich auch für Motive mit leichten Kompressionsspuren.',
        'A general-purpose choice for clean base images. Also suitable for images with mild compression artifacts.'),
    # https://openmodeldb.info/models/4x-Remacri
    UPSCALERS['remacri']: (
        'Für Porträts, bei denen die Haut ihre feine Struktur behalten soll. Glättet zurückhaltend, damit kleine Details sichtbar bleiben.',
        'For portraits where fine skin texture should remain visible. Uses gentle smoothing to preserve small details.'),
    # The exact 150000_G file is catalogued for clean realistic images. The 4×
    # OpenModelDB entry below describes a different model.
    # https://huggingface.co/spaces/imxieyi/waifu2x-ios-model-converter/blob/main/known_models.yaml
    UPSCALERS['nmkd8']: (
        'Für klare, fotorealistische Motive mit wenig Rauschen.',
        'For clean, photorealistic scenes with little noise.'),
    # https://openmodeldb.info/models/4x-NMKD-Superscale
    UPSCALERS['supersp']: (
        'Für fotorealistische Motive, wenn störendes Rauschen oder sichtbare Kompressionsspuren geglättet werden sollen.',
        'For photorealistic scenes where you want to smooth out unwanted noise or visible compression artifacts.'),
    # https://openmodeldb.info/models/4x-NickelbackFS
    UPSCALERS['nickel']: (
        'Für saubere, realistische Grundbilder, die schon viele feine Details enthalten. Soll diese beim Vergrößern möglichst bewahren.',
        'For clean, realistic base images that already contain fine detail. Aims to preserve that detail during enlargement.'),

    # https://openmodeldb.info/models/4x-ClearRealityV1
    UPSCALERS['clear']: (
        "Für relativ klare Aufnahmen mit wenig Korn, besonders Gesichter, Haare und Naturmotive. Zeichnet eher weich und natürlich. In unscharfen Hintergründen können Artefakte entstehen.",
        "For fairly clear images with little grain, especially faces, hair and nature scenes. Produces a soft, natural look. Out-of-focus backgrounds may develop artifacts."),
    # https://openmodeldb.info/models/4x-PurePhoto-span
    UPSCALERS['pure']: (
        'Für fotorealistische Porträts und Tierbilder. Arbeitet besonders feine Haarsträhnen und Fellstrukturen heraus.',
        'For photorealistic portraits and animals. Especially suited to bringing out fine strands of hair and fur.'),
    # https://openmodeldb.info/models/4x-FaceUpDAT
    UPSCALERS['face']: (
        "Für Gesichter auf Fotos mit guter Ausgangsqualität. Auf Porträtaufnahmen trainiert.",
        "For faces in good-quality photos. Trained on portrait images."),
    # https://openmodeldb.info/models/4x-Nomos2-hq-mosr
    UPSCALERS['nomos2']: (
        'Für saubere, fotorealistische Grundbilder direkt aus der Generierung. Am besten bei klaren Konturen ohne sichtbare Kompressionsspuren.',
        'For clean, photorealistic images straight from generation. Best with well-defined edges and no visible compression artifacts.'),
    # https://openmodeldb.info/models/4x-RealWebPhoto-v4-dat2
    UPSCALERS['webphoto']: (
        "Für Fotos aus dem Web, besonders nach mehrfachem Skalieren oder erneuter JPEG- oder WebP-Kompression.",
        "For photos from the web, especially after repeated resizing or JPEG or WebP recompression."),
    # https://openmodeldb.info/models/4x-NomosUni-span-multijpg
    UPSCALERS['multi']: (
        'Schneller Allrounder für unterschiedliche Bildstile. Besonders geeignet, wenn ein Bild schon skaliert oder als JPEG gespeichert wurde.',
        'A fast all-rounder for a range of styles. Especially useful for images that have already been resized or saved as JPEGs.'),
    # https://openmodeldb.info/models/4x-Nomos8kDAT
    UPSCALERS['nomos8']: (
        'Für fotorealistische Szenen, in denen feine Strukturen nach dem Verkleinern weich oder verwaschen wirken.',
        'For photorealistic scenes where fine textures look soft or washed out after downsampling.'),

    # https://openmodeldb.info/models/4x-AnimeSharp
    UPSCALERS['anime']: (
        'Für Anime und Zeichnungen mit markanten Konturen. Kann auch vorhandene Schrift schärfen, etwa auf Schildern im Bild.',
        'For anime and drawings with bold outlines. Can also sharpen existing lettering, such as text on signs.'),
    # https://github.com/xinntao/Real-ESRGAN/blob/master/docs/model_zoo.md
    UPSCALERS['animeplus']: (
        'Kompaktes Modell speziell für Anime-Illustrationen mit klaren Linien und flächigen Farben.',
        'A compact model designed for anime illustrations with clean lines and flat areas of color.'),
    # https://openmodeldb.info/models/4x-UltraSharpV2
    UPSCALERS['sharpv2']: (
        'Vielseitig bei gemischten Stilen, etwa realistisch wirkenden Figuren vor einem gemalten Hintergrund. Auch für Anime und Cartoons.',
        'Versatile across styles, such as realistic figures against a painted background. Also suitable for anime and cartoons.'),
    UPSCALERS['lite']: (
        'Kompaktere Variante von UltraSharp V2 für Illustrationen, Anime, Cartoons und realistische Szenen.',
        'A smaller variant of UltraSharp V2 for illustrations, anime, cartoons and realistic scenes.'),
    # https://github.com/JingyunLiang/SwinIR
    UPSCALERS['swin']: (
        'Für klare Bilder, die durch Verkleinern an Schärfe verloren haben. Besonders auf bikubisch verkleinerte Vorlagen abgestimmt.',
        'For clean images that lost sharpness when reduced in size. Trained specifically on images downsampled with bicubic interpolation.'),

    # https://github.com/cswry/VOSR
    UPSCALERS['vosr']: (
        'Ergänzt feine Strukturen auf Oberflächen, die zu glatt wirken.',
        'Adds fine texture to surfaces that look too smooth.'),
    # https://huggingface.co/ByteDance-Seed/SeedVR2-3B
    UPSCALERS['seedvr']: (
        'Für weich gezeichnete Motive, bei denen neue Details entstehen dürfen. Kann feine Gesichtszüge und Texturen sichtbar verändern.',
        'For soft images where new detail is welcome. May visibly change subtle facial features and textures.'),
    # https://huggingface.co/ByteDance-Seed/SeedVR2-7B
    UPSCALERS['seedvr7']: (
        'Kann in Haaren, Stoffen und Landschaften feinere Strukturen ergänzen. Wirkt bei manchen Motiven zurückhaltender als die 3B-Version.',
        'Can add finer textures to hair, fabrics and landscapes. The effect can be subtler than with the 3B version.'),
    # https://kandinskylab.ai/open-source-image-sr-2-en.html
    # https://github.com/kandinskylab/kandinsky-image-sr
    UPSCALERS['kandinsky']: (
        'Arbeitet bei Porträts feine Hautstrukturen und einzelne Haarsträhnen heraus. Bei Kleidung kann die Webstruktur deutlicher hervortreten. Kleine Schrift kann sich verändern.',
        'Brings out fine skin texture and individual strands of hair in portraits. Can reveal the weave of clothing fabrics. Small lettering may change.'),
    UPSCALERS['lanczos']: (
        'Passt die Bildgröße ohne KI an. Gut, wenn der vorhandene Zeichenstil oder das Filmkorn erhalten bleiben soll und keine neuen Details gewünscht sind.',
        'Resizes without AI. Useful when you want to retain the drawing style or film grain without generating new detail.'),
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
    left, top = widget.winfo_vrootx(), widget.winfo_vrooty()
    return left, top, left + widget.winfo_vrootwidth(), top + widget.winfo_vrootheight()


def position_tooltip(window, control):
    """Use Scalerina's cursor offsets and flip each axis independently."""
    window.update_idletasks()
    px, py = control.winfo_pointerxy()
    left, top, right, bottom = pointer_work_area(control, px, py)
    width, height = window.winfo_reqwidth(), window.winfo_reqheight()
    x, y = px + 14, py + 18
    if left <= px < right and x + width > right:
        x = max(left, px - width - 14)
    if top <= py < bottom and y + height > bottom:
        y = max(top, py - height - 18)
    # Tk interprets a leading minus as an offset from the opposite edge.
    window.geometry(f"+{x}+{y}")


class ModelHints:
    """Show the hint near the pointer for the selected control or menu row."""
    def __init__(self, control, selected, language, describe=None):
        self.control = control
        self.selected = selected
        self.language = language
        self.describe = describe
        self.timer = self.window = self.key = None
        # A closed selector is anchored to the field. An open native menu
        # keeps the hint beside its highlighted row, clear of the pointer.
        self.bridge = None
        self.at_field = False
        for seq in ("<Enter>", "<FocusIn>"):
            control.bind(seq, lambda e: self.schedule(self.selected(), field=True), add="+")
        control.bind("<Leave>", self.leave, add="+")
        for event in ("<ButtonPress>", "<FocusOut>", "<Escape>", "<Unmap>", "<Destroy>"):
            control.bind(event, self.hide, add="+")

    stay = ui.ControlHint.stay
    leave = ui.ControlHint.leave

    def schedule(self, key, *, field=False):
        self.stay()
        if key == self.key and field == self.at_field:
            return
        self.hide()
        if key is not None and (self.describe or key in DESCRIPTIONS):
            self.key = key
            self.at_field = field
            self.timer = self.control.after(500, self.show)

    def hide(self, *_):
        self.stay()
        ui.forget_hint(self)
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
        window = self.window = tk.Toplevel(control, takefocus=False)
        window.withdraw()
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        text = self.describe(self.key) if self.describe else DESCRIPTIONS[self.key][int(self.language() == "en")]
        ui.hint_label(window, text)
        window.bind("<Enter>", self.stay)
        window.bind("<Leave>", self.leave)
        if self.at_field:
            window.update_idletasks()
            if self.window is not window:
                return
            x, y = control.winfo_rootx(), control.winfo_rooty()
            w, h = control.winfo_width(), control.winfo_height()
            area = ui.hint_area(control, x + w // 2, y + h // 2)
            size = window.winfo_reqwidth(), window.winfo_reqheight()
            left, top = ui.hint_origin(area, (x, y, w, h), size, ui.logical_px(control, 6))
            window.geometry(f"+{left}+{top}")
            ui.watch_hint(self)
        else:
            position_tooltip(window, control)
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
