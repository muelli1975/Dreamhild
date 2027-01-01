"""Model selection and independent model downloads, following RestoRenate and Scalerina."""
import ui_standard as ui
from dialog_buttons import DialogButton
import download_view
from language import tr
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from titlebar import bind_dialog_caption, set_program_icon
from tkinter import font, ttk
from textwrap import fill
import webbrowser

from upscalers import GROUPS as UPSCALER_GROUPS
from dreamhild_workflows import MODELS, SD15, SDXL_MODELS, ILLUSTRIOUS_MODELS, PONY_MODELS, Z_MODELS, FLUX_MODELS, UPSCALERS
import storage
from storage import CAT, Cancelled, Store, available_path, check, runtime_ready
from theme import APP_BG, PANEL_BG, MUTED, TEXT, GOLD, GOLD_LIGHT, BORDER, checkbox, set_control_state, attach_tooltip
from model_hints import pointer_work_area
from progress_track import ProgressTrack
from progress_text import ProgressText
from assistant_backend import prepare_assistant
from embeddings import NAMES, LABELS as EMBEDDING_LABELS


LABELS = {'detail_sam':'Segment Anything · ViT-B', 'detailer':'ComfyUI · Impact Pack', 'detail_face_hand':'Gesichter und Hände · Detektoren',
          'detail_foot':'Füße · Detektor', 'runtime':'ComfyUI · Windows NVIDIA / CPU', 'runtime_amd':'ComfyUI · Windows AMD (ROCm)', **MODELS, 'dream_checkpoint':MODELS['dream'],
          **{key:'Embedding · '+EMBEDDING_LABELS.get(key,key) for key in NAMES}, 'dmd':'DMD2 · SDXL (LoRA)', 'lcm':'LCM · SD 1.5 (LoRA)', 'glasses':'3D Glasses · SDXL (LoRA)',
          **{key+'_hires': MODELS[key].split(' · ')[0]+' · Hires Fix · Signature' for key in SD15},
          **{key:label for key,label in UPSCALERS.items() if key != 'lanczos'},
          'assistant':'Qwen3.5-4B · Q4_K_M', 'assistant_gemma':'Gemma 4 E4B · Q4_0'}
LABELS.update({'runtime_linux_cpu':'ComfyUI · Linux CPU', 'runtime_linux_cuda':'ComfyUI · Linux CUDA',
               'runtime_linux_rocm':'ComfyUI · Linux ROCm', 'runtime_macos_mps':'ComfyUI · Apple Metal',
               'runtime_macos_cpu':'ComfyUI · macOS CPU'})


def alphabetical(keys):
    return tuple(sorted(keys, key=lambda k: MODELS[k].split(' · ')[0].casefold()))

IMAGE_GROUPS = (
    ('SDXL', alphabetical(SDXL_MODELS)),
    ('Illustrious', alphabetical(ILLUSTRIOUS_MODELS)),
    ('Pony', alphabetical(PONY_MODELS)),
    ('SD 1.5', alphabetical(SD15)),
    ('Z-Image', alphabetical(Z_MODELS)),
    ('FLUX', alphabetical(FLUX_MODELS)),
    ('Qwen-Image', ('qwen2512',)),
    ('Anima', ('anima','realanima')),
)
EXTRAS = ('glasses','dmd','lcm')
if not storage.UNIX_RUNTIME:
    EXTRAS += ('detail_face_hand', 'detail_sam',
               'detail_foot', 'detailer')
BUNDLED_UPSCALERS = tuple(key for _, keys in UPSCALER_GROUPS[:-1] for key in keys)
OPTIONAL_UPSCALERS = UPSCALER_GROUPS[-1][1]
ASSISTANTS = ('assistant','assistant_gemma')
# Shared upscalers use the same license labels as RestoRenate.
NOTES = {
    'detail_face_hand':'Apache 2.0', 'detail_sam':'Apache 2.0', 'detail_foot':'OpenRAIL',
    'detailer':'GPL-3.0 / AGPL-3.0',
    'flux3':'FLUX Kommunity License v1.0', 'qwen2512':'Apache 2.0',
    'anima':'CircleStone Non-Commercial License 1.2',
    'realanima':'CircleStone Non-Commercial License 1.2', 'beyond':'Apache 2.0',
    'kandinsky':'MIT / Apache 2.0',
    'assistant':'Apache 2.0', 'assistant_gemma':'Apache 2.0', 'z':'Apache 2.0',
    'zanime':'Apache 2.0', 'nickel':'GPL-3.0-only',
    **dict.fromkeys(('art','cyberxl','dreamxl','jug','night','real','glasses'),'Open RAIL++-M'),
    **dict.fromkeys(('cyber','dream','photon'),'Open RAIL-M'),
    **dict.fromkeys(('ill','illsemi','perfect'),'FAIPL · Illustrious-Basis'),
    **dict.fromkeys(('pony','ponysemi','ponyultra'),'FAIPL · Pony-Basis'),
    **dict.fromkeys(('CyberRealistic_Negative_New','CyberRealistic_Negative_PONY','sdxl_cyberrealistic_simpleneg'),'Open RAIL-M'),
    **dict.fromkeys(('EasyNegative','BadDream','UnrealisticDream'),'Lizenz unklar'),
    'rev':'CC BY-NC-ND 4.0', 'dmd':'CC BY-NC-SA 4.0', 'lcm':'Open RAIL++', 'nmkd8':'WTFPL',
    'supersp':'WTFPL', 'siax':'WTFPL', 'pure':'CC BY-SA 4.0',
    'esr4':'BSD 3-Clause',
    'esrplus':'BSD 3-Clause', 'animeplus':'BSD 3-Clause',
    **dict.fromkeys(('clear','seedvr','seedvr7','vosr','swin','flux','schnell'),'Apache 2.0'),
    **dict.fromkeys(('face','nomos2','multi','nomos8','webphoto'),'CC BY 4.0'),
    **dict.fromkeys(('ultra','sharpv2','lite','anime','remacri'),'CC BY-NC-SA 4.0'),
}


LICENSE_TIPS = {
    'flux3': 'FLUX Kommunity License v1.0. Der öffentliche Mirror ändert die Bedingungen für Modellnutzung und kommerzielle Bildausgabe nicht.',
    'anima': 'CircleStone Non-Commercial License 1.2: nichtkommerzielle Modellnutzung; kommerzielle Nutzung erzeugter Bilder unter den separaten Lizenzbedingungen.',
    'qwen2512': 'Apache 2.0 für Qwen-Image-2512 und die Lightning-LoRA von LightX2V.',
    'jug': 'Civitai nennt Open RAIL++-M mit Zusatzbedingungen. Kandoos Modellkarte auf Hugging Face nennt OpenRAIL-M. Der Link öffnet die Bedingungen der Civitai-Version.',
    'cyber': 'Civitai nennt Open RAIL-M mit Zusatzbedingungen. Cyberdelias Modellkarte nennt im Text Open RAIL++-M.',
    'rev': 'Der Autor nennt in der Modellbeschreibung CC BY-NC-ND 4.0 und eigene Bedingungen. Die Civitai-Lizenzseite führt außerdem Open RAIL-M mit Anhang auf.',
    'perfect': 'Fair AI Public License 1.0-SD der Illustrious-Basis. Für den Checkpoint gelten zusätzlich die Angaben des Anbieters auf der verlinkten Modellseite.',
    'ill': 'Fair AI Public License 1.0-SD der Illustrious-Basis. Cyberdelias Modellkarte nennt für den Checkpoint außerdem Open RAIL++-M.',
    'illsemi': 'Fair AI Public License 1.0-SD der Illustrious-Basis. Cyberdelias Modellkarte führt für den Checkpoint OpenRAIL-M.',
    **dict.fromkeys(('pony','ponysemi'), 'Die Pony-Basis verwendet eine modifizierte Fair AI Public License 1.0-SD. Cyberdelias Modellkarte nennt für den Checkpoint außerdem Open RAIL++-M.'),
    'ponyultra': 'Die Pony-Basis verwendet eine modifizierte Fair AI Public License 1.0-SD. Die Modellseite führt die zusätzlichen Berechtigungen für diesen Checkpoint auf.',
    'dmd': 'Im Lizenzabschnitt der Modellkarte und im Lizenztext des Projekts steht CC BY-NC-SA 4.0.',
    'nickel': 'OpenModelDB nennt GPL-3.0-only für das Gewicht mit identischer SHA-256-Prüfsumme. Die vollständige Quellfreigabe wurde nicht unabhängig bestätigt.',
    'nmkd8': 'Der Modellkatalog von waifu2x-ios und ein Archiv nennen WTFPL für genau diese 8×-Datei mit identischer SHA-256-Prüfsumme. Eine direkte Bestätigung des Autors fehlt.',
}

LICENSE_TIPS['realanima'] = LICENSE_TIPS['anima']

MODEL_PAGES = {
    'realanima':'https://huggingface.co/sinatra-rd/real-dream-anima',
    'beyond':'https://huggingface.co/Nurburgring/BEYOND_REALITY_Z_IMAGE',
    'detail_sam':'https://github.com/facebookresearch/segment-anything',
    'detailer':'https://github.com/ltdrdata/ComfyUI-Impact-Pack',
    'flux3':'https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy',
    'qwen2512':'https://huggingface.co/Qwen/Qwen-Image-2512',
    'anima':'https://huggingface.co/circlestone-labs/Anima',
    'dreamxl': 'https://civitai.com/models/license/126688',
    'art': 'https://civitai.com/models/license/2653358',
    'cyberxl': 'https://civitai.com/models/license/2840768',
    'jug': 'https://civitai.com/models/license/1759168',
    'night': 'https://civitai.com/models/license/577919',
    'real': 'https://civitai.com/models/license/789646',
    'ill': 'https://civitai.com/models/1125067?modelVersionId=2657063',
    'illsemi': 'https://civitai.com/models/1991867?modelVersionId=2382874',
    'perfect': 'https://civitai.com/models/24350?modelVersionId=3187704',
    'pony': 'https://civitai.com/models/443821?modelVersionId=2884631',
    'ponysemi': 'https://civitai.com/models/709404?modelVersionId=2833750',
    'ponyultra': 'https://civitai.com/models/372465?modelVersionId=1920896',
    'cyber': 'https://civitai.com/models/license/2681234',
    'dream': 'https://civitai.com/models/license/128713',
    'photon': 'https://civitai.com/models/license/90072',
    'rev': 'https://civitai.com/models/7371?modelVersionId=428862',
    'z': 'https://huggingface.co/Tongyi-MAI/Z-Image-Turbo',
    'zanime': 'https://huggingface.co/SeeSee21/Z-Anime',
    'schnell': 'https://huggingface.co/black-forest-labs/FLUX.1-schnell',
    'flux': 'https://huggingface.co/black-forest-labs/FLUX.2-klein-4B',
    'glasses': 'https://civitai.com/models/license/266148',
    'dmd': 'https://huggingface.co/tianweiy/DMD2#license',
    'lcm': 'https://huggingface.co/latent-consistency/lcm-lora-sdv1-5',
    'assistant': 'https://huggingface.co/Qwen/Qwen3.5-4B',
    'assistant_gemma': 'https://huggingface.co/google/gemma-4-E4B-it-qat-q4_0-gguf',
    'pure': 'https://github.com/starinspace/StarinspaceUpscale',
    'animeplus': 'https://github.com/xinntao/Real-ESRGAN',
    'remacri': 'https://openmodeldb.info/models/4x-Remacri',
    'siax': 'https://openmodeldb.info/models/4x-NMKD-Siax-CX',
    'swin': 'https://github.com/JingyunLiang/SwinIR',
    'esr4': 'https://github.com/ai-forever/Real-ESRGAN',
    'esrplus': 'https://github.com/xinntao/Real-ESRGAN',
    'vosr': 'https://huggingface.co/CSWRY/VOSR#license',
    'kandinsky': 'https://huggingface.co/kandinskylab/Kandinsky-ImageSR-2.0#license',
    'nickel': 'https://openmodeldb.info/models/4x-NickelbackFS',
    'supersp': 'https://openmodeldb.info/models/4x-NMKD-Superscale',
    'nmkd8': 'https://github.com/imxieyi/waifu2x-ios-model-converter/blob/master/known_models.yaml#L3215-L3232',
}

def amount(size):
    if size < 1000:
        return f'{size} Byte'
    if size < 1e6:
        return f'{size / 1e3:.1f} kB'
    return f'{size / 1e6:.1f} MB' if size < 1e9 else f'{size / 1e9:.1f} GB'


def inspect_files(key, cancel=None):
    """Estimate transfers from metadata. Store.ensure verifies contents before use."""
    if key in storage.RUNTIMES.values() and runtime_ready(key):
        return {}
    missing={}
    for spec in CAT[key]:
        if cancel is not None:
            check(cancel)
        size=spec['size']
        path=available_path(spec)
        if path:
            if path.stat().st_size==size:
                continue
            raise ValueError(tr('Prüfsumme oder Größe stimmt nicht: {}', path.name))
        part=Path(str(storage.ROOT/spec['path'])+'.part')
        try:
            offset=part.stat().st_size
        except FileNotFoundError:
            offset=0
        # A complete .part still needs verification and promotion on download.
        missing[spec['path']]=size-offset if offset<=size else size
    return missing


def scan_models(keys, cancel, events):
    try:
        for key in keys:
            check(cancel)
            try:
                events.put(('plan',(key,inspect_files(key,cancel))))
            except (OSError,ValueError) as exc:
                events.put(('error',(key,str(exc))))
    except Cancelled:
        pass
    finally:
        events.put(('done',None))


class PreloadDialog(tk.Toplevel):
    def __init__(self, app, start, excluded=()):
        super().__init__(app.win,bg=APP_BG)
        self.withdraw()
        set_program_icon(self)
        bind_dialog_caption(self)
        self.app, self.start = app, start
        self.title(tr('Modelle vorab laden …'))
        self.transient(app.win)
        self.resizable(False,False)
        self.protocol('WM_DELETE_WINDOW',self.destroy)
        self.values, self.notes, self.plans, self.errors = {}, {}, {}, {}
        self.touched=set()
        self.bundled_controls = {}
        self.timer=None
        center_x = app.win.winfo_rootx() + app.win.winfo_width()//2
        center_y = app.win.winfo_rooty() + app.win.winfo_height()//2
        left,top,right,bottom = pointer_work_area(self,center_x,center_y)
        scale = max(1, self.winfo_fpixels('1i') / 96)
        compact = bottom-top < 960 * scale or right-left < 1100 * scale
        # Reserve the status and action rows even on short screens or at high DPI.
        viewport = tk.Frame(self,bg=APP_BG)
        top_gap = 5 if compact else 12
        viewport.pack(fill='both',expand=True,padx=ui.INSET,pady=(top_gap,0))
        self.list_canvas = canvas = tk.Canvas(viewport,bg=APP_BG,highlightthickness=0,bd=0)
        canvas.pack(side='left',fill='both',expand=True)
        body=tk.Frame(canvas,bg=APP_BG)
        canvas.create_window(0,0,window=body,anchor='nw')
        self.images=tk.Frame(body,bg=PANEL_BG,padx=ui.INSET,pady=5 if compact else 8)
        self.upscalers=tk.Frame(body,bg=PANEL_BG,padx=ui.INSET,pady=5 if compact else 8)
        self.images.grid(row=0,column=0,padx=(0, ui.GAP_CONTROL),sticky='nsew')
        self.upscalers.grid(row=0,column=1,sticky='nsew')

        def heading(panel,title):
            ttk.Label(panel,text=tr(title),background=PANEL_BG).pack(anchor='w',pady=(0, ui.GAP_LABEL))

        license_rows = []
        option_rows = []

        def options(panel,keys):
            for key in keys:
                display=tr(LABELS[key])
                if key.startswith('assistant'):
                    key = app.assistant_bundle('qwen' if key == 'assistant' else key.removeprefix('assistant_'))
                row=tk.Frame(panel,bg=PANEL_BG)
                spacing=2 if panel is self.upscalers else 5
                row.pack(fill='x',pady=(0,0 if compact else spacing))
                option_rows.append((row, spacing))
                value=tk.BooleanVar(self)
                control=checkbox(row,display,value,lambda k=key:self.changed(k))
                if compact:
                    # Tighten row spacing without reducing the standard click area.
                    control.configure(height=24)
                control.pack(side='left')
                if key=='glasses':
                    attach_tooltip(control,lambda:tr('Optionale 3D-Brille für SDXL, Illustrious und Pony.'))
                if key=='dmd':
                    attach_tooltip(control,lambda:tr('Für „DMD2 · Base“ und „DMD2 · Hires Fix“.'))
                if key=='lcm':
                    attach_tooltip(control,lambda:tr('Beschleunigt die drei LCM-Verfahren für SD 1.5.'))
                note=tk.Label(row,bg=PANEL_BG,fg=MUTED,padx=6)
                if compact:note.configure(pady=0,bd=0)
                note.pack(side='right')
                license_rows.append((control, note))
                if key in excluded:
                    if key in BUNDLED_UPSCALERS:
                        try:
                            value.set(not inspect_files(key, Event()))
                        except (OSError, ValueError):
                            pass
                    set_control_state(control,'disabled')
                    note.configure(text=tr('Im Bildauftrag'))
                else:
                    self.values[key]=value
                    if key in BUNDLED_UPSCALERS:
                        self.bundled_controls[key] = control
                        control.configure(text_color_disabled=TEXT)
                    self.notes[key]=note
                    model_key = key.removesuffix('_cuda')
                    note.configure(text=tr(NOTES.get(model_key,'Modellhinweise')),cursor='hand2')
                    url = MODEL_PAGES.get(model_key, CAT[key][0]['url'].split('/resolve/')[0])
                    tip = LICENSE_TIPS.get(model_key)
                    if tip is None and '/models/license/' in url:
                        tip = 'Die verlinkte Lizenzseite dokumentiert die Lizenz und Zusatzbedingungen dieser Modellversion.'
                    if tip:
                        attach_tooltip(note, lambda tip=tip: fill(tr(tip), 68))
                    note.bind('<Button-1>',lambda _,url=url:webbrowser.open(url))

        def groups(panel,sections):
            for idx,(title,keys) in enumerate(sections):
                keys = tuple(k for k in keys if k in app.available_models)
                if not keys: continue
                tk.Label(panel,text=tr(title),bg=PANEL_BG,fg=GOLD_LIGHT,padx=0,pady=0).pack(
                    anchor='w',pady=((2 if compact else 5) if idx else 0,1))
                options(panel,keys)

        heading(self.images,'Bildmodelle')
        columns = tk.Frame(self.images, bg=PANEL_BG)
        columns.pack(fill='both', expand=True)
        self.model_columns = tuple(tk.Frame(columns, bg=PANEL_BG) for _ in range(2))
        first, second = self.model_columns
        first.grid(row=0, column=0, sticky='nw', padx=(0, ui.INSET))
        second.grid(row=0, column=1, sticky='nw')
        groups(first, IMAGE_GROUPS[:4])
        groups(second, IMAGE_GROUPS[4:])
        heading(self.upscalers,'Upscaler')
        options(self.upscalers,tuple(k for k in (*BUNDLED_UPSCALERS,*OPTIONAL_UPSCALERS)
                                     if k in app.available_upscalers))
        heading(second,'Zusatzmodelle')
        options(second,EXTRAS)
        heading(second,'Prompt-Assistenz')
        options(second,ASSISTANTS)
        self.shared_runtime=tk.StringVar(self)
        shared=tk.Label(second,textvariable=self.shared_runtime,bg=PANEL_BG,fg=MUTED,
                        padx=0,anchor='w')
        shared.pack(anchor='w',pady=(ui.GAP_LABEL, 0))
        # Reserve the wider of the installed and download states before the first map.
        measure=font.Font(root=self,font=shared.cget('font')).measure
        states=(tr('Vorhanden'),amount(999_900_000),amount(1_000_000_000))
        self.shared_runtime.set(max(map(self.runtime_text,states),key=measure))
        footer=tk.Frame(self,bg=APP_BG,padx=ui.INSET,pady=5 if compact else ui.GAP_CONTROL)
        footer.pack(fill='x')
        self.download_list = download_view.PreloadDownloadList(footer, app.language)
        self.download_list.pack(fill='x', pady=(0, ui.GAP_LABEL))
        self.total=tk.StringVar(self)
        self.runtime=tk.StringVar(self)
        for variable in (self.total,self.runtime):
            line=tk.Label(footer,textvariable=variable,bg=APP_BG,fg=MUTED,width=1,anchor='w')
            line.pack(fill='x',pady=(0,2 if compact else 8))
            if variable is self.total:
                attach_tooltip(line,lambda:fill(self.total.get(),80) if self.errors else '')
        actions=tk.Frame(footer,bg=APP_BG)
        actions.pack(fill='x')
        DialogButton(actions,text=tr('Alle auswählen'),command=lambda:self.select_all(True)).pack(side='left')
        DialogButton(actions,text=tr('Auswahl leeren'),command=lambda:self.select_all(False)).pack(side='left',padx=ui.HALF_CONTROL)
        cancel=DialogButton(actions,text=tr('Abbrechen'),command=self.destroy)
        self.submit=DialogButton(actions,text=tr('Vorab laden'),style='Primary.TButton',command=self.apply)
        self.submit.pack(side='right')
        cancel.pack(side='right',padx=ui.HALF_CONTROL)
        self.bind('<Escape>',lambda _:self.destroy())
        self.update_idletasks()
        limit = bottom-top-64-footer.winfo_reqheight()-top_gap
        bar = ttk.Scrollbar(viewport, orient='vertical', command=canvas.yview)
        scrollbar_width = bar.winfo_reqwidth()
        usable_width = right - left - 40 - 2*14
        if body.winfo_reqwidth() + scrollbar_width > usable_width:
            self.images.configure(padx=4)
            self.upscalers.configure(padx=4)
            first.grid_configure(padx=(0, ui.GAP_CONTROL))
            for note in self.notes.values():
                note.configure(padx=2)
            # Let the runtime summary wrap within the model column.
            shared.configure(wraplength=1)
            self.update_idletasks()
            shared.configure(wraplength=second.winfo_reqwidth())
            self.update_idletasks()
        # Reserve space for the widest status before starting the background scan.
        columns.grid_columnconfigure(1,minsize=second.winfo_reqwidth())
        self.update_idletasks()
        width,height = body.winfo_reqwidth(),body.winfo_reqheight()
        if width + scrollbar_width > usable_width:
            # Fit the three columns to the usable width. Only move a licence
            # below its model when the two labels do not fit on the same row.
            columns.grid_columnconfigure(1,minsize=0)
            shared.configure(wraplength=1)
            self.update_idletasks()
            panels = (first, second, self.upscalers)
            natural = {p: p.winfo_reqwidth() for p in panels}
            minimum = {p: 0 for p in panels}
            for control, note in license_rows:
                panel = control.master.master
                indent = control.cget('checkbox_width') + 6
                minimum[panel] = max(minimum[panel], control.winfo_reqwidth(),
                                     indent + note.winfo_reqwidth())
            pane_padding = 2 * int(self.upscalers.cget('padx'))
            natural[self.upscalers] -= pane_padding
            available = sum(natural.values()) + usable_width - body.winfo_reqwidth() - scrollbar_width
            slack = sum(max(0,natural[p]-minimum[p]) for p in panels)
            excess = max(0, sum(natural.values())-available)
            widths = natural.copy()
            if slack:
                for panel in panels:
                    shrinkable = max(0, natural[panel] - minimum[panel])
                    reduction = (excess * shrinkable + slack - 1) // slack
                    widths[panel] = max(minimum[panel], natural[panel] - reduction)
            for control, note in license_rows:
                panel = control.master.master
                if control.winfo_reqwidth()+note.winfo_reqwidth()+6 <= widths[panel]:
                    note.pack_configure(padx=(ui.GAP_CONTROL, 0))
                else:
                    control.pack_configure(side='top',anchor='w')
                    indent = control.cget('checkbox_width') + 6
                    note.configure(anchor='w',justify='left',padx=0)
                    note.pack_configure(side='top',anchor='w',padx=(indent,0),pady=(0, ui.GAP_LABEL))
            self.update_idletasks()
            shared.configure(wraplength=second.winfo_reqwidth())
            columns.grid_columnconfigure(1,minsize=second.winfo_reqwidth())
            self.update_idletasks()
            width,height = body.winfo_reqwidth(),body.winfo_reqheight()
        if width + scrollbar_width > usable_width:
            horizontal = ttk.Scrollbar(viewport, orient='horizontal', command=canvas.xview)
            horizontal.pack(side='bottom', fill='x', before=canvas)
            canvas.configure(xscrollcommand=horizontal.set)
            limit -= horizontal.winfo_reqheight()
            usable_width -= scrollbar_width
        # Reclaim only the necessary gaps before adding vertical scrolling.
        # Leave text, licence links, checkbox sizes and the fixed footer intact.
        if not compact and height > limit:
            for reduction in range(1, 6):
                for row, spacing in option_rows:
                    row.pack_configure(pady=(0,max(0,spacing-reduction)))
                self.update_idletasks()
                width,height=body.winfo_reqwidth(),body.winfo_reqheight()
                if height <= limit:
                    break
        canvas.configure(width=min(width,max(1,usable_width)),height=min(height,max(1,limit)),
                         scrollregion=(0,0,width,height))
        bar.pack(side='right',fill='y')
        canvas.configure(yscrollcommand=bar.set,yscrollincrement=1)
        self.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-50 if e.delta>0 else 50,'units'))
        if self.tk.call('tk','windowingsystem')=='x11':
            self.bind('<Button-4>',lambda _:canvas.yview_scroll(-50,'units'))
            self.bind('<Button-5>',lambda _:canvas.yview_scroll(50,'units'))
        self.download_list.share_space(canvas, bar, limit)
        self.shared_runtime.set('')
        self.update_idletasks()
        width,height = self.winfo_reqwidth(),self.winfo_reqheight()
        ui.place_dialog(self, 'preload', (width, height))
        self.scan()
        self.deiconify()
        self.grab_set()
        self.focus_set()

    def runtime_text(self,size):
        return tr('Gemeinsame Laufzeit · {} · {}',self.app.assistant_device,size)

    def scan(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
        if hasattr(self,'cancel'):
            self.cancel.set()
        self.cancel=cancel=Event()
        self.queue=events=Queue()
        self.plans.clear()
        self.errors.clear()
        keys=tuple(self.values)
        for k in keys:
            # Writing the same BooleanVar redraws the whole checkbox.
            if k not in self.touched and self.values[k].get():
                self.values[k].set(False)
        self.update_total()
        Thread(target=scan_models,args=((self.app.runtime_key,*keys),cancel,events),daemon=True).start()
        self.timer=self.after(50,self.poll)

    def poll(self):
        self.timer=None
        try:
            while True:
                kind,data=self.queue.get_nowait()
                if kind=='done':
                    self.update_total()
                    return
                if kind=='plan':
                    k,missing=data
                    self.plans[k]=missing
                    if k.startswith('assistant'):
                        gguf=CAT[k][0]['path']
                        runtime={p:n for p,n in missing.items() if p!=gguf}
                        size=amount(sum(runtime.values())) if runtime else tr('Vorhanden')
                        self.shared_runtime.set(self.runtime_text(size))
                    if k in self.bundled_controls:
                        set_control_state(self.bundled_controls[k], 'disabled' if not missing else 'normal')
                    installed = k in self.bundled_controls and not missing
                    if k in self.values and (installed or k not in self.touched):
                        if self.values[k].get() != (not missing):
                            self.values[k].set(not missing)
                elif kind=='error':
                    k,msg=data
                    self.errors[k]=msg
        except Empty:
            pass
        self.update_total()
        self.timer=self.after(75,self.poll)

    def changed(self,key):
        self.touched.add(key)
        self.update_total()

    def select_all(self,value):
        self.touched.update(self.values)
        for key, option in self.values.items():
            if key not in self.bundled_controls or self.plans.get(key) != {}:
                option.set(value)
        self.update_total()

    def selected_keys(self):
        # Present bundled upscalers never start a ComfyUI installation.
        return tuple(k for k,v in self.values.items() if v.get()
                     and not (k in BUNDLED_UPSCALERS and self.plans.get(k)=={}))

    def update_total(self):
        selected=self.selected_keys()
        needs_comfy=any(not k.startswith('assistant') for k in selected)
        required=(self.app.runtime_key,*selected) if needs_comfy else selected
        issue=next((self.errors[k] for k in required if k in self.errors),None)
        ready=bool(selected) and all(k in self.plans for k in required)
        missing={p:n for k in required for p,n in self.plans.get(k,{}).items()}
        if not selected:
            msg=tr('Keine Downloads erforderlich') if any(v.get() for v in self.values.values()) else tr('Keine Auswahl')
        elif issue:
            msg=' '.join(issue.splitlines())
        elif not ready:
            msg=tr('Modelldateien werden geprüft …')
        else:
            size=sum(missing.values())
            msg=tr('Noch etwa {} Download', amount(size)) if size else tr('Keine Downloads erforderlich')
        compute=tr(storage.COMPUTE_DEVICES[self.app.active_compute]) if needs_comfy or not selected else self.app.assistant_device
        rows = download_view.component_rows(missing)
        if needs_comfy and storage.UNIX_RUNTIME and not runtime_ready(self.app.runtime_key):
            rows.append(('ComfyUI · Python', None))
        self.download_list.update_rows(rows)
        if ready and rows:
            msg = ''
        self.total.set(' · '.join(filter(None, (tr('Berechnung: {}',compute), msg))))
        self.runtime.set((tr('ComfyUI · bereits eingerichtet') if runtime_ready(self.app.runtime_key) else
                          tr('ComfyUI · wird mitgeladen') if self.plans.get(self.app.runtime_key) else tr('ComfyUI · wird eingerichtet')) if needs_comfy else '')
        self.submit.configure(state='normal' if ready else 'disabled')

    def apply(self):
        if 'disabled' not in self.submit.state():
            selected=self.selected_keys()
            self.destroy()
            required = (self.app.runtime_key, *selected) if any(not k.startswith("assistant") for k in selected) else selected
            approved = {path: size for key in required for path, size in self.plans[key].items()}
            self.start(selected, approved)

    def destroy(self):
        self.cancel.set()
        if self.timer is not None:self.after_cancel(self.timer)
        super().destroy()


class ModelDownloads:
    def __init__(self,app):
        self.app=app
        self.dialog=self.window=None
        self.active=False
        self.keys=()
        self.events=Queue()

    def update_language(self):
        if self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.title(tr('Modelle vorab laden …'))
            self.dialog.update_total()
        if self.window is not None and self.window.winfo_exists():
            self.window.title(tr('Modelldownloads'))

    def open(self):
        if self.window is not None:
            if self.window.state() == 'withdrawn':
                ui.place_dialog(self.window, 'downloads')
            self.window.deiconify()
            self.window.lift()
        elif self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.lift()
        elif not self.app.closing:
            self.dialog=PreloadDialog(self.app,self.begin,self.app.job_keys)

    def begin(self,keys,approved=None):
        self.keys=keys
        self.active=True
        self.cancel=Event()
        self.window=win=tk.Toplevel(self.app.win,bg=APP_BG,padx=14,pady=12)
        win.withdraw()
        set_program_icon(win)
        win.title(tr('Modelldownloads'))
        win.transient(self.app.win)
        win.resizable(False, False)
        win.protocol('WM_DELETE_WINDOW',self.dismiss)
        win.bind('<Escape>',lambda _:self.dismiss())
        panel=tk.Frame(win,bg=PANEL_BG,padx=ui.INSET,pady=ui.GAP_CONTROL)
        panel.pack(fill='both',expand=True)
        panel.configure(width=max(410, font.nametofont('TkDefaultFont').measure('0'*48)) + 24)
        panel.columnconfigure(0, minsize=max(410, font.nametofont('TkDefaultFont').measure('0'*48)))
        self.title=ProgressText(panel,bg=PANEL_BG,fg=TEXT)
        self.title.grid(row=0,column=0,sticky='ew')
        self.bar=ProgressTrack(panel,PANEL_BG,GOLD,BORDER)
        self.bar.grid(row=1,column=0,sticky='ew',pady=ui.HALF_CONTROL)
        self.detail=ProgressText(panel,bg=PANEL_BG,fg=MUTED)
        self.detail.grid(row=2,column=0,sticky='ew')
        actions=tk.Frame(win,bg=APP_BG)
        actions.pack(fill='x',pady=(ui.GAP_CONTROL, 0))
        self.hide=DialogButton(actions,text=tr('Ausblenden'),command=self.dismiss)
        self.hide.pack(side='left')
        self.stop=DialogButton(actions,text=tr('Abbrechen'),command=self.abort)
        self.stop.pack(side='right',padx=ui.HALF_CONTROL)
        win.update_idletasks()
        ui.place_dialog(win, 'downloads')
        win.deiconify()
        self.app.preload_button.configure(text=tr('Modelldownloads …'))
        def work():
            store=Store(lambda m:self.events.put(('status',m)),self.cancel,lambda p:self.events.put(('progress',p)))
            store.approve_extra = lambda path, size: self.app.approve_extra_download(path, size, self.cancel)
            failures=[]
            detail_archives = None
            try:
                required = (self.app.runtime_key, *keys) if any(not k.startswith("assistant") for k in keys) else keys
                with store.queue_missing(required, approved):
                    if storage.UNIX_RUNTIME and any(not k.startswith('assistant') for k in keys):
                        self.events.put(('name',LABELS[self.app.runtime_key]))
                        store.runtime(self.app.runtime_key)
                        store.verify_compute(self.app.runtime_key)
                    for k in keys:
                        check(self.cancel)
                        if k.endswith('_custom'):
                            label=tr('Sprachmodell-Laufzeit')
                        else:
                            label = tr(LABELS[k.removesuffix('_cuda')])
                        self.events.put(('name',label))
                        try:
                            if k.startswith('assistant'):
                                prepare_assistant(store, k)
                            elif k == 'detailer':
                                detail_archives = store.ensure(k)
                            else:
                                store.ensure(k)
                        except (OSError,ValueError,RuntimeError) as exc:
                            failures.append(f'{label} · {exc}')
                    check(self.cancel)
                    if not storage.UNIX_RUNTIME and any(not k.startswith('assistant') for k in keys):
                        self.events.put(('name',LABELS[self.app.runtime_key]))
                        store.runtime(self.app.runtime_key)
                        if detail_archives is not None:
                            check(self.cancel)
                            self.events.put(('name', LABELS['detailer']))
                            store.detail_runtime(self.app.runtime_key, detail_archives)
            except Cancelled:
                pass
            except Exception as exc:
                failures.append(str(exc))
            finally:
                self.events.put(('done',failures))
        Thread(target=work,daemon=True).start()

    def abort(self):
        if self.active:
            self.cancel.set()
            self.stop.state(['disabled'])
            self.title.set_text(tr('Abbruch läuft …'))

    def dismiss(self):
        if self.active:
            self.window.withdraw()
        else:
            self.window.destroy()
            self.window=None
            self.app.preload_button.configure(text=tr('Modelle vorab laden …'))

    def tick(self):
        while self.active:
            try:kind,data=self.events.get_nowait()
            except Empty:return
            if kind=='done':
                self.active=False
                self.keys=()
                cancelled=self.cancel.is_set()
                self.stop.pack_forget()
                self.hide.configure(text=tr('Schließen'))
                msg=(tr('Einrichtung abgebrochen. Teil-Downloads bleiben erhalten.') if cancelled else
                     tr('Vorab-Laden mit Fehlern.') if data else tr('Einrichtung abgeschlossen.'))
                self.title.set_text(msg)
                self.detail.set_text('\n'.join(data))
                self.bar.set(0 if cancelled or data else 100)
                if self.window.state()=='withdrawn':
                    if data:self.open()
                    else:self.dismiss()
            elif not self.cancel.is_set():
                if kind=='name':
                    self.title.set_text(data)
                    self.detail.set_text('')
                    self.bar.set(None)
                elif kind=='status':
                    self.detail.set_text(data)
                    self.bar.set(None)
                else:self.bar.set(data)
