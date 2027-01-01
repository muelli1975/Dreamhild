"""Dreamhild – portable Windows front end."""
import ui_standard as ui
import windows_dpi
from dialog_buttons import DialogButton, dialog_style
import download_view
from language import ENGLISH, LANGUAGES, configure_language, lut_label, relabel_controls, tr
from contextlib import contextmanager
from math import ceil, gcd
from pathlib import Path
from technical_logs import TechnicalLog, prepare_technical_logs
import queue
from collections import deque
from generation_queue import QueueWindow, Series
import upscale_sizes as sizes
import image_export
from image_info import image_information
from seeds import MAX_SEED, MAX_VARIANTS, VARIANT_COUNTS, parse_seed, png_values, variation_seeds
import shutil
import sys
import threading
import tkinter as tk
from tkinter import font, ttk, filedialog
import app_dialogs as messagebox
import traceback
import uuid
from time import monotonic
from preload_models import amount, inspect_files, ModelDownloads, LABELS, IMAGE_GROUPS
from controls_help import controls_dialog
from PIL import Image, ImageTk
from preview import Comparison
from looks import catalog, export_variant
from look_controls import LookControls
from results import ResultImageCache, open_image, checkpoint_key, forge_checkpoint
from assistant_backend import AssistantRuntime, cuda_available
from prompt_assistant import PromptAssistant
from selection_menu import HeadingMenu, SelectionMenu
from fooocus_styles import StyleDialog
from model_hints import ModelHints
from generation_models import NEW_ROLES
from upscalers import GROUPS as UPSCALE_GROUPS
from dreamhild_workflows import GLASSES_MODELS, use_glasses, ORIGINAL_HIRES, METHOD_NAMES, Z_MODELS, DISTILLED, TURBO_BASE, SD15_HIRES, SD15_PIXEL, SD15_LATENT, WORK_SIZE, output_size, enlarges, output_scaler, LCM_BASE, LCM_METHODS, LCM_HIRES, LCM_REFINE_STEPS, ordinary_method
from prompt_snippets import CATALOG as SNIPPETS, insert_snippet
from preset_files import change_file, invalid_preset_field, load_files
from builtin_presets import (BUILTIN_PRESETS, BUILTIN_PROMPTS, custom_labels, preset_key,
                             reserved_name, saved_preset_key, selected_preset)
from prompting import EXAMPLES, NEGATIVE, POSITIVE
from engine import Engine
from storage import NVIDIA, AMD, CPU, COMPUTE_DEVICES, RUNTIMES, DEFAULT_COMPUTE, UNIX_RUNTIME, PLATFORM
from platform_runtime import supported_models, supported_upscalers
from embeddings import EmbeddingPicker, active as active_embeddings
from storage import VERSION, ROOT, RES, CAT, Store, Cancelled, check, exclusive, runtime_ready, available_path, load_json, write_json
from dreamhild_workflows import SIGNATURE, ULTIMATE, BASE_METHODS, DETAIL_MODELS, LATENT, LATENT_METHODS, LATENT_TWO_PASS, TURBO, sizes_for, methods_for, method_groups, MODELS, UPSCALERS, PROCEDURES, base_graph, output_graph, target_size, hires_size, HIRES_SIZES, uses_upscaler

MIN_WINDOW_WIDTH = 950
SERIES_PREVIEW_SECONDS = 2.0
EVENT_DRAIN_SECONDS = 0.015
from theme import (fit_result_name, checkbox, APP_BG as BG, PANEL_BG as PANEL, SECONDARY_BG, BORDER, TEXT, MUTED,
                   GOLD, GOLD_LIGHT, HOVER_BG, DISABLED, apply_theme, bind_editor_focus, prompt_editor, attach_tooltip, set_control_state)
from titlebar import install_tk_titlebars, set_program_icon
from progress_track import ProgressTrack
from output_names import result_group, variant_pattern
# Presets store just the pixel dimensions. Ratios belong to the display label.
def size_label(width, height):
    divisor = gcd(width, height)
    ratio = (width // divisor, height // divisor)
    familiar = {(19,13): '~3:2', (13,19): '~2:3', (9,7): '~5:4', (7,9): '~4:5',
                (7,4): '~16:9', (4,7): '~9:16', (30,17): '~16:9', (17,30): '~9:16',
                (79,53): '~3:2', (53,79): '~2:3', (43,24): '~16:9', (24,43): '~9:16',
                (52,29): '~16:9', (29,52): '~9:16', (75,56): '~4:3', (56,75): '~3:4',
                (74,55): '~4:3', (55,74): '~3:4', (85,48): '~16:9', (48,85): '~9:16',
                (12,5): '2.40:1', (5,12): '1:2.40', (7,3): '21:9', (3,7): '9:21'}
    label = familiar.get(ratio, f'{ratio[0]}:{ratio[1]}')
    return f'{width} × {height} ({label})'


SIZE_LABELS = {f'{w} × {h}': size_label(w, h) for key in MODELS for w, h in sizes_for(key)}

def identity(labels, value):
    return next(k for k,v in labels.items() if v==value)

OUTPUT_KEYS = ('detail', 'feet', 'method', 'height', 'side_pixels', 'up', 'final_up', 'hires_up')


def info_symbol(size, color):
    """Render the two circles and rounded stem in our fixed SVG for Tk 8.6."""
    from xml.etree import ElementTree
    from PIL import ImageDraw

    svg = ElementTree.parse(RES / 'assets/info.svg').getroot()
    ring, dot, stem = svg
    factor = 8 * size / float(svg.get('width'))
    mask = Image.new('L', (size * 8, size * 8))
    draw = ImageDraw.Draw(mask)

    def coordinates(node, *names):
        return [float(node.attrib[name]) * factor for name in names]

    for circle in (ring, dot):
        x, y, radius = coordinates(circle, 'cx', 'cy', 'r')
        stroke = float(circle.get('stroke-width', 0)) * factor
        radius += stroke / 2
        bounds = (round(x-radius), round(y-radius), round(x+radius)-1, round(y+radius)-1)
        if stroke:
            draw.ellipse(bounds, outline=255, width=round(stroke))
        else:
            draw.ellipse(bounds, fill=255)
    x, y, width, height, radius = coordinates(stem, 'x', 'y', 'width', 'height', 'rx')
    draw.rounded_rectangle((round(x), round(y), round(x+width)-1, round(y+height)-1), radius, fill=255)
    image = Image.new('RGBA', (size, size), color)
    image.putalpha(mask.resize(image.size, Image.Resampling.LANCZOS))
    return image


def upscaler_roles(settings):
    # Older resize-only presets stored their visible output scaler in "up".
    if settings and settings.get('method') == PROCEDURES[1] and 'up' in settings and 'hires_up' not in settings:
        return dict(settings, hires_up=UPSCALERS['ultra'], final_up=settings['up'])
    # Released 1.0 saved the output choice twice for these latent methods.
    # Preserve the separate Hires choice in memory without changing the file.
    if (settings and settings.get('method') in (LATENT, LATENT_TWO_PASS, TURBO)
            and 'hires_up' in settings and 'final_up' in settings
            and settings.get('up') == settings['final_up']):
        normalized = settings.copy()
        normalized['up'] = normalized.pop('hires_up')
        return normalized
    return settings


def processing_settings(settings):
    saved = settings.get('processing_by_compute')
    if not isinstance(saved, dict):
        return {}
    return {group: {k: options[k] for k in OUTPUT_KEYS if isinstance(options.get(k), bool if k in ('detail','feet') else str)}
            for group, options in saved.items() if group in ('gpu', CPU) and isinstance(options, dict)}


class ResultCombobox(ttk.Combobox):
    """Keep the native list and selected index independent of the visible caption."""
    def __init__(self, parent):
        super().__init__(parent, state='disabled', width=6, postcommand=self.prepare_native_selection)
        self.selected = -1
        self.title = ''
        self.text_font = font.Font(root=self, font=self.cget('font'))
        self.inset = self.winfo_reqwidth() - 6 * self.text_font.measure('0')
        self.bind('<Configure>', self.fit_caption)
        self.bind('<<ComboboxSelected>>', self.capture_selection)
        # Native wheel scrolling and the popdown look up the current full value.
        for event in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            self.bind(event, self.prepare_native_selection)

    def prepare_native_selection(self, _event=None):
        if self.selected >= 0 and self.get() != self.title:
            super().current(self.selected)
            self.after_idle(self.fit_caption)

    def capture_selection(self, _event=None):
        self.selected = super().current()
        self.title = self.get()
        self.fit_caption()

    def current(self, newindex=None):
        if newindex is None:
            return self.selected
        super().current(newindex)
        self.capture_selection()

    def set(self, value):
        super().set(value)
        self.capture_selection()

    def fit_caption(self, _event=None):
        text = fit_result_name(self.title, self.text_font.measure, self.winfo_width() - self.inset)
        if self.get() != text:
            super().set(text)
        self.xview_moveto(0)


class App:
    def __init__(self, win):
        self.win=win
        windows_dpi.sync_dpi(win)
        self.px = px = windows_dpi.pixels(win)
        ui.install(win, starts=("Append.Input.TButton",))
        self.settings=load_json(ROOT/'settings.json',{})
        if not isinstance(self.settings,dict):
            self.settings={}
        if not isinstance(self.settings.get('last'),dict):
            self.settings['last']={}
        self.language = configure_language(self.settings.get('language'))
        selected = self.settings.get('compute')
        self.active_compute = selected if isinstance(selected,str) and selected in COMPUTE_DEVICES else DEFAULT_COMPUTE
        self.available_models = supported_models(MODELS, PLATFORM)
        self.available_upscalers = supported_upscalers(UPSCALERS, PLATFORM, self.active_compute)
        self.compute = tk.StringVar(win,value=self.active_compute)
        self.processing_group = CPU if self.active_compute == CPU else 'gpu'
        self.runtime_key = RUNTIMES[self.active_compute]
        self.amd_verified = False
        self.native_verified = False
        self.engine=Engine(self.active_compute)
        self.events=queue.Queue()
        self.preview_after=0.0
        self.pending_preview=None
        self.follow_latest=True
        self.job_source=None
        self.cancel=threading.Event()
        self.busy=False
        self.series = None
        self.waiting = deque()
        self.queue_paused = False
        self.queue_window = None
        self.finished_jobs = self.finished_images = 0
        self.paused_at = None
        self.closing=False
        self.restart_requested = False
        self.job_keys=()
        self.preloader=ModelDownloads(self)
        self.assistant=None
        self.assistant_runtime = AssistantRuntime()
        self.has_cuda = cuda_available()
        self.assistant_device = ('NVIDIA (CUDA)' if self.has_cuda and
                                 self.settings.get('assistant_device') != 'CPU' else 'CPU')
        self.assistant_device_label = tk.StringVar(win,value=self.assistant_device)
        self.gguf_path = self.settings.get('assistant_gguf','')
        self.system_prompt_path = self.settings.get('assistant_system_prompt', '')
        self.use_system_prompt = bool(self.system_prompt_path and self.settings.get('use_system_prompt'))
        self.assistant_model = self.settings.get('assistant_model','qwen')
        if self.assistant_model not in ('qwen', 'gemma') and not (self.assistant_model == 'custom' and self.gguf_path):
            self.assistant_model = 'qwen'
        self.controls_help=None
        self.started_at=None
        self.base=None
        self.variant=None
        self.last_seed=None
        self.results = []
        self.result_sizes = []
        self.result_images = ResultImageCache()
        self.preview_selection = None
        self.reference_index = self.reference_image = None
        self.stop_after=threading.Event()
        self.variant_count=1
        self.count=tk.StringVar(win,value='1')
        self.base_image = self.variant_image = None
        self.after_work = None
        self.play_on_finish = False
        self.win.title(f'Dreamhild – {VERSION}')
        width = min(px(1280), win.winfo_screenwidth() - px(40))
        height = min(px(860), win.winfo_screenheight() - px(95))
        self.win.geometry(f'{width}x{height}')
        self.win.minsize(min(px(MIN_WINDOW_WIDTH), width), min(px(480), height))
        self.win.configure(bg=BG)
        if sys.platform=='win32': self.win.iconbitmap(default=str(RES/'assets/dreamhild.ico'))
        elif win.tk.call('tk', 'windowingsystem') == 'x11':
            with Image.open(RES/'assets/dreamhild.ico') as source:
                self._program_icon = ImageTk.PhotoImage(source, master=win)
            win.iconphoto(True, self._program_icon)
        apply_theme(win)
        # Define the F1 action style before the main form is drawn. Defining
        # it on first use otherwise invalidates every mapped ttk widget.
        dialog_style(win, None)
        windows_dpi.scale_controls(win)
        ui.field_metrics(win, input_menus=True)
        install_tk_titlebars(win)
        self.status=tk.StringVar(value=tr('Bereit'))
        self.summary=tk.StringVar()
        self.footer_status = tk.StringVar(win, value=self.status.get())
        self.status.trace_add('write', self.update_footer)
        self.caption=tk.StringVar()
        self.prompt_model = 'jug'
        self.model=tk.StringVar(value=MODELS[self.prompt_model])
        self.format=tk.StringVar(value='1216 × 832')
        self.size_explicit=False
        self.method=tk.StringVar(value=PROCEDURES[0])
        self.height=tk.StringVar(value=sizes.UHD)
        self.side_pixels=tk.StringVar(value='2160')
        self.up=tk.StringVar(value=UPSCALERS['ultra'])
        self.detail=tk.BooleanVar(value=False)
        self.feet=tk.BooleanVar(value=False)
        self.glasses=tk.BooleanVar(value=False)
        self.final_up=tk.StringVar(value=UPSCALERS['ultra'])
        self.seed=tk.StringVar()
        self.profile=tk.StringVar(value='Modellvorgabe')
        self.output=Path(self.settings.get('output',str(ROOT/'output')))
        self.presets = load_files(ROOT/'presets')
        self.prompt_presets = {name: pair for name, pair in load_files(ROOT/'prompts').items()
                               if all(isinstance(pair.get(field, ''), str) for field in ('prompt', 'negative'))}
        active=saved_preset_key(self.settings.get('preset_selection'), self.presets)
        if active is not None:
            self.profile.set(active)
        self.prompt_tab = tk.StringVar(value='Positiv')
        self.controls = []
        self.destination = tk.StringVar(value=str(self.output))
        win.bind('<Control-Key-0>', lambda _: self.fit_view())
        win.bind('<Control-Key-1>', lambda _: self.canvas.set_zoom(True))
        win.bind('<Escape>', self.escape_pressed)
        win.bind('<Prior>', lambda event: self.browse(event,-1))
        win.bind('<Next>', lambda event: self.browse(event,1))
        win.bind('<F1>', lambda _: self.help())
        compact = min(win.maxsize()[1], win.winfo_screenheight()) < px(860)
        header = tk.Frame(win, bg=BG, padx=self.px(ui.INSET), pady=2 if compact else 4)
        header.pack(fill='x')
        header.columnconfigure(1, weight=1)
        brand = tk.Frame(header, bg=BG)
        brand.grid(row=0, column=0, sticky='w')
        title = tk.Label(brand, text='Dreamhild', bg=BG, fg=GOLD_LIGHT,
                         font=ui.heading_font(win), pady=0)
        title.grid(row=0, column=0, sticky='w')
        self.subtitle = tk.Label(brand, text=tr('Bildgenerierung'), bg=BG, fg=MUTED,
                                 font=ui.heading_font(win, subtitle=True), pady=0)
        self.subtitle.grid(row=0, column=1, sticky='w', padx=(px(ui.INSET), 0), pady=(px(ui.GAP_CONTROL), 0))
        # RestoRenate header sizing is local to these three menu buttons.
        ttk.Style(win).configure('Header.TMenubutton', padding=(px(9), px(5)))
        self.profilebox=ttk.Menubutton(header,text='Presets',style='Header.TMenubutton')
        self.profilebox.grid(row=0,column=3,padx=(0, self.px(ui.GAP_CONTROL)))
        options=dict(tearoff=False,background=SECONDARY_BG,foreground=TEXT,
                     activebackground=HOVER_BG,activeforeground=TEXT,disabledforeground=DISABLED)
        self.compute_button=ttk.Menubutton(header,style='Header.TMenubutton')
        self.compute_button.grid(row=0,column=2,padx=(0, self.px(ui.GAP_CONTROL)))
        self.compute_menu=tk.Menu(self.compute_button,**options)
        for key in COMPUTE_DEVICES:
            self.compute_menu.add_radiobutton(variable=self.compute,value=key,command=self.choose_compute)
        self.compute_button.configure(menu=self.compute_menu)
        self.update_compute_label()
        self.controls.append((self.compute_button,'normal'))
        grouped_options=dict(options,disabledforeground=GOLD)
        self.profile_menu=SelectionMenu(self.profilebox,self.profile,postcommand=self.update_reset_entry,**options)
        self.profilebox.configure(menu=self.profile_menu)
        self.delete_menu=tk.Menu(self.profile_menu,**options)
        self.controls.append((self.profilebox,'normal'))

        def button(parent, text, callback, *, primary=False, lock=True):
            control = ttk.Button(parent, text=text, command=callback, width=-1,
                                 style='Input.Primary.TButton' if primary else 'Input.TButton')
            if lock:
                self.controls.append((control, 'normal'))
            return control

        self.language_button = ttk.Menubutton(header, text=LANGUAGES[self.language], style='Header.TMenubutton')
        language_menu = tk.Menu(self.language_button, **options)
        for code, name in LANGUAGES.items():
            language_menu.add_command(label=name, command=lambda code=code: self.change_language(code))
        self.language_button.configure(menu=language_menu)
        ui.field_width(self.language_button, 96, LANGUAGES.values())
        ui.language_ticks(self.language_button, language_menu, tuple(LANGUAGES.values()))
        self.language_button.grid(row=0, column=4, padx=(0, self.px(ui.GAP_CONTROL)))

        # Reserve both languages and the longest device label, including restart.
        # Only a width change may move the description to the second row.
        def fit_heading(event):
            subtitle = self.subtitle
            subtitle_font = font.Font(root=header, font=subtitle.cget('font'))
            device = self.compute_button
            style = device.cget('style') or 'TMenubutton'
            face = font.Font(root=header, font=ttk.Style(header).lookup(style, 'font') or 'TkDefaultFont')
            device_width = device.winfo_reqwidth() + max(
                0, face.measure('Berechnung · AMD (ROCm) · experimentell ↻')
                - face.measure(str(device.cget('text'))))
            label = 'Bildgenerierung'
            description = max(subtitle_font.measure(s) for s in (label, ENGLISH[label]))
            required = (2 * int(header.cget('padx')) + title.winfo_reqwidth()
                        + px(24) + description + 4 + device_width + self.profilebox.winfo_reqwidth()
                        + self.language_button.winfo_reqwidth() + 3 * self.px(ui.GAP_CONTROL))
            stacked = event.width < required
            if stacked != bool(int(subtitle.grid_info()['row'])):
                subtitle.grid_configure(row=int(stacked), column=0 if stacked else 1,
                                        padx=(0 if stacked else px(ui.INSET), 0),
                                        pady=(0 if stacked else px(ui.GAP_CONTROL), 0))

        header.bind('<Configure>', fit_heading, add='+')
        self.controls.append((self.language_button, 'normal'))
        footer = tk.Frame(win, bg=PANEL, padx=self.px(ui.INSET), pady=self.px(ui.HALF_CONTROL) if compact else self.px(ui.GAP_CONTROL))
        footer_padding = (self.px(ui.HALF_CONTROL),) * 2 if compact else (self.px(ui.GAP_CONTROL),) * 2
        footer.pack(side='bottom', fill='x', padx=self.px(ui.INSET), pady=footer_padding)
        footer.columnconfigure(1, weight=1)
        footer.columnconfigure(0, minsize=px(112) + self.px(ui.GAP_CONTROL))
        footer.rowconfigure(0, minsize=px(28))
        button(footer, tr('F1 · Bedienhilfe'), self.help, lock=False).grid(
            row=0, column=0, padx=(0, self.px(ui.GAP_CONTROL)), sticky='nsew')
        tk.Label(footer, textvariable=self.footer_status, bg=PANEL, fg=TEXT, anchor='w', width=1).grid(row=0, column=1, sticky='ew')
        self.elapsed=tk.StringVar()
        tk.Label(footer,textvariable=self.elapsed,bg=PANEL,fg=MUTED,anchor='e').grid(row=0,column=2,sticky='e')
        self.progress = ProgressTrack(footer, PANEL, GOLD, BORDER)
        self.progress.grid(row=1,column=0,columnspan=3,sticky='ew',pady=(self.px(ui.GAP_LABEL), 0))

        body_padding, panel_gap, preview_padding = self.px(ui.INSET), self.px(ui.GAP_SECTION), self.px(ui.INSET)
        body = tk.Frame(win, bg=BG, padx=body_padding)
        body.pack(fill='both', expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        sidebar = tk.Frame(body, bg=PANEL, padx=self.px(ui.INSET), pady=self.px(ui.HALF_CONTROL) if compact else self.px(ui.GAP_CONTROL))
        sidebar.grid(row=0,column=0,sticky='ns',padx=(0,panel_gap))
        sidebar.rowconfigure(1, weight=1)
        for row in (0, 2):
            tk.Frame(sidebar, bg=BORDER, height=1, bd=0).grid(
                row=row, column=0, columnspan=2, sticky='ew')
        sidebar.columnconfigure(0, weight=1)
        scroll = tk.Canvas(sidebar, highlightthickness=0, background=PANEL, width=px(330), height=px(150))
        scroll.grid(row=1,column=0,sticky='nsew')
        bar = ttk.Scrollbar(sidebar, orient='vertical', command=scroll.yview)
        # Keep the preview width fixed when the scaling fields trigger scrolling.
        sidebar.columnconfigure(1, minsize=bar.winfo_reqwidth())
        scroll.configure(yscrollcommand=bar.set)
        form = tk.Frame(scroll,bg=PANEL)
        field_font = font.Font(root=win, font=ttk.Style(win).lookup('TCombobox','font'))
        # Reserve the widest label even when the scaling rows are hidden. A positive
        # ttk width clips the text itself, even if grid stretches the button.
        menu_font = font.Font(root=win, font=ttk.Style(win).lookup('Input.TMenubutton', 'font'))
        label_font = font.nametofont('TkDefaultFont')
        label_width = max(label_font.measure(v) for v in ('Varianten pro Bild', 'Variations per image', 'Ausgabe-Upscaler', 'Output upscaler')) + 8
        menu_width = max(menu_font.measure(v) for v in MODELS.values()) + px(32)
        scaler_width = max(menu_font.measure(v) for v in UPSCALERS.values()) + px(32)
        form.columnconfigure(0, weight=1, minsize=max(px(350), menu_width, label_width + scaler_width))
        form.rowconfigure(3,weight=1)
        window = scroll.create_window(0,0,window=form,anchor='nw')

        sidebar_min = 0

        def fit_sidebar(_=None):
            width, height = form.winfo_reqwidth(), form.winfo_reqheight()
            available = scroll.winfo_height()
            needs_scroll = height > available
            # Keep both columns within the same panel width. When the bar is
            # hidden, the fields can use its column up to the stop button.
            sidebar.columnconfigure(0, minsize=max(sidebar_min, width))
            scroll.grid_configure(columnspan=1 if needs_scroll else 2)
            content_width = scroll.winfo_width()
            content_height = max(height, available)
            scroll.configure(scrollregion=(0, 0, content_width, content_height))
            # Zero lets Tk track the form's natural height during overflow.
            # A fixed height would suppress Configure on later content changes
            # (for example a model with fewer options at 150 percent).
            scroll.itemconfigure(window, width=content_width, height=0 if needs_scroll else available)
            if needs_scroll:
                bar.grid(row=1,column=1,sticky='ns')
            else:
                bar.grid_remove()
                scroll.yview_moveto(0)
        self.fit_sidebar = fit_sidebar
        form.bind('<Configure>',fit_sidebar)
        scroll.bind('<Configure>',fit_sidebar)

        def scroll_sidebar(event):
            if str(event.widget).startswith(str(form)) and bar.winfo_ismapped() and event.widget.winfo_class() != 'Text':
                scroll.yview_scroll(-1 if event.num == 4 or event.delta > 0 else 1, 'units')
        win.bind('<MouseWheel>', scroll_sidebar, add='+')
        if win.tk.call("tk", "windowingsystem") == "x11":
            for seq in ("<Button-4>", "<Button-5>"):
                win.bind(seq, lambda e: scroll_sidebar(e) if isinstance(e.widget, ttk.Spinbox) else None, add="+")

        def reveal_focus(event):
            widget = event.widget
            if not str(widget).startswith(str(form) + '.') or not bar.winfo_ismapped():
                return
            # Tk notifies parent frames too. Only reveal the actual focus
            # target so a fully visible field stays still during activation.
            if str(widget) != str(win.tk.call('focus', '-displayof', win._w)):
                return
            y = widget.winfo_rooty() - scroll.winfo_rooty()
            end = y + widget.winfo_height() - scroll.winfo_height()
            if y < 0 or end > 0:
                scroll.yview_moveto(scroll.yview()[0] + (y if y < 0 else end) / max(1, form.winfo_height()))
        win.bind('<FocusIn>', reveal_focus, add='+')

        def label(parent, text, bold=False, *, muted=False):
            return tk.Label(parent, text=text, bg=PANEL, fg=MUTED if muted else TEXT,
                            font=('Segoe UI',10,'bold') if bold else 'TkDefaultFont', anchor='w')

        def choices(parent, variable, values, width=12):
            widget = ttk.Combobox(parent,textvariable=variable,values=values,state='readonly',width=width)
            self.controls.append((widget,'readonly'))
            return widget

        head = ttk.Frame(form)
        head.grid(row=0,column=0,sticky='ew',pady=(0, self.px(ui.GAP_LABEL)))
        label(head,tr('Modell'),True).pack(side='left')
        self.preload_button=button(head,tr('Modelle vorab laden …'),self.downloads,lock=False)
        self.preload_button.pack(side='right')
        self.defaults_button=button(head,tr('Auf Modellvorgabe zurücksetzen'),self.reset_model)
        self.defaults_button.pack(side='right',padx=(self.px(ui.GAP_CONTROL), self.px(ui.GAP_CONTROL)))
        attach_tooltip(self.defaults_button,lambda:tr(
            'Ersetzt beide Promptfelder und setzt Grundgröße, Variantenanzahl und Seed zurück.\nAuch Verfahren, Upscaler und Zielgröße werden zurückgesetzt.'))
        model_area=ttk.Frame(form)
        model_area.grid(row=1,column=0,sticky='ew')
        model_area.columnconfigure(0,weight=1)
        self.embeddings=EmbeddingPicker(model_area,self)
        self.glasses_row=tk.Frame(model_area,bg=PANEL)
        self.glasses_row.grid(row=1,column=1,sticky='e',pady=(self.px(ui.GAP_LABEL), 0),padx=(self.px(ui.GAP_CONTROL), 0))
        self.glasses_check=checkbox(self.glasses_row,tr('3D-Brille'),self.glasses)
        self.glasses_check.pack()
        self.glasses_hint=ModelHints(self.glasses_row,lambda:'glasses',lambda:self.language,
                                     lambda _:tr('Lädt die LoRA „3D Glasses“ mit Stärke 1,0 und ergänzt beim Generieren das Auslösewort 3dglasses. Der Prompt im Eingabefeld bleibt unverändert.'))
        self.modelbox = ttk.Menubutton(model_area,textvariable=self.model,style='Input.TMenubutton')
        self.controls.append((self.modelbox,'normal'))
        self.model_menu = SelectionMenu(self.modelbox,self.model,**grouped_options)
        self.modelbox.configure(menu=self.model_menu)
        for group,keys in IMAGE_GROUPS:
            keys = tuple(k for k in keys if k in self.available_models)
            if not keys: continue
            self.model_menu.add_heading(group)
            for key in keys:
                name=MODELS[key]
                self.model_menu.add_choice(name,name,self.change_model,menu=self.model_menu)
        self.model_menu.update_marks()
        self.modelbox.grid(row=0,column=0,columnspan=2,sticky='ew')
        self.model_hints = ModelHints(self.modelbox, self.model.get, lambda: self.language)
        self.model_hints.bind_menu(self.model_menu)
        prompt_head = ttk.Frame(form)
        prompt_head.grid(row=2,column=0,sticky='ew',pady=(self.px(ui.GAP_CONTROL), self.px(ui.GAP_LABEL)))
        prompt_head.columnconfigure(2,weight=1)
        self.prompt_tabs = {}
        for column,tab in enumerate(('Positiv','Negativ'),1):
            self.prompt_tabs[tab] = opt = ttk.Radiobutton(prompt_head,text=tr(tab),variable=self.prompt_tab,value=tab,
                            style='Mode.TRadiobutton',command=self.switch_prompt)
            opt.grid(row=0,column=column,sticky='w',padx=(0,2))
        self.prompts_button=ttk.Menubutton(prompt_head,text='Prompt',style='Prompt.Input.TMenubutton')
        self.prompts_menu=tk.Menu(self.prompts_button,postcommand=self.update_prompt_menu,**options)
        self.snippets_menu=tk.Menu(self.prompts_menu,**options)
        self.snippet_groups = {}
        for family in SNIPPETS:
            group = HeadingMenu(self.snippets_menu, **grouped_options)
            self.snippets_menu.add_cascade(label=tr(family), menu=group)
            self.snippet_groups[family] = group
        self.medium_menu = tk.Menu(self.snippet_groups['Allgemein'], **options)
        self.examples_menu=tk.Menu(self.prompts_menu,**options)
        self.delete_prompt_menu=tk.Menu(self.prompts_menu,**options)
        self.prompts_button.configure(menu=self.prompts_menu)
        if sys.platform == 'win32':
            for trigger in ('<Button-1>', '<space>', '<<Invoke>>'):
                self.prompts_button.bind(trigger, self._fit_prompt_menu, add='+')
        self.fill_profile_menu()
        self.prompts_button.grid(row=0,column=0,padx=(0, self.px(ui.GAP_LABEL)),sticky='w')
        button(prompt_head,tr('Prompt-Assistenz …'),self.open_assistant,lock=False).grid(row=0,column=3,padx=(0, self.px(ui.GAP_LABEL)))
        editor = ttk.Frame(form)
        editor.grid(row=3,column=0,sticky='nsew')
        editor.rowconfigure(0,weight=1)
        editor.columnconfigure(0,weight=1)
        self.prompt = prompt_editor(editor, height=2, width=32)
        self.negative = prompt_editor(editor, height=2, width=32)
        self.switch_prompt()

        base_fields = ttk.Frame(form)
        base_fields.grid(row=4,column=0,sticky='ew',pady=(self.px(ui.GAP_CONTROL), 0))
        # Give simple settings the same label column in both sections.
        base_fields.columnconfigure(0, minsize=label_width)
        base_fields.columnconfigure(1, weight=1)
        label(base_fields,tr('Grundgröße')).grid(row=0,column=0,sticky='w')
        labels = tuple(SIZE_LABELS.values())
        size_width = ceil(max(field_font.measure(label) for label in labels) / field_font.measure('0')) + 1
        self.formatbox = choices(base_fields,None,labels,size_width)
        self.formatbox.bind('<<ComboboxSelected>>',self.select_size)
        self.formatbox.grid(row=0,column=1,sticky='w')
        counts=ttk.Frame(base_fields)
        counts.grid(row=1,column=1,sticky='w',pady=(self.px(ui.GAP_LABEL), 0))
        label(base_fields,tr('Varianten pro Bild')).grid(row=1,column=0,sticky='w',pady=(self.px(ui.GAP_LABEL), 0))
        validate=win.register(lambda text:not text or text in VARIANT_COUNTS)
        self.countbox=ttk.Spinbox(counts,from_=1,to=MAX_VARIANTS,textvariable=self.count,width=4,
                                  validate='key',validatecommand=(validate,'%P'))
        ui.field_width(self.countbox, 64, ("100",))
        self.countbox.pack(side='left')
        label(counts,'1–100',muted=True).pack(side='left',padx=(self.px(ui.GAP_CONTROL), 0))
        self.countbox.bind('<FocusOut>',self.finish_count)
        self.countbox.bind('<Return>',self.finish_count)
        seed_fields=ttk.Frame(base_fields)
        seed_fields.grid(row=2,column=1,sticky='ew',pady=(self.px(ui.GAP_LABEL), 0))
        label(base_fields,'Seed').grid(row=2,column=0,sticky='w',pady=(self.px(ui.GAP_LABEL), 0))
        entry=ttk.Entry(seed_fields,textvariable=self.seed,width=1,style='Seed.TEntry')
        ui.field_width(entry, 168, ("18446744073709551615",))
        entry.pack(side='left',fill='x',expand=True,padx=(0, self.px(ui.GAP_LABEL)))
        attach_tooltip(entry,lambda:tr('Leer lassen für zufällige Seeds. Bei festem Seed zählt jede Variante um eins weiter.'))
        self.clear_seed=button(seed_fields,tr('Leeren'),lambda:self.seed.set(''),lock=False)
        self.clear_seed.pack(side='right')
        self.seed_button=button(base_fields,tr('Letzten übernehmen'),self.reuse_seed,lock=False)
        self.seed_button.grid(row=3,column=1,sticky='w',pady=(self.px(ui.GAP_LABEL), 0))

        ttk.Separator(form).grid(row=5,column=0,sticky='ew',pady=(self.px(ui.GAP_CONTROL), self.px(ui.GAP_LABEL)))
        label(form,tr('Ausgabe'),True).grid(row=6,column=0,sticky='w',pady=(0, self.px(ui.GAP_LABEL)))
        method_row = ttk.Frame(form)
        method_row.grid(row=7, column=0, sticky='ew')
        method_row.columnconfigure(0, minsize=label_width)
        label(method_row,tr('Verfahren')).grid(row=0,column=0,sticky='w')
        self.method_display = tk.StringVar(value=tr(METHOD_NAMES[self.method.get()]))
        self.method.trace_add('write', self.update_method_display)
        self.methodbox = ttk.Menubutton(method_row,textvariable=self.method_display,style='Target.TCombobox')
        self.controls.append((self.methodbox,'normal'))
        # Match the target-size field and reserve the widest method at the active font/DPI.
        probe = ttk.Menubutton(method_row,style=self.methodbox.cget('style'))
        method_width = 0
        for name in METHOD_NAMES.values():
            probe.configure(text=tr(name))
            method_width = max(method_width,probe.winfo_reqwidth())
        probe.destroy()
        method_row.columnconfigure(1,weight=1,minsize=method_width)
        self.method_menu = SelectionMenu(self.methodbox,self.method,**grouped_options)
        self.methodbox.configure(menu=self.method_menu)
        self.methodbox.grid(row=0,column=1,sticky='ew')
        self.method_hints = ModelHints(self.methodbox,self.method.get,lambda:self.language,self.method_hint)
        self.method_hints.bind_menu(self.method_menu)
        self.detail_check = checkbox(method_row,tr('Gesichter und Hände verfeinern'),self.detail)
        self.detail_check.grid(row=1,column=1,sticky='w',pady=(self.px(ui.GAP_LABEL), 0))
        self.feet_check = checkbox(method_row,tr('Füße verfeinern'),self.feet)
        self.feet_check.grid(row=2,column=1,sticky='w',pady=(self.px(ui.GAP_LABEL), 0))
        self.controls.extend(((self.detail_check,'normal'), (self.feet_check,'normal')))
        self.detail_hint = ModelHints(self.detail_check, lambda:'detail', lambda:self.language, self.detail_tooltip)
        self.feet_hint = ModelHints(self.feet_check, lambda:'feet', lambda:self.language, self.detail_tooltip)
        self.scaling = scaling = ttk.Frame(form)
        scaling.grid(row=8,column=0,sticky='ew',pady=(self.px(ui.GAP_LABEL), 0))
        # The canvas fixes the form's actual height. Its requested height
        # can change later, after Tk has laid out the nested method rows.
        # Observe those rows even when neither the form nor canvas resizes.
        def section_changed(event):
            if event.widget.winfo_exists() and form.winfo_ismapped():
                fit_sidebar()

        for section in (method_row, scaling):
            for event in ('<Configure>', '<Map>', '<Unmap>'):
                section.bind(event, section_changed, add='+')
        scaling.columnconfigure(0,minsize=label_width)
        scaling.columnconfigure(1,weight=1,minsize=scaler_width)
        self.up_label = label(scaling,'Upscaler')
        self.up_label.grid(row=0,column=0,sticky='w')
        self.final_label = label(scaling,tr('Ausgabe-Upscaler'))
        self.final_label.grid(row=1,column=0,sticky='w')
        self.height_label_widget = label(scaling,tr('Zielgröße'))
        self.height_label_widget.grid(row=2,column=0,sticky='w',pady=(self.px(ui.GAP_LABEL), 0))
        self.inactive_output = tk.StringVar(self.win)

        def scaler_control(row, variable):
            box = ttk.Menubutton(scaling,textvariable=variable,style='Input.TMenubutton')
            self.controls.append((box,'normal'))
            menu=SelectionMenu(box,variable,**grouped_options)
            box.configure(menu=menu)
            hints=ModelHints(box,lambda:box.cget('text'),lambda:self.language)
            hints.bind_menu(menu)
            box.grid(row=row,column=1,sticky='ew')
            return box,menu,hints

        self.upbox,self.up_menu,self.up_hints=scaler_control(0,self.up)
        self.final_box,self.final_menu,self.final_hints=scaler_control(1,self.final_up)
        self.fill_upscale_menu()
        self.size_row = ttk.Frame(scaling)
        self.size_row.grid(row=2,column=1,sticky='ew',pady=(self.px(ui.GAP_LABEL), 0))
        self.size_row.columnconfigure(0,weight=1)
        self.size_button = ttk.Menubutton(self.size_row,style='Target.TCombobox')
        self.size_button.grid(row=0,column=0,sticky='ew')
        self.size_menu = SelectionMenu(self.size_button,self.height,**options)
        self.size_button.configure(menu=self.size_menu)
        self.size_hints = ModelHints(self.size_button,self.height.get,lambda:self.language,self.height_hint)
        self.size_hints.bind_menu(self.size_menu)
        self.side_entry = ttk.Entry(self.size_row,textvariable=self.side_pixels,width=6)
        self.side_entry.grid(row=0,column=1,sticky='ns',padx=(self.px(ui.GAP_CONTROL), 0))
        self.side_unit = ttk.Label(self.size_row,text='px')
        self.side_unit.grid(row=0,column=2,padx=(self.px(ui.GAP_LABEL), 0))
        self.controls.extend(((self.side_entry,'normal'),(self.size_button,'normal')))

        actions = ttk.Frame(sidebar)
        actions.grid(row=3,column=0,columnspan=2,sticky='ew',pady=(self.px(ui.GAP_LABEL), 0))
        actions.columnconfigure(0,weight=1)
        ttk.Label(actions,textvariable=self.summary,foreground=MUTED).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0, self.px(ui.GAP_LABEL)))
        self.start = button(actions,tr('Start'),self.start_clicked,primary=True,lock=False)
        ui.action(self.start, "start")
        self.start.grid(row=1,column=0,sticky='ew')
        self.soft_stop=button(actions,tr('Nach Bild pausieren'),self.stop_after_current,lock=False)
        self.soft_stop.grid(row=1,column=1,sticky='ew',padx=(self.px(ui.GAP_CONTROL), 0))
        self.soft_stop.state(['disabled'])
        self.append_feedback_timer = None
        self.append_button = button(actions,tr('Auftrag anhängen'),
                                    lambda: self.submit(self.single_upscale(), append=True),lock=False)
        self.append_button.configure(style='Append.Input.TButton')
        self.append_button.grid(row=2,column=0,sticky='ew',pady=(self.px(ui.GAP_LABEL), 0))
        self.append_button.state(['disabled'])
        self.queue_button = button(actions,tr('Warteschlange …'),self.open_queue,lock=False)
        self.queue_button.grid(row=2,column=1,sticky='ew',padx=(self.px(ui.GAP_CONTROL), 0),pady=(self.px(ui.GAP_LABEL), 0))
        right = tk.Frame(body,bg=PANEL,padx=preview_padding,pady=self.px(ui.GAP_CONTROL))
        right.grid(row=0,column=1,sticky='nsew')
        right.columnconfigure(0,weight=1)
        right.rowconfigure(1,weight=1)
        view_head = ttk.Frame(right)
        view_head.grid(row=0,column=0,sticky='ew',pady=(0, self.px(ui.GAP_LABEL)))
        view_labels = ttk.Frame(view_head)
        view_labels.grid(row=0,column=0,sticky='ew')
        self.view_title = label(view_labels,tr('Vorschau'),True)
        self.view_title.grid(row=0,column=0,sticky='w')
        self.reference_button = ttk.Menubutton(view_labels, style='Prompt.Input.TMenubutton')
        self.reference_choice = tk.StringVar(win)
        self.reference_menu = SelectionMenu(self.reference_button, self.reference_choice,
                                            postcommand=self.fill_reference_menu, **options)
        self.reference_button.configure(menu=self.reference_menu)
        # Reserve the complete field, including the native arrow, even before a series exists.
        reference_font = font.Font(root=win, font=ttk.Style(win).lookup('Prompt.Input.TMenubutton', 'font'))
        samples = ['Base', 'Vorschau', ENGLISH['Vorschau'], 'Einzelbild', ENGLISH['Einzelbild']]
        for name in {*METHOD_NAMES.values(), 'LUT', 'Variante'}:
            samples.extend(f'99999 · {text}' for text in (name, ENGLISH.get(name, name)))
        self.reference_button.configure(width=ceil(max(reference_font.measure(s) for s in samples)
                                                   / reference_font.measure('0')) + 1)
        view_labels.configure(width=self.reference_button.winfo_reqwidth(), height=self.reference_button.winfo_reqheight())
        view_labels.grid_propagate(False)
        view_labels.columnconfigure(0, weight=1)
        view_labels.rowconfigure(0, weight=1)
        self.reference_button.configure(width=0, text='0')
        self.reference_font = reference_font
        self.reference_inset = self.reference_button.winfo_reqwidth() - reference_font.measure('0')
        self.reference_title = 'Base'
        self.reference_button.bind('<Configure>', self.fit_reference_title)
        attach_tooltip(self.reference_button, lambda: self.reference_title
                       if self.reference_button.cget('text') != self.reference_title else tr('Linkes Vergleichsbild auswählen.'),
                       wrap_to_screen=True)
        view_head.columnconfigure(0,weight=1)
        image_actions = ttk.Frame(view_head)
        image_actions.grid(row=0,column=1,sticky='e')
        self.compare_title = label(image_actions, '', muted=True)
        self.compare_title.configure(anchor='e')
        self.compare_title.grid(row=0, column=0, sticky='e', padx=(0, self.px(ui.GAP_CONTROL)))
        caption_font = font.nametofont('TkDefaultFont', root=win)
        captions = ('Base', 'Variante', ENGLISH['Variante'], 'LUT-Vorschau', ENGLISH['LUT-Vorschau'])
        caption_width = max(caption_font.measure(text) for text in captions) + self.compare_title.winfo_reqwidth() + self.px(ui.GAP_CONTROL)
        image_actions.columnconfigure(0, minsize=caption_width)
        self.open_image_button=button(image_actions,tr('Bild öffnen …'),self.open_base)
        self.open_image_button.grid(row=0,column=1)
        self.png_settings_button=button(image_actions,tr('Einstellungen aus PNG …'),self.import_png_settings,lock=False)
        self.png_settings_button.grid(row=0,column=2,padx=(self.px(ui.GAP_CONTROL), 0))
        attach_tooltip(self.png_settings_button,lambda:tr('Prompt, Seed, Modell und weitere gespeicherte Einstellungen zur Übernahme auswählen.'))
        self.export_button = button(view_head,tr('Kopie exportieren …'),self.export_copy,lock=False)
        self.export_button.grid(row=0,column=2,sticky='e',padx=(self.px(ui.GAP_CONTROL), 0))
        attach_tooltip(self.export_button,lambda:tr('Das ausgewählte gespeicherte Bild in voller Auflösung exportieren.'))
        def fit_image_actions(_event=None):
            required = view_labels.winfo_reqwidth() + image_actions.winfo_reqwidth() + self.export_button.winfo_reqwidth() + self.px(ui.GAP_CONTROL)
            compact = view_head.winfo_width() < required
            if int(image_actions.grid_info()['row']) != int(compact):
                image_actions.grid_configure(row=int(compact),column=0 if compact else 1,
                                             columnspan=3 if compact else 1,pady=(self.px(ui.GAP_LABEL) if compact else 0, 0))
        view_head.bind('<Configure>',fit_image_actions)
        image_actions.bind('<Configure>',fit_image_actions)
        view_labels.bind('<Configure>',fit_image_actions)
        self.canvas = Comparison(right,self.fit_view)
        self.canvas.grid(row=1,column=0,sticky='nsew')
        self.navigation = nav = ttk.Frame(right)
        nav.grid(row=2,column=0,sticky='ew',pady=(self.px(ui.GAP_LABEL), 0))
        nav.columnconfigure(3,weight=1)
        self.prev_button = button(nav,tr('Zurück'),lambda:self.move_result(-1),lock=False)
        self.prev_button.grid(row=0,column=0,padx=(0, self.px(ui.GAP_CONTROL)))
        self.next_button = button(nav,tr('Weiter'),lambda:self.move_result(1),lock=False)
        self.next_button.grid(row=0,column=1,padx=(0, self.px(ui.GAP_CONTROL)))
        self.apply = button(nav,tr('Variante berechnen'),lambda:self.submit(True),lock=False)
        # Reserve the longest localized caption, including five-digit output dimensions.
        button_font = font.Font(root=win, font=ttk.Style(win).lookup('Input.TButton', 'font'))
        dimension = str(sizes.MAX_SIDE)
        captions = ('Variante berechnen · {} × {}', 'Variante verkleinern · {} × {}', 'Variante vergrößern · {} × {}')
        text_width = max(button_font.measure(label.format(dimension, dimension))
                         for caption in captions for label in (caption, ENGLISH[caption]))
        self.apply.configure(width=-ceil(text_width / button_font.measure('0')))
        self.apply.grid(row=0,column=2,sticky='w')
        attach_tooltip(self.apply,self.variant_hint)
        tools = ttk.Frame(nav)
        tools.grid(row=0,column=3,sticky='ew',padx=(self.px(ui.GAP_CONTROL), 0))
        tools.columnconfigure(0,weight=1)
        self.history = ResultCombobox(tools)
        self.history.grid(row=0,column=0,sticky='ew')
        self.history.bind('<<ComboboxSelected>>',self.select_variant,add='+')
        attach_tooltip(self.history, lambda: self.history.title if self.history.get() != self.history.title else '',
                       wrap_to_screen=True)
        self.info_button = button(tools, '', self.show_image_information, lock=False)
        self.info_icons = tuple(ImageTk.PhotoImage(info_symbol(self.px(18), color), master=tools)
                                for color in (TEXT, DISABLED))
        self.info_button.configure(style='ResultInfo.Input.TButton',
                                   image=(self.info_icons[0], 'disabled', self.info_icons[1]))
        self.info_button.grid(row=0, column=1, sticky='ns', padx=(self.px(ui.GAP_CONTROL), 0))
        attach_tooltip(self.info_button,lambda:tr('Bildinformationen'))
        self.zoom_button = button(tools,'100 %',lambda:self.canvas.set_zoom(True),lock=False)
        self.zoom_button.grid(row=0,column=2,sticky='ns',padx=(self.px(ui.GAP_CONTROL), 0))
        self.fit_button = button(tools,tr('Einpassen'),self.fit_view,lock=False)
        self.fit_button.grid(row=0,column=3,sticky='ns',padx=(self.px(ui.GAP_CONTROL), 0))
        def browsing_width():
            return sum(w.winfo_reqwidth() for w in (self.prev_button,self.next_button,self.apply)) + 2 * self.px(ui.GAP_CONTROL)

        def fit_navigation(_event=None):
            if self.closing:
                return
            compact = nav.winfo_width() < browsing_width() + self.px(ui.GAP_CONTROL) + tools.winfo_reqwidth()
            if tools.grid_info()['row'] != int(compact):
                tools.grid_configure(row=int(compact),column=0 if compact else 3,
                                     columnspan=4 if compact else 1,sticky='ew',
                                     padx=(0 if compact else self.px(ui.GAP_CONTROL), 0),pady=(self.px(ui.GAP_LABEL) if compact else 0, 0))

        nav.bind('<Configure>',fit_navigation)
        self.fit_navigation = fit_navigation
        self.detail_line = ttk.Label(right,textvariable=self.caption,foreground=MUTED,anchor='w',width=1)
        self.detail_line.grid(row=3,column=0,sticky='ew',pady=(self.px(ui.GAP_LABEL), self.px(ui.GAP_LABEL)))
        dest = ttk.Frame(form)
        dest.grid(row=9,column=0,sticky='ew',pady=(self.px(ui.GAP_CONTROL), 0))
        dest.columnconfigure(0,weight=1)
        label(dest,tr('Ausgabeordner'),True).grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Entry(dest,textvariable=self.destination,state='readonly',width=1,style='Path.TEntry',takefocus=False).grid(row=1,column=0,sticky='ew')
        button(dest,tr('Auswählen …'),self.select_output).grid(row=1,column=1,padx=(self.px(ui.GAP_CONTROL), 0))
        self.look_controls=LookControls(self,right,options)
        self.look_controls.frame.grid(row=5,column=0,sticky='ew',pady=(self.px(ui.GAP_LABEL), 0))
        for v in (self.height,self.side_pixels,self.method,self.format,self.detail,self.feet):v.trace_add('write',lambda *_:self.refresh())
        self.seed.trace_add('write',lambda *_:self.update_seed_controls())
        self.count.trace_add('write',lambda *_:self.update_seed_controls())
        last=self.settings['last'].copy()
        if not last:
            last=dict(BUILTIN_PRESETS['Standard'])
            self.profile.set(preset_key('Standard'))
        groups=processing_settings(self.settings)
        if groups:
            for key in OUTPUT_KEYS:
                last.pop(key,None)
            last.update(groups.get(self.processing_group,{}))
        self.restore(last, size_explicit=self.settings.get('size_explicit'))
        if self.unavailable_choice(last):
            self.status.set(tr('Gespeicherte Auswahl nicht verfügbar. Bitte Modell, Verfahren und Upscaler prüfen.'))
        self.refresh()
        self.preset_update=None
        for variable in (self.model,self.method,self.format,self.up,self.final_up,self.height,self.side_pixels,self.seed,self.count,self.glasses,self.detail,self.feet):
            variable.trace_add('write',self.schedule_preset_update)
        for field in (self.prompt,self.negative):
            field.edit_modified(False)
            field.bind('<<Modified>>',self.prompt_modified)
        self.schedule_preset_update()
        self.editors = (self.prompt,self.negative,entry,self.countbox,self.side_entry)
        bind_editor_focus(win, self.editors)
        # RestoRenate 1.5 reserves the complete LUT row, with the save button
        # allowed below it. Keep the compact layout available on small displays.
        def fit_minimum_width(_event=None):
            if self.closing:
                return
            look = self.look_controls
            preview = max(look.toggles.winfo_reqwidth() + look.settings.winfo_reqwidth(),
                          look.save_button.winfo_reqwidth(), browsing_width(), tools.winfo_reqwidth(),
                          image_actions.winfo_reqwidth(), view_labels.winfo_reqwidth() + self.export_button.winfo_reqwidth() + self.px(ui.GAP_CONTROL))
            required = sidebar.winfo_reqwidth() + panel_gap + 2 * (body_padding + preview_padding) + preview
            minimum = min(max(px(MIN_WINDOW_WIDTH), required), win.winfo_screenwidth() - px(40))
            if minimum != win.minsize()[0]:
                win.minsize(minimum, min(px(480), height))

        for section in (sidebar, self.look_controls.frame, self.look_controls.settings, self.look_controls.toggles):
            section.bind('<Configure>', fit_minimum_width, add='+')
        self.fit_minimum_width = fit_minimum_width
        # Measure the tallest regular form while the window is still hidden.
        # The rows already exist, so no change of model, method or preset is needed.
        win.update_idletasks()
        sidebar_min = form.winfo_reqwidth()
        rows = ((self.up_label, self.upbox), (self.final_label, self.final_box),
                (self.height_label_widget, self.size_row))
        full = sum(max(w.winfo_reqheight() for w in row) for row in rows) + 13
        current = scaling.winfo_reqheight() + 5 if scaling.winfo_manager() else 0
        # A withdrawn Tk root may still report 1 × 1. Use requested sizes only.
        fixed = (header.winfo_reqheight() + footer.winfo_reqheight() + sum(footer_padding)
                 + sidebar.winfo_reqheight() - scroll.winfo_reqheight())
        required = fixed + form.winfo_reqheight() + full - current + 4
        height = min(max(height, required), win.winfo_screenheight() - px(95))
        self.win.geometry(f'{width}x{height}')
        ui.fit_window(win, width, max(height, required), (px(MIN_WINDOW_WIDTH), px(480)))
        win.after_idle(fit_minimum_width)
        self.win.protocol('WM_DELETE_WINDOW',self.close)
        self.win.after(70,self.drain)
        if sys.platform == "win32":
            ui.prepare_buttons(win)

    def populate_methods(self,key):
        methods = methods_for(key)
        menu = self.method_menu
        self.method_hints.hide()
        menu.clear_entries()
        for heading, group in method_groups(key):
            if heading is not None:
                menu.add_heading(tr(heading))
            for method in group:
                menu.add_choice(tr(METHOD_NAMES[method]),method,None,menu=menu)
        if self.method.get() not in methods:
            self.method.set(methods[0])
        self.update_method_display()
        menu.update_marks()

    def update_method_display(self, *_):
        method = self.method.get()
        self.method_display.set(tr(METHOD_NAMES[method]))
        negative_tab = self.prompt_tabs['Negativ']
        negative_tab.master.columnconfigure(2, minsize=negative_tab.winfo_reqwidth()+2)
        if self.prompt_model in DISTILLED or method in LCM_METHODS:
            negative_tab.grid_remove()
            if self.prompt_tab.get() == 'Negativ':
                self.prompt_tab.set('Positiv')
                self.switch_prompt()
        else:
            negative_tab.grid()

    def fill_upscale_menu(self):
        for menu in (self.up_menu,self.final_menu):
            self.populate_upscalers(menu)

    def populate_upscalers(self,menu):
        menu.clear_entries()
        menu.add_choice('Lanczos','Lanczos',self.refresh,menu=menu)
        menu.add_separator()
        for group, keys in UPSCALE_GROUPS:
            available = [key for key in keys if key in self.available_upscalers]
            if not available:
                continue
            menu.add_heading(tr(group))
            for key in available:
                name=UPSCALERS[key]
                menu.add_choice(name,name,self.refresh,menu=menu)
        menu.update_marks()

    def update_compute_label(self):
        for index,label in enumerate(COMPUTE_DEVICES.values()):
            self.compute_menu.entryconfigure(index,label=tr(label))
        pending = self.compute.get() != self.active_compute
        label = tr('Berechnung · {}',tr(COMPUTE_DEVICES[self.active_compute]))
        self.compute_button.configure(text=label + (' ↻' if pending else ''))

    def choose_compute(self):
        saved = self.persist()
        if not saved:
            previous = self.settings.get('compute')
            self.compute.set(previous if previous in tuple(COMPUTE_DEVICES) else self.active_compute)
        self.update_compute_label()
        if saved and self.compute.get() != self.active_compute:
            messagebox.showinfo(tr('Berechnung'),tr('{} wird nach einem Neustart von Dreamhild verwendet.',
                                tr(COMPUTE_DEVICES[self.compute.get()])),parent=self.win)

    def change_language(self, code):
        if code == self.language or self.busy or self.closing:
            return
        self.language = configure_language(code)
        self.language_button.configure(text=LANGUAGES[self.language])
        for hint in (self.glasses_hint, self.detail_hint, self.feet_hint, self.embeddings.hint, self.up_hints, self.final_hints, self.model_hints, self.method_hints, self.size_hints):
            hint.hide()
        self.fill_upscale_menu()
        relabel_controls(self.win)
        self.update_compute_label()
        self.look_controls.localize()
        self.win.after_idle(self.fit_minimum_width)
        self.win.after_idle(self.fit_navigation)
        self.sync_model()
        self.fill_profile_menu()
        if self.results:
            index = self.history.current()
            self.history.configure(values=[self.result_label(base, variant, size) for (base, variant), size in zip(self.results, self.result_sizes)])
            self.history.current(index)
        self.show_caption()
        self.refresh()
        self.update_seed_controls()
        if self.controls_help is not None and self.controls_help.winfo_exists():
            self.controls_help.destroy()
            self.controls_help = controls_dialog(self.win)
        if self.queue_window and self.queue_window.window.winfo_exists():
            self.queue_window.update_language()
        if self.assistant is not None:
            self.assistant.update_language()
        self.preloader.update_language()
        self.update_queue()
        self.status.set(tr('Bereit'))
        self.persist()

    def switch_prompt(self):
        field = self.negative if self.prompt_tab.get() == 'Negativ' else self.prompt
        hidden = self.prompt if field is self.negative else self.negative
        transfer_focus = self.win.focus_get() is hidden
        # The inactive editor must not remain mapped below the visible one:
        # it could still own keyboard focus or participate in Tab traversal.
        hidden.grid_remove()
        field.grid()
        if transfer_focus:
            field.focus_set()

    def escape_pressed(self,_event=None):
        if self.embeddings.popup is not None:
            self.embeddings.close(return_focus=True)
            return 'break'
        return self.fit_view()

    @staticmethod
    def put_text(field, value):
        field.delete('1.0','end')
        field.insert('1.0',value)

    def prompt_reset_label(self):
        return tr('Prompt zurücksetzen') if self.prompt_model in DISTILLED else tr('Beide Prompts zurücksetzen')

    def _fit_prompt_menu(self, event):
        """Keep Win32 cascades clear of the taskbar without covering other entries."""
        button = self.prompts_button
        if button.instate(['disabled']):
            return
        group = self.snippet_groups['Allgemein']
        x, y = button.winfo_rootx(), button.winfo_rooty()
        left, top, right, bottom = ui.hint_area(button, x, y)
        # Three entries before Textbausteine, two half-row dividers in
        # Allgemein. Allow 20 logical px per command plus the native frame.
        required = self.px((group.index('end') + 3) * 20 + 6)
        anchor = bottom - required
        # Prefer Tk's normal position below the button. When only a few
        # rows are missing, anchor beside it, with the pointer still outside
        # the popup. Native Tk continues to handle all menu interaction.
        side = x + button.winfo_width()
        width = self.prompts_menu.winfo_reqwidth()
        margin = self.px(20)
        # Near the right edge, try the other side before splitting the group.
        # A child of the first column can cover the second column on Win32.
        if side + width + margin > right:
            side = x - width
        below = y + button.winfo_height()
        beside = (max(top, y - self.px(72)) <= anchor < below
                  and left <= side and side + width <= right)
        wrap = anchor < below and not beside
        if group.tk.getboolean(group.entrycget(tr('Negativ'), 'columnbreak')) != wrap:
            group.entryconfigure(tr('Negativ'), columnbreak=wrap)
        if beside:
            button.state(['pressed'])
            try:
                self.prompts_menu.tk_popup(side, anchor)
            finally:
                if button.winfo_exists():
                    button.state(['!pressed'])
            return 'break'

    def update_prompt_menu(self):
        key=self.prompt_model
        changed=(self.prompt.get('1.0','end-1c')!=POSITIVE[key] or
                 (key not in DISTILLED and self.negative.get('1.0','end-1c')!=NEGATIVE[key]))
        self.prompts_menu.entryconfigure(self.reset_prompt_index,
                                         state='normal' if changed else 'disabled')

    def open_styles(self):
        return StyleDialog(self.win, self.prompt, self.negative, self.prompt_model not in DISTILLED)

    def add_prompt_snippet(self, item):
        if item.kind == 'medium':
            # Image media are always positive, even if the negative editor was
            # active when the user selected the shared snippet.
            self.prompt_tab.set('Positiv')
            self.switch_prompt()
        field = self.negative if self.prompt_tab.get() == 'Negativ' else self.prompt
        insert_snippet(field, item)

    def prompt_defaults(self):
        key=self.prompt_model
        self.put_text(self.prompt,POSITIVE[key])
        if key not in DISTILLED:
            self.put_text(self.negative,NEGATIVE[key])
        if not self.busy:
            self.status.set(tr('Prompt zurückgesetzt.') if key in DISTILLED else tr('Beide Prompts zurückgesetzt.'))
        self.persist()

    def improve_prompt(self):
        if not self.prompt.get('1.0','end-1c').strip():
            self.status.set(tr('Bitte einen positiven Prompt eingeben.'))
            return
        self.open_assistant()
        self.assistant.send(improve=True)

    def translate_prompt(self):
        original = self.prompt.get('1.0','end-1c')
        if not original.strip():
            self.status.set(tr('Bitte einen positiven Prompt eingeben.'))
            return
        self.get_assistant().translate_editor(original)

    def change_model(self):
        model = identity(MODELS,self.model.get())
        if model==self.prompt_model:
            return
        self.profile.set('Modellvorgabe')
        previous = self.prompt_model
        self.prompt_model = model
        self.switch_model_size(previous, model)
        self.sync_model()
        self.refresh()

    def switch_model_size(self, previous, model):
        # Do not let an automatic default drift between compatible model families.
        # A manually selected supported size, even the previous default, is retained.
        current = self.format.get()
        old_default = '{} × {}'.format(*sizes_for(previous)[0])
        options = ['{} × {}'.format(*size) for size in sizes_for(model)]
        if current not in options or (not self.size_explicit and current == old_default):
            self.size_explicit = False
            self.format.set(options[0])
        else:
            self.size_explicit = True

    def sync_model(self):
        key=identity(MODELS,self.model.get())
        self.detail_check.configure(text=tr('Gesichter und Hände verfeinern'))
        self.feet_check.configure(text=tr('Füße verfeinern'))
        if key in DETAIL_MODELS and not UNIX_RUNTIME:
            self.detail_check.grid()
            self.feet_check.grid()
        else:
            self.detail_check.grid_remove()
            self.feet_check.grid_remove()
            if self.feet.get():
                self.feet.set(False)
            if self.detail.get():
                self.detail.set(False)
        self.glasses_check.configure(text=tr('3D-Brille'))
        if key in GLASSES_MODELS:
            self.glasses_row.grid()
        else:
            self.glasses.set(False)
            self.glasses_row.grid_remove()
        if self.assistant is not None:
            self.assistant.update_checkpoint(key)
        self.prompts_menu.entryconfigure(self.reset_prompt_index, label=self.prompt_reset_label())
        self.examples_menu.delete(0,'end')
        self.prompts_menu.entryconfigure(self.examples_index,state='normal' if EXAMPLES[key] else 'disabled')
        for example in EXAMPLES[key]:
            self.examples_menu.add_command(label=example['title'][self.language],
                                           command=lambda item=example:self.apply_prompt_pair(item))
        self.embeddings.refresh()
        sizes=sizes_for(key)
        options=[f'{w} × {h}' for w,h in sizes]
        self.formatbox.configure(values=[SIZE_LABELS[size] for size in options])
        if self.format.get() not in options:
            self.size_explicit=False
            self.format.set(options[0])
        self.populate_methods(key)

    @property
    def use_custom_gguf(self):
        return self.assistant_model == 'custom'

    def assistant_bundle(self, model=None):
        choice = model or self.assistant_model
        key = 'assistant_gemma' if choice == 'gemma' else 'assistant'
        if self.assistant_device == 'NVIDIA (CUDA)':
            key += '_cuda'
        return key + '_custom' if choice == 'custom' else key

    def custom_gguf_path(self):
        return ROOT / self.gguf_path if self.gguf_path else None

    def system_prompt_file(self):
        return ROOT / self.system_prompt_path if self.system_prompt_path else None

    def set_system_prompt(self, path, active):
        previous = self.system_prompt_path, self.use_system_prompt
        root = ROOT.resolve()
        self.system_prompt_path = str(path.relative_to(root) if path.is_relative_to(root) else path) if path else ''
        self.use_system_prompt = bool(path and active)
        if not self.persist():
            self.system_prompt_path, self.use_system_prompt = previous
            return False
        return True

    def set_assistant_model(self, choice, path=None):
        if self.assistant is not None and self.assistant.working:
            return False
        if path is not None:
            model_root = ROOT.resolve()
            self.gguf_path = str(path.relative_to(model_root) if path.is_relative_to(model_root) else path)
        self.assistant_runtime.stop()
        self.assistant_model = choice
        self.persist()
        if self.assistant is not None:
            self.assistant.update_model_label()
        return True

    def forget_custom_gguf(self):
        if not self.gguf_path or (self.assistant is not None and self.assistant.working):
            return False
        previous_path, previous_model = self.gguf_path, self.assistant_model
        self.gguf_path = ''
        if previous_model == 'custom':
            self.assistant_model = 'qwen'
        if not self.persist():
            self.gguf_path, self.assistant_model = previous_path, previous_model
            return False
        if previous_model == 'custom':
            self.assistant_runtime.stop()
        if self.assistant is not None:
            self.assistant.update_model_label()
        return True

    def change_assistant_device(self):
        choice=self.assistant_device_label.get()
        if self.assistant is not None and self.assistant.working:
            self.assistant_device_label.set(self.assistant_device)
            return
        if choice != self.assistant_device:
            self.assistant_runtime.stop()
            self.assistant_device=choice
            self.settings['assistant_device']=choice
            self.persist()

    def get_assistant(self):
        if self.assistant is None:
            self.assistant = PromptAssistant(self)
        return self.assistant

    def open_assistant(self):
        assistant = self.get_assistant()
        if assistant.state() == 'withdrawn':
            ui.place_dialog(assistant, 'assistant', assistant.initial_size)
            assistant.initial_size = None
        assistant.deiconify()
        assistant.lift()
        if assistant.focus_lastfor() is assistant:
            assistant.entry.focus_set()

    def set_prompt_pair(self, positive, negative):
        self.put_text(self.prompt,positive)
        if self.prompt_model not in DISTILLED and negative is not None:
            self.put_text(self.negative,negative)
        self.prompt_tab.set('Positiv')
        self.switch_prompt()

    def state(self):
        scalers = dict(up=self.up.get(), final_up=self.final_up.get())
        if self.method.get() == PROCEDURES[1]:
            # Keep "up" readable by earlier versions and preserve the separate Hires choice.
            scalers.update(up=self.final_up.get(), hires_up=self.up.get())
        return dict(model=identity(MODELS,self.model.get()),size=self.format.get(),method=self.method.get(),glasses=self.glasses.get(),
                    **({'detail': True} if self.detail.get() else {}), **({'feet': True} if self.feet.get() else {}),height=self.height.get(),**({'side_pixels':self.side_pixels.get()} if self.height.get() in sizes.CUSTOM else {}),**scalers,seed=self.seed.get(),variants=self.variant_count,prompt=self.prompt.get('1.0','end-1c'),
                    negative=self.negative.get('1.0','end-1c'))

    def model_available(self, key):
        return isinstance(key, str) and key in self.available_models

    def unavailable_choice(self,state):
        state = upscaler_roles(state)
        return (('method' in state and state['method'] not in METHOD_NAMES) or
                ('model' in state and not self.model_available(state['model'])) or
                any(k in state and state[k] not in self.available_upscalers.values() for k in ('up','final_up','hires_up')))

    def restore(self, d, *, size_explicit=None):
        d = upscaler_roles(d)
        previous = self.prompt_model
        self.side_pixels.set(str(d.get('side_pixels','2160')))
        hires_key = 'hires_up' if d.get('method') == PROCEDURES[1] else 'up'
        if 'method' in d and d['method'] not in METHOD_NAMES:
            self.method.set(PROCEDURES[0])
        model = d.get('model')
        if self.model_available(model):
            self.model.set(self.available_models[model])
        for key,var,allowed in [('size',self.format,SIZE_LABELS),
                                ('method',self.method,METHOD_NAMES),('height',self.height,(WORK_SIZE,*sizes.CHOICES)),
                                (hires_key,self.up,self.available_upscalers.values()),
                                ('final_up',self.final_up,self.available_upscalers.values())]:
            if d.get(key) in allowed:var.set(d[key])
        self.prompt_model=identity(MODELS,self.model.get())
        if d.get('size') in SIZE_LABELS:
            default = '{} × {}'.format(*sizes_for(self.prompt_model)[0])
            if size_explicit is False and self.prompt_model in ('flux', 'schnell'):
                self.format.set(default)
            self.size_explicit = bool(size_explicit) if size_explicit is not None else self.format.get() != default
        elif previous != self.prompt_model:
            self.switch_model_size(previous, self.prompt_model)
        self.feet.set(d.get("feet") is True and self.prompt_model in DETAIL_MODELS and not UNIX_RUNTIME)
        self.detail.set(d.get("detail") is True and self.prompt_model in DETAIL_MODELS and not UNIX_RUNTIME)
        self.glasses.set(d.get("glasses") is True)
        self.sync_model()
        self.put_text(self.negative,d.get('negative',NEGATIVE[self.prompt_model]))
        self.seed.set(d.get('seed',''))
        self.count.set(str(VARIANT_COUNTS.get(str(d.get('variants')),1)))
        self.put_text(self.prompt,d.get('prompt',POSITIVE[self.prompt_model]))

    def model_defaults(self):
        key=identity(MODELS,self.model.get())
        w,h = sizes_for(key)[0]
        return dict(model=key,size=f'{w} × {h}',method=PROCEDURES[0],glasses=False,
                    height='2160 px Höhe',up=UPSCALERS['ultra'],final_up=UPSCALERS['ultra'],seed='',variants=1,
                    prompt=POSITIVE[key],negative=NEGATIVE[key])

    def schedule_preset_update(self,*_):
        if self.preset_update is None:
            self.preset_update=self.win.after_idle(self.match_preset)

    def prompt_modified(self,event):
        if event.widget.edit_modified():
            event.widget.edit_modified(False)
            if event.widget is self.negative:self.embeddings.refresh()
            self.schedule_preset_update()

    def match_preset(self):
        self.preset_update=None
        current=self.state()
        defaults=current==self.model_defaults()
        self.defaults_button.configure(state='disabled' if (self.busy and not self.series) or defaults else 'normal')
        saved=self.profile.get()
        # Editing a setting must not silently activate a different named preset.
        if upscaler_roles(selected_preset(saved, self.presets)) == current:
            return
        self.profile.set('Modellvorgabe' if defaults else 'Eigene Einstellungen')

    def fill_profile_menu(self):
        menu=self.profile_menu
        menu.clear_entries()
        prompts=self.prompts_menu
        for sub in (self.delete_menu,prompts,self.delete_prompt_menu):
            sub.delete(0,'end')
        menu.add_choice(tr('Modellvorgabe'),'Modellvorgabe',self.apply_profile,menu=menu)
        for name in BUILTIN_PRESETS:
            menu.add_choice(tr(name),preset_key(name),self.apply_profile,menu=menu)
        reserved = [tr('Modellvorgabe'), tr('Eigene Einstellungen'), *(tr(name) for name in BUILTIN_PRESETS)]
        for name,label in custom_labels(self.presets, reserved):
            field = invalid_preset_field(self.presets[name])
            if field:
                menu.add_command(label=label, command=lambda n=name, f=field: self.status.set(
                    tr('Preset „{}“ nicht geladen. Ungültiger Wert für „{}“.', n, f)))
            else:
                menu.add_choice(label,preset_key(name,custom=True),self.apply_profile,menu=menu)
        menu.add_separator()
        menu.add_command(label=tr('Preset speichern …'),command=self.save_profile)
        if self.presets:
            for name in self.presets:
                self.delete_menu.add_command(label=name,command=lambda n=name:self.delete_profile(n))
            menu.add_cascade(label=tr('Eigenes Preset löschen'),menu=self.delete_menu)
        self.profile_menu.add_separator()
        self.profile_menu.add_command(label=tr('Alle Einstellungen zurücksetzen …'), command=self.reset_settings)
        prompts.add_command(label=tr('Prompt verbessern'),command=self.improve_prompt)
        prompts.add_command(label=tr('Prompt übersetzen'),command=self.translate_prompt)
        prompts.add_command(label=self.prompt_reset_label(),command=self.prompt_defaults)
        self.reset_prompt_index=prompts.index('end')
        for index, (family, group) in enumerate(self.snippet_groups.items()):
            self.snippets_menu.entryconfigure(index, label=tr(family))
            group.delete(0, 'end')
            for polarity, items in SNIPPETS[family].items():
                if polarity == 'Bildmedium':
                    self.medium_menu.delete(0, 'end')
                    for item in items:
                        self.medium_menu.add_command(label=item.text,
                                                     command=lambda snippet=item: self.add_prompt_snippet(snippet))
                    group.add_cascade(label=tr(polarity), menu=self.medium_menu)
                    group.add_separator()
                    continue
                if polarity == 'Negativ' and group.index('end') is not None:
                    group.add_separator()
                group.add_heading(tr(polarity))
                for item in items:
                    group.add_command(label=tr(item.label) if item.label else item.text,
                                      command=lambda snippet=item: self.add_prompt_snippet(snippet))
        prompts.add_cascade(label=tr('Textbausteine'), menu=self.snippets_menu)
        prompts.add_command(label=tr('Fooocus-Stile …'), command=self.open_styles)
        prompts.add_cascade(label=tr('Beispiele'),menu=self.examples_menu,state='normal' if EXAMPLES[self.prompt_model] else 'disabled')
        self.examples_index=prompts.index('end')
        prompts.add_separator()
        for name,pair in BUILTIN_PROMPTS.items():
            prompts.add_command(label=tr(name),command=lambda p=pair:self.apply_prompt_pair(p))
        for name,label in custom_labels(self.prompt_presets, (tr(n) for n in BUILTIN_PROMPTS), prompt_only=True):
            prompts.add_command(label=label,command=lambda n=name:self.apply_prompt_pair(self.prompt_presets[n]))
            self.delete_prompt_menu.add_command(label=name,command=lambda n=name:self.delete_profile(n,True))
        prompts.add_separator()
        prompts.add_command(label=tr('Prompt speichern …'),command=lambda:self.save_profile(True))
        if self.prompt_presets:
            prompts.add_cascade(label=tr('Eigenen Prompt löschen'),menu=self.delete_prompt_menu)
        menu.update_marks()

    def update_reset_entry(self):
        self.profile_menu.entryconfigure('end', state='normal' if self.can_reset_settings() else 'disabled')

    def can_reset_settings(self):
        return not (self.closing or self.busy or self.preloader.active or (self.assistant is not None and self.assistant.working))

    def reset_settings(self):
        if not self.can_reset_settings():
            return
        message = tr('Alle Programmeinstellungen sowie die Vorgaben für jedes Modell und Rechengerät werden auf die Standardwerte zurückgesetzt. Anschließend öffnet sich das Programmfenster neu.') + '\n\n' + tr('Der Chatverlauf wird gelöscht. Ungespeicherte Eingaben werden verworfen. Eigene Presets, gespeicherte Prompts, Bilder und installierte Modelle bleiben erhalten.')
        if not messagebox.askyesno(tr('Alle Einstellungen zurücksetzen?'), message, parent=self.win,
                                   language=self.language, action=('Alles zurücksetzen', 'Reset all'), program_icon=True):
            return
        try:
            (ROOT / 'chat/session.json').unlink(missing_ok=True)
            (ROOT / 'settings.json').unlink(missing_ok=True)
        except OSError as exc:
            messagebox.showerror(tr('Alle Einstellungen zurücksetzen'),
                                 tr('Die Einstellungen konnten nicht zurückgesetzt werden.') + '\n' + str(exc), parent=self.win)
            return
        self.restart_requested = True
        self.closing = True
        self.finish_close()

    def persist(self):
        current=self.state()
        active=self.profile.get()
        if upscaler_roles(selected_preset(active, self.presets)) != current:
            active=''
        groups=processing_settings(self.settings)
        groups[self.processing_group]={k:current[k] for k in OUTPUT_KEYS if k in current}
        settings=dict(language=self.language,assistant_model=self.assistant_model,
                      compute=self.compute.get(),processing_by_compute=groups,
                      lut={'strength':self.look_controls.look().strength},
                      assistant_gguf=self.gguf_path, assistant_system_prompt=self.system_prompt_path,
                      use_system_prompt=self.use_system_prompt,
                      last=current,output=str(self.output),
                      preset_selection=active,size_explicit=self.size_explicit)
        for key in ('input_folder','assistant_device','export_profile','export_folder'):
            if key in self.settings:
                settings[key]=self.settings[key]
        try:
            write_json(ROOT/'settings.json',settings)
        except OSError as exc:
            messagebox.showerror('Dreamhild',tr('Einstellungen konnten nicht gespeichert werden.\n{}',exc),parent=self.win)
            return False
        self.settings=settings
        return True

    def save_profile(self,prompt_only=False):
        if self.busy and not self.series and not prompt_only:return
        state=self.state()
        title='Prompt' if prompt_only else 'Preset'
        if prompt_only:
            fields=('prompt',) if self.prompt_model in DISTILLED else ('prompt','negative')
            state={key:state[key] for key in fields}
            if not any(value.strip() for value in state.values()):
                messagebox.showinfo(title,tr('Bitte einen Prompt eingeben.'),parent=self.win)
                return
        elif state['method'] not in BASE_METHODS and self.upscale_error():
            messagebox.showerror(tr('Zielgröße'),self.upscale_error(),parent=self.win)
            return
        elif state['seed'] and parse_seed(state['seed']) is None:
            messagebox.showerror('Seed',tr('Der Seed muss eine ganze Zahl von 0 bis {} sein.',MAX_SEED),parent=self.win)
            return
        label='Name für den Prompt' if prompt_only else 'Name für das Preset'
        name=(messagebox.askstring(title,tr(label),parent=self.win, language=self.language, program_icon=prompt_only) or '').strip()
        if not name:return
        entries=self.prompt_presets if prompt_only else self.presets
        if name not in entries and reserved_name(name,prompt_only=prompt_only):
            messagebox.showinfo(title,tr('Bitte einen eigenen Namen verwenden.'),parent=self.win)
            return
        if name in entries and not messagebox.askyesno(title,tr('„{}“ ersetzen?',name),parent=self.win, language=self.language, action=('Ersetzen', 'Replace')):
            return
        self.change_saved(entries,name,state)

    def delete_profile(self,name,prompt_only=False):
        if self.busy and not self.series and not prompt_only:return
        entries=self.prompt_presets if prompt_only else self.presets
        if name not in entries:return
        if messagebox.askyesno('Prompt' if prompt_only else 'Preset',tr('„{}“ löschen?',name),parent=self.win, language=self.language, action=(('Prompt löschen', 'Delete prompt') if prompt_only else ('Preset löschen', 'Delete preset'))):
            self.change_saved(entries,name,None)

    def change_saved(self,entries,name,state):
        folder = ROOT / ('presets' if entries is self.presets else 'prompts')
        try:
            change_file(folder, name, state, existing=name in entries)
        except OSError as exc:
            messagebox.showerror('Dreamhild',tr('Einstellungen konnten nicht gespeichert werden.\n{}',exc),parent=self.win)
            return
        selected=self.profile.get()
        if state is None:
            del entries[name]
            if entries is self.presets and selected==preset_key(name,custom=True):
                self.match_preset()
        else:
            entries[name]=state
            if entries is self.presets:
                self.profile.set(preset_key(name,custom=True))
        self.fill_profile_menu()
        if not self.persist():
            return
        if not self.busy:
            self.status.set(tr('„{}“ gelöscht.' if state is None else '„{}“ gespeichert.',name))

    def apply_prompt_pair(self,pair):
        self.set_prompt_pair(pair.get('prompt',''),pair.get('negative'))
        self.persist()

    def reset_model(self):
        if self.busy and not self.series:return
        self.profile.set('Modellvorgabe')
        self.apply_profile()

    def apply_profile(self):
        if self.busy and not self.series:return
        name=self.profile.get()
        if name=='Modellvorgabe':
            self.restore(self.model_defaults())
        elif (preset := selected_preset(name,self.presets)) is not None:
            if self.unavailable_choice(preset):
                self.match_preset()
                self.status.set(tr('Preset nicht geladen. Modell, Verfahren oder Upscaler nicht verfügbar.'))
                return
            self.restore(preset)
        self.refresh()
        self.persist()

    def fit_view(self):
        self.canvas.set_zoom(False)

    def help(self):
        if self.controls_help is not None and self.controls_help.winfo_exists():
            self.controls_help.destroy()
        else:
            self.controls_help=controls_dialog(self.win)
        return 'break'

    def select_output(self):
        if self.busy and not self.series:return
        directory=filedialog.askdirectory(title=tr('Ausgabeordner auswählen'),initialdir=self.output)
        if directory:self.output=Path(directory);self.destination.set(str(self.output));self.persist()

    def show_image_information(self):
        selected = self.variant or self.base
        if selected is None:
            return
        try:
            details = image_information(selected[0])
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            messagebox.showerror(tr('Bildinformationen'), str(exc), parent=self.win)
            return
        messagebox.showinfo(tr('Bildinformationen'), details, parent=self.win, program_icon=True)

    def export_copy(self):
        if self.busy or not self.base or ('model' not in self.base[1] and not self.variant):
            return
        source = (self.variant or self.base)[0]
        profiles = {tr(name):name for name in image_export.FORMATS}
        last = self.settings.get('export_profile','WebP Standard')
        if last not in image_export.FORMATS:
            last = 'WebP Standard'
        selected = tk.StringVar(self.win,value=tr(last))
        types = [(label, '*' + image_export.FORMATS[key][0]) for label,key in profiles.items()]
        filename = filedialog.asksaveasfilename(parent=self.win,title=tr('Kopie exportieren …'),
                        initialdir=self.settings.get('export_folder',str(source.parent)),
                        initialfile=source.stem, filetypes=types, typevariable=selected,
                        defaultextension=image_export.FORMATS[last][0])
        if not filename:
            return
        profile = profiles.get(selected.get(),last)
        dest = Path(filename)
        suffix = image_export.FORMATS[profile][0]
        if not dest.suffix:
            dest = dest.with_suffix(suffix)
            if dest.exists() and not messagebox.askyesno(tr('Kopie exportieren …'),
                    tr('Vorhandene Datei ersetzen?'),parent=self.win, language=self.language, action=('Ersetzen', 'Replace')):
                return
        if image_export.SUFFIX_ALIASES.get(dest.suffix.lower(), dest.suffix.lower()) != suffix:
            messagebox.showerror(tr('Kopie exportieren …'),tr('Die Dateiendung passt nicht zum gewählten Format.'),parent=self.win)
            return
        if dest.resolve() == source.resolve() or (dest.exists() and source.samefile(dest)):
            messagebox.showinfo(tr('Kopie exportieren …'),tr('Für die Kopie einen anderen Dateinamen wählen.'),parent=self.win)
            return

        def write(store):
            store.status(tr('Bild wird exportiert …'))
            image_export.export_copy(source,dest,profile,lambda:check(self.cancel))

        def saved():
            self.settings.update(export_profile=profile,export_folder=str(dest.parent))
            self.persist()
            self.status.set(tr('Kopie gespeichert · {}',dest.name))
        self.run(write,after_work=saved)
        self.soft_stop.configure(state='disabled')

    def open_base(self):
        if self.busy:
            return
        fn = filedialog.askopenfilename(title=tr('Bild öffnen'), initialdir=self.settings.get('input_folder',str(ROOT/'output')),
                                        parent=self.win, filetypes=[(tr('Bilddateien'), '*.png *.jpg *.jpeg *.webp *.avif *.tif *.tiff *.bmp')])
        if not fn:
            return
        path = Path(fn)
        try:
            group = open_image(path)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            messagebox.showerror(tr('Bild öffnen'), str(exc))
            return
        self.settings['input_folder'] = str(path.parent)
        self.result_images.clear()
        self.reference_index = self.reference_image = None
        self.pending_preview = None
        self.follow_latest = True
        self.base, self.base_image = group.base, group.image
        self.results = [(group.base,item) for item,_ in group.variants]
        self.result_sizes = [size for _,size in group.variants]
        if group.base:
            self.results.insert(0,(group.base,None))
            self.result_sizes.insert(0,group.image.size)
        self.history.configure(values=[self.result_label(base, item, size)
                                       for (base,item),size in zip(self.results,self.result_sizes)])
        self.history.current(group.selected)
        self.variant = self.results[group.selected][1]
        self.variant_image = group.selected_image
        self.look_controls.load_input(use_kept=bool(self.base) and (not self.variant or self.variant[1]['method']!='lut'))
        self.display_result(reset=True)
        self.status.set(tr('Bild geöffnet · ') + path.name)
        if 'model' not in group.base[1]:
            self.method.set(PROCEDURES[1])
            self.last_seed = None
            self.refresh()
            return
        recipe = group.base[1]
        self.last_seed = recipe['seed']
        if recipe['model'] not in self.available_models:
            self.status.set(tr('Dieses Modell ist auf dieser Plattform noch nicht freigegeben.'))
            self.refresh()
            return
        self.model.set(MODELS[recipe['model']])
        self.prompt_model = recipe['model']
        self.glasses.set(use_glasses(recipe))
        self.sync_model()
        self.size_explicit=True
        self.format.set(f"{recipe['width']} × {recipe['height']}")
        self.seed.set(str(recipe['seed']))
        self.put_text(self.prompt,recipe['positive'])
        self.put_text(self.negative,recipe['negative'])
        self.prompt_tab.set('Positiv')
        self.switch_prompt()
        self.profile.set('Modellvorgabe')
        self.refresh()

    def create_lut_variant(self):
        look=self.look_controls.armed()
        if self.busy or not look or not self.look_controls.available:
            return
        source,recipe,_=self.variant or self.base
        base,folder=self.base[0],self.output
        def process(store):
            store.status(tr('LUT wird angewendet …'))
            result=export_variant(source,base,folder,recipe,look,self.cancel)
            self.events.put(('variant',result))
        self.run(process,play_sound=True)
        self.soft_stop.configure(state='disabled')

    def accept_base(self, result, image):
        if self.busy:
            self.job_source = (result, image)
            if self.series:
                self.series.source = self.job_source
        self.last_seed = result[1]['seed']
        first = result[1].get('variation', 1) == 1
        if first:
            # The first completed base starts a new job, even if the user was
            # browsing a previous job while waiting. Keep the rest of a series.
            self.follow_latest = True
            self.result_images.clear()
            self.reference_index = self.reference_image = None
            self.results.clear()
            self.result_sizes.clear()
            self.history.configure(values=())
        self.add_result(result, None, image.size)
        if self.follow_latest:
            self.look_controls.load_input()
            reset = first and (not self.busy or self.base_image is None or self.base_image.size != image.size)
            self.base, self.base_image = result, image
            self.variant = self.variant_image = None
            self.display_result(reset=reset)
        self.refresh()

    def add_result(self, base, variant, size):
        label = self.result_label(base, variant, size)
        selected = self.history.current()
        self.result_sizes.append(size)
        self.results.append((base,variant))
        self.history.configure(values=[*self.history['values'],label])
        self.history.current(len(self.results)-1 if self.follow_latest else selected)

    def accept_variant(self, result, image):
        base, base_image = self.job_source or (self.base, self.base_image)
        if base is None:
            return
        self.add_result(base, result, image.size)
        if self.follow_latest:
            self.look_controls.load_input(use_kept=result[1]['method']!='lut')
            self.base, self.base_image = base, base_image
            self.variant, self.variant_image = result, image
            self.display_result()
        else:
            self.update_reference_selector()
        self.refresh()

    def result_label(self, base, variant, size):
        if variant is None:
            recipe = base[1]
            if 'model' not in recipe:
                return base[0].name
            total = recipe.get('variation_count', 1)
            prefix = f"Prompt {recipe['prompt_index']} · " if 'prompt_index' in recipe else ''
            label = {'dmd':'DMD2 · Base', 'lcm':'LCM · Base'}.get(recipe.get('base_pass'), 'Base')
            if total > 1:
                label += f" {recipe['variation']}/{total} · Seed {recipe['seed']}"
            return prefix + label
        recipe = variant[1]
        number = f"{recipe['file_number']:02d} · " if 'file_number' in recipe else ''
        if 'saved_label' in recipe:
            return f"{number}{recipe['saved_label']} · {size[0]} × {size[1]}"
        if recipe['method']=='lut':
            look = recipe['lut']
            name = lut_label(catalog()[look['id']])
            return f"{number}LUT · {name} · {look['strength']} % · {size[0]} × {size[1]}"
        method=recipe['method']
        label = tr(METHOD_NAMES.get(method, method))
        if method == SIGNATURE:
            label += ' · ' + ORIGINAL_HIRES[recipe['model']].first + ' → Siax'
        else:
            up=recipe.get('upscaler')
            if up:
                label += ' · ' + UPSCALERS[up]
            elif method not in LATENT_METHODS and size!=hires_size(method,recipe['width'],recipe['height']):
                label += ' · Lanczos'
        if recipe.get('detail'):
            label += ' · ' + tr('Gesichter und Hände')
        if recipe.get('feet'):
            label += ' · ' + tr('Füße')
        if recipe.get('final_upscaler'):
            label += ' → ' + UPSCALERS[recipe['final_upscaler']]
        prefix=tr('Bild {} · ', recipe.get('variation', 1)) if recipe.get('variation_count',1)>1 else ''
        width, height = size
        duration = f' · {variant[2]:.1f} s' if variant[2] is not None else ''
        return f'{prefix}{number}{label} · {width} × {height}{duration}'

    def browse(self, event, delta):
        if len(self.results)<2 or isinstance(event.widget,(tk.Text,ttk.Entry,ttk.Combobox)):
            return
        self.move_result(delta)
        return 'break'

    def move_result(self, delta):
        current = self.history.current() if self.preview_selection is None else self.preview_selection
        index = current + delta
        if 0 <= index < len(self.results):
            self.history.current(index)
            self.select_variant()

    def select_variant(self, _=None):
        index = self.history.current()
        if not 0 <= index < len(self.results):
            return
        base,result=self.results[index]
        image=None
        try:
            if base!=self.base:
                base_image = self.result_images.read(base[0])
            else:
                base_image=self.base_image
            if result:
                image = self.result_images.read(result[0])
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            if self.preview_selection is None:
                self.history.current(self.results.index((self.base,self.variant)))
            else:
                self.history.set('')
            messagebox.showerror(tr('Ergebnis öffnen'),str(exc),parent=self.win)
            return
        self.pending_preview = None
        self.follow_latest = not self.busy or index == len(self.results)-1
        self.look_controls.load_input(use_kept=bool(base) and (not result or result[1]['method']!='lut'))
        self.base,self.base_image=base,base_image
        self.variant,self.variant_image=result,image
        self.display_result()
        self.refresh()

    def finish_count(self,_=None):
        if not self.count.get():self.count.set(str(self.variant_count))

    def update_seed_controls(self):
        self.variant_count=VARIANT_COUNTS.get(self.count.get(),self.variant_count)
        self.clear_seed.configure(state='normal' if self.seed.get() else 'disabled')
        if not self.busy:
            self.soft_stop.configure(text=tr('Nach Bild pausieren'),state='disabled')

    def stop_after_current(self):
        if self.queue_paused:
            self.start_series(self.series)
            return
        self.stop_after.set()
        self.soft_stop.configure(text=tr('Pause vorgemerkt'),state='disabled')

    def open_queue(self):
        if self.queue_window and self.queue_window.window.winfo_exists():
            self.queue_window.refresh()
        else:
            self.queue_window = QueueWindow(self)
        self.queue_window.show()

    def update_footer(self, *_):
        job = self.series
        detail = self.status.get()
        if job is None:
            self.footer_status.set(detail)
            return
        position = self.finished_jobs + 1
        jobs = position + len(self.waiting)
        completed = self.finished_images + job.completed
        total = self.finished_images + job.total + sum(item.total for item in self.waiting)
        parts = []
        if self.cancel.is_set():
            parts.append(tr('Abbruch läuft …'))
        elif job.failed:
            parts.append(tr('Fehler'))
        elif self.queue_paused:
            parts.append(tr('Pausiert'))
        if jobs > 1:
            parts.append(tr('Auftrag {}/{}', position, jobs))
        parts.append(tr('Bild {}/{}', min(job.completed+1, job.total), job.total))
        if jobs > 1 or self.queue_paused:
            parts.append(tr('Gesamt {}/{} fertig', completed, total))
        if detail and not self.queue_paused and not self.cancel.is_set():
            parts.append(detail)
        self.footer_status.set(' · '.join(parts))

    def abort_label(self):
        return tr('Alles abbrechen' if self.waiting else 'Abbrechen')

    def update_queue(self):
        if self.busy and not self.cancel.is_set():
            ui.action(self.start, "danger")
            self.start.configure(text=self.abort_label())
        self.update_footer()
        if self.queue_window and self.queue_window.window.winfo_exists():
            self.queue_window.refresh()

    def start_series(self, series):
        if not self.busy:
            self.finished_jobs = self.finished_images = 0
            self.started_at = monotonic()
        elif self.paused_at is not None:
            self.started_at += monotonic() - self.paused_at
        self.paused_at = None
        self.series = series
        series.failed = False
        self.queue_paused = False
        self.job_keys = series.keys
        self.run(lambda store: series.render(store, series), play_sound=True, source=series.source)
        self.update_queue()

    def remove_jobs(self, jobs):
        for job in jobs:
            if job in self.waiting:
                self.waiting.remove(job)
        if self.series in jobs and self.series.failed:
            if self.series.completed:
                self.finished_images += self.series.completed
                self.finished_jobs += 1
            if self.waiting:
                self.series = self.waiting.popleft()
                self.job_keys = self.series.keys
                self.status.set(tr('Warteschlange pausiert'))
            else:
                self.abort_queue()
        self.update_queue()

    def advance_queue(self, kind, message):
        if self.cancel.is_set() or self.closing:
            self.waiting.clear()
            self.series = None
        elif kind == 'error':
            self.series.failed = True
        elif self.series.completed == self.series.total:
            self.finished_jobs += 1
            self.finished_images += self.series.completed
            self.series = self.waiting.popleft() if self.waiting else None
        if not self.series:
            self.queue_paused = False
            self.paused_at = None
            self.update_queue()
            return False
        if kind == 'error' or self.stop_after.is_set():
            self.queue_paused = True
            self.paused_at = monotonic()
            self.job_keys = self.series.keys
            self.status.set(tr('Warteschlange pausiert'))
            self.soft_stop.configure(text=tr('Fortsetzen'),state='normal')
            self.update_queue()
            if kind == 'error':
                messagebox.showerror('Dreamhild', message, parent=self.win)
        else:
            self.start_series(self.series)
        return True

    def abort_queue(self):
        self.cancel.set()
        self.waiting.clear()
        if self.queue_paused:
            self.queue_paused = False
            self.events.put(('done','Gestoppt'))
        self.update_queue()

    def import_png_settings(self):
        path=filedialog.askopenfilename(parent=self.win,title=tr('Einstellungen aus PNG …'),initialdir=self.settings.get('input_folder',str(ROOT/'output')),filetypes=[('PNG','*.png')])
        if not path:return
        try:
            with Image.open(path) as image:
                if image.format!='PNG':raise ValueError(tr('Bitte eine PNG-Datei wählen.'))
                image.load()
                values=png_values(image.info)
        except (OSError,ValueError,SyntaxError,Image.DecompressionBombError) as exc:
            messagebox.showinfo(tr('Einstellungen aus PNG …'),str(exc),parent=self.win)
            return
        return self.import_values(values,Path(path))

    def import_values(self,values,path):
        # Import supported values without executing any external graph.
        filename=values.get('checkpoint','')
        forge = values.get('forge', {})
        model = forge_checkpoint(filename, forge.get('Model hash','')) if forge else checkpoint_key(filename)
        size=values.get('size')
        if not values:
            messagebox.showinfo('Dreamhild',tr('Keine eindeutigen Generierungsdaten in dieser PNG-Datei gefunden.'),parent=self.win)
            return
        dialog=tk.Toplevel(self.win)
        dialog.withdraw()
        set_program_icon(dialog)
        dialog.title(tr('Einstellungen aus PNG …')+' · '+path.name)
        dialog.transient(self.win)
        panel=tk.Frame(dialog,bg=PANEL,padx=self.px(ui.INSET),pady=self.px(ui.INSET))
        panel.pack(fill='both',expand=True)
        checks={}
        def option(key,label):
            var=tk.BooleanVar(dialog,value=True)
            checks[key]=var
            box=checkbox(panel,label,var)
            box.pack(anchor='w',pady=self.px(ui.HALF_CONTROL))
            return box
        if model and model not in self.available_models:
            model = None
        if model:
            option('model',MODELS[model])
        elif filename:
            tk.Label(panel,text=tr('Unbekannter Checkpoint · {}',filename[:100]),bg=PANEL,fg=MUTED,
                     wraplength=480).pack(anchor='w')
        if forge:
            # Show the source's exact settings even when a model profile uses fixed values.
            details = [f'{key}: {value[:180]}' for key,value in forge.items()]
            tk.Label(panel,text=tr('In der PNG dokumentiert'),bg=PANEL,fg=MUTED).pack(anchor='w')
            row=ttk.Frame(panel)
            row.pack(fill='x',pady=self.px(ui.HALF_CONTROL))
            field=tk.Text(row,bg=SECONDARY_BG,fg=TEXT,relief='flat',height=min(4,len(details)),width=60,wrap='word')
            scroll=ttk.Scrollbar(row,command=field.yview)
            scroll.pack(side='right',fill='y')
            field.pack(fill='x',expand=True)
            field.insert('1.0','\n'.join(details))
            field.configure(state='disabled',yscrollcommand=scroll.set)
        upscale_file = values.get('upscale_file')
        if upscale_file:
            name = next((name for key,name in UPSCALERS.items() if key in self.available_upscalers and
                         any(Path(spec['path']).name.casefold()==upscale_file.casefold()
                             for spec in CAT.get(key,[]) if '/upscale_models/' in spec['path'])), None)
            height = next((label for label,px in sizes.FIXED_HEIGHTS.items() if px==values.get('output_height')), None)
            source = values['source_image']
            tk.Label(panel,text=tr('Nur Skalierung dokumentiert. Generierungsdaten können in der Eingabedatei „{}“ stehen.',source[:150]),
                     bg=PANEL,fg=MUTED,wraplength=480,justify='left').pack(anchor='w')
            if name:
                option('upscale',tr('Skalieren')+' · '+name)
            else:
                tk.Label(panel,text=upscale_file[:150],bg=PANEL,fg=MUTED).pack(anchor='w')
            if height:
                option('output_height',tr(height)+' · Lanczos')
            elif 'resize' in values:
                tk.Label(panel,text=values['resize'][:150],bg=PANEL,fg=MUTED).pack(anchor='w')
        if size:
            size_label=tr('Grundgröße')+f' · {size[0]} × {size[1]}'
            size_box=option('size',size_label)
            def sync_size(*_):
                key=model if model and checks['model'].get() else identity(MODELS,self.model.get())
                allowed=size in sizes_for(key)
                if not allowed:
                    checks['size'].set(False)
                set_control_state(size_box,'normal' if allowed else 'disabled')
            if model:
                checks['model'].trace_add('write',sync_size)
            sync_size()
        if values.get('glasses') and model in GLASSES_MODELS:
            option('glasses',tr('3D-Brille'))
        if 'seed' in values:
            option('seed',f"Seed · {values['seed']}")
        else:
            tk.Label(panel,text=tr('Kein eindeutiger Seed'),bg=PANEL,fg=MUTED).pack(anchor='w')
        for key,label in (('positive','Positiv'),('negative','Negativ')):
            if key not in values:continue
            text=values[key]
            option(key,tr(label) if text else tr('{} · leer',tr(label)))
            if text:
                row=ttk.Frame(panel)
                row.pack(fill='both',expand=True,pady=self.px(ui.HALF_CONTROL))
                field=tk.Text(row,bg=SECONDARY_BG,fg=TEXT,relief='flat',bd=0,highlightthickness=0,
                              padx=8,pady=4,font=('Segoe UI',10),height=6 if key=='positive' else 4,
                              width=68,wrap='word')
                scroll=ttk.Scrollbar(row,command=field.yview)
                scroll.pack(side='right',fill='y')
                field.pack(fill='both',expand=True)
                field.insert('1.0',text)
                field.configure(state='disabled',yscrollcommand=scroll.set)
        def apply():
            selected={key for key,var in checks.items() if var.get()}
            if not selected:return
            if 'model' in selected:
                previous = self.prompt_model
                self.model.set(MODELS[model])
                self.prompt_model=model
                if 'size' not in selected and previous != model:
                    self.switch_model_size(previous,model)
                self.sync_model()
            if 'glasses' in selected and self.prompt_model in GLASSES_MODELS:
                self.glasses.set(True)
            if 'size' in selected:
                self.size_explicit=True
                self.format.set(f'{size[0]} × {size[1]}')
            if 'upscale' in selected or 'output_height' in selected:
                self.method.set(PROCEDURES[1])
                if 'upscale' in selected:
                    self.final_up.set(name)
                if 'output_height' in selected:
                    self.height.set(height)
            if 'seed' in selected:
                self.seed.set(str(values['seed']))
            for key,field in (('positive',self.prompt),('negative',self.negative)):
                if key in selected:self.put_text(field,values[key])
            if 'positive' in selected:
                self.prompt_tab.set('Positiv')
                self.switch_prompt()
            self.settings['input_folder']=str(path.parent)
            self.refresh()
            if not self.busy:
                self.status.set(tr('Einstellungen übernommen · {}',path.name))
            dialog.destroy()
        actions=tk.Frame(panel,bg=PANEL)
        actions.pack(fill='x',pady=(self.px(ui.GAP_CONTROL), 0))
        if checks:
            DialogButton(actions,text=tr('Übernehmen'),command=apply,style='Input.TButton').pack(side='right')
        DialogButton(actions,text=tr('Abbrechen'),command=dialog.destroy,style='Input.TButton').pack(side='right',padx=self.px(ui.HALF_CONTROL))
        dialog.bind('<Escape>',lambda _:dialog.destroy())
        dialog.update_idletasks()
        ui.place_dialog(dialog, 'png')
        dialog.deiconify()
        dialog.grab_set()
        dialog.focus_set()
        return dialog

    def reuse_seed(self):
        if self.last_seed is not None:self.seed.set(str(self.last_seed))

    def downloads(self):
        self.preloader.open()

    def start_clicked(self):
        if self.busy:
            self.abort_queue()
            self.append_button.state(['disabled'])
            self.pending_preview=None
            self.preview_after=0.0
            self.start.state(['disabled'])
            self.soft_stop.state(['disabled'])
            self.status.set(tr('Abbruch läuft …'))
        else:
            self.submit(self.single_upscale())

    def prepare(self,store,keys):
        with store.queue_missing(keys, store.approved_paths):
            return App._prepare_files(self, store, keys)

    def _prepare_files(self,store,keys):
        files={}
        for k in keys:
            if k in RUNTIMES.values():
                store.runtime(k)
                if UNIX_RUNTIME and not self.native_verified:
                    store.verify_compute(k)
                    self.native_verified=True
                elif not UNIX_RUNTIME and k==RUNTIMES[AMD] and not self.amd_verified:
                    store.verify_amd()
                    self.amd_verified=True
                continue
            paths=store.ensure(k)
            if k == 'schnell':
                roles = ('flux_model', 'flux_clip', 'flux_text', 'flux_vae')
                files.update(zip(roles, paths, strict=True))
            elif k in NEW_ROLES:
                files.update(zip(NEW_ROLES[k],paths,strict=True))
            elif k in DISTILLED:
                family = 'z' if k in Z_MODELS else 'flux'
                files.update(zip((family+'_model',family+'_text',family+'_vae'),paths,strict=True))
            elif k.endswith('_hires'):
                files['signature_first'],files['siax']=paths
            elif k in ('dmd','glasses','lcm','detail_sam','detail_foot'):files[k]=paths[0]
            elif k in MODELS or k=='dream_checkpoint':files['checkpoint']=paths[0]
            elif k=='esrplus':files.update(zip(('esrplus2','esrplus4'),paths,strict=True))
            elif k=='detail_face_hand':
                files['detail_face'],files['detail_hand'] = paths
            elif k=='detailer':
                files['detail_runtime'] = store.detail_runtime(self.runtime_key, paths)
            elif k=='vosr':
                # Store resolves individual files. Keep the upstream bundle together.
                root=paths[0].parents[2]
                if not all(p.is_relative_to(root/'vosr2/VOSR2') for p in paths):
                    raise ValueError(tr('Die VOSR-Dateien müssen zusammen im Ordner models/vosr2/VOSR2 liegen.'))
                files['vosr_root']=root
            elif k in ('seedvr','seedvr7'):
                files['seed_model' if k=='seedvr' else 'seed_model7'],files['seed_vae']=paths
            elif k=='kandinsky':
                files['kandinsky_root']=paths[0].parent
                files['sr_tools']=store.sr_tools()
            elif k in UPSCALERS:files[k]=paths[0]
        return files

    def height_label(self, choice):
        if choice != WORK_SIZE:
            return tr(choice)
        width, height = map(int, self.format.get().split(' × '))
        return 'Hires · {} × {}'.format(*hires_size(self.method.get(),width,height))

    def single_upscale(self):
        return bool(self.base and 'model' not in self.base[1] and self.method.get() == PROCEDURES[1])

    def upscale_size(self, source=None, choice=None):
        if source is None:
            if self.single_upscale():
                source = (self.variant_image or self.base_image).size
            else:
                source = tuple(map(int,self.format.get().split(' × ')))
        return output_size(self.method.get(), choice or self.height.get(), *source, self.side_pixels.get())

    def upscale_error(self, source=None, *, choice=None):
        try:
            self.upscale_size(source,choice)
        except ValueError as exc:
            return str(exc)
        return ''

    def height_hint(self, choice):
        if self.method.get() not in BASE_METHODS and choice != WORK_SIZE:
            def describe(label, source):
                try:
                    dest = '{} × {} px'.format(*self.upscale_size(source,choice))
                except ValueError as exc:
                    dest = str(exc)
                return f'{tr(label)} · {source[0]} × {source[1]} px → {dest}'
            source = tuple(map(int,self.format.get().split(' × ')))
            if self.single_upscale():
                return describe('Skalieren',(self.variant_image or self.base_image).size)
            hint = describe('Start',source)
            if self.base:
                other = self.variant_image.size if self.scale_variant() else self.base_image.size
                if other != source or self.scale_variant():
                    hint += '\n' + describe('Variante berechnen',other)
            return hint
        width, height = map(int, self.format.get().split(' × '))
        size = '{} × {} px'.format(*output_size(self.method.get(), choice, width, height, self.side_pixels.get()))
        if choice == WORK_SIZE:
            return tr('In der Auflösung der Verfeinerung speichern · {}', size)
        return tr('Die Höhe ist fest. Die Breite ergibt sich aus dem Seitenverhältnis · {}', size)

    def method_hint(self, method):
        width, height = map(int, self.format.get().split(' × '))
        if method == LCM_BASE:
            return tr('LCM generiert das Grundbild in 6 Schritten. Der Negativprompt hat keine Wirkung.')
        if method in LCM_HIRES:
            return self.method_hint(ordinary_method(method)) + ' ' + tr('LCM: 6 + {} Schritte. Der Negativprompt hat keine Wirkung.', LCM_REFINE_STEPS[ordinary_method(method)])
        if method == TURBO_BASE:
            return tr('DMD2 beschleunigt die Generierung. Das Grundbild entsteht in 8 Schritten.')
        if method == PROCEDURES[0]:
            return tr('Das Grundbild wird direkt mit {} × {} px gespeichert.', width, height)
        choice = self.height.get()
        if method==PROCEDURES[1]:
            if choice not in sizes.CHOICES:
                choice=sizes.UHD
            try:
                source = (self.variant_image or self.base_image).size if self.single_upscale() else (width,height)
                dimensions=output_size(method,choice,*source,self.side_pixels.get())
                target='{} × {} px'.format(*dimensions)
            except ValueError as exc:
                return str(exc)
            if dimensions == source:
                return tr('Bei {} direkt speichern.',target)
            if dimensions[0] <= source[0] and dimensions[1] <= source[1]:
                return tr('Lanczos verkleinert das Bild auf {}.',target)
            return tr('{} vergrößert das Bild auf {}.', self.final_up.get(), target)
        if choice == WORK_SIZE and method not in HIRES_SIZES:
            choice = '2160 px Höhe'
        try:
            dimensions = output_size(method, choice, width, height, self.side_pixels.get())
        except ValueError as exc:
            return str(exc)
        working = hires_size(method, width, height)
        enlarge = enlarges(working, dimensions)
        final = self.final_up.get() if enlarge else 'Lanczos'
        target = '{} × {} px'.format(*dimensions)
        if method == ULTIMATE:
            work_w, work_h = working
            hint = tr('Mit {0} auf {1} × {2} px skalieren und kachelweise verfeinern.', self.up.get(), work_w, work_h)
            if dimensions == working:
                return hint + ' ' + tr('Bei {} direkt speichern.', target)
            return hint + ' ' + tr('Ausgabe mit {} · {}', final, target)
        if method == SIGNATURE:
            checkpoint = self.model.get().split(' · ')[0]
            first = ORIGINAL_HIRES[identity(MODELS,self.model.get())].first
            hint = tr('Für ein persönliches Projekt entwickelt. Bei {} vergrößert {} das Grundbild auf die doppelte Breite und Höhe. Nach der Verfeinerung des ganzen Bildes folgt der Kacheldurchgang mit Siax auf die dreifache Breite und Höhe.',checkpoint,first)
            if dimensions == working:
                return hint + ' ' + tr('Bei {} direkt speichern.',target)
            return hint + ' ' + tr('Ausgabe mit {} · {}',final,target)
        if method in (SD15_PIXEL, PROCEDURES[2]):
            work_w, work_h = working
            primary = self.up.get() if work_h > height else 'Lanczos'
            if dimensions == working:
                return tr('Mit {} auf {} skalieren, verfeinern und direkt speichern.',primary,target)
            if enlarge:
                return tr('Mit {} auf {} × {} px skalieren und verfeinern, dann mit {} auf {} vergrößern.',primary,work_w,work_h,self.final_up.get(),target)
            return tr('Mit {} auf {} × {} px skalieren und verfeinern, dann mit Lanczos auf {} verkleinern.',primary,work_w,work_h,target)
        if method == LATENT_TWO_PASS:
            w, h = working
            hint = tr('Zwei aufwendige Durchgänge im Latentraum verfeinern Details erst bei 1,5-facher Größe und dann bei {} × {} px. Das dauert länger als bei Hires Fix · Latent.',w,h)
            if dimensions == working:
                return hint + ' ' + tr('Bei {} direkt speichern.',target)
            return hint + ' ' + tr('Ausgabe mit {} · {}', final,target)
        if method in HIRES_SIZES and dimensions == working:
            if method == TURBO:
                return tr('DMD2 generiert in 8 Schritten. Bei {} in 4 Schritten verfeinern und direkt speichern.',target)
            return tr('Im Latentraum auf {} vergrößern, verfeinern und direkt speichern.',target)
        w,h = working
        if method == TURBO:
            return tr('DMD2 generiert in 8 Schritten. Latent auf {} × {} px vergrößern und in 4 Schritten verfeinern. Ausgabe mit {} · {}', w,h,final,target)
        return tr('Im Latentraum auf {} × {} px vergrößern und dort verfeinern. Ausgabe mit {} · {}',w,h,final,target)

    def select_size(self, _event):
        w, h = sizes_for(identity(MODELS,self.model.get()))[self.formatbox.current()]
        self.size_explicit=True
        self.format.set(f'{w} × {h}')

    def output_height(self, size=None):
        return 0 if self.method.get() in BASE_METHODS else self.upscale_size(size)[1]

    def detail_tooltip(self, region):
        action = tr('Erkannte Füße lokal nachzeichnen.') if region == 'feet' else tr(
            'Erkannte Gesichter und Hände lokal nachzeichnen.')
        method = self.method.get()
        if method in BASE_METHODS:
            return action + ' ' + tr('Base speichert das Grundbild und eine verfeinerte Variante in gleicher Größe.')
        if method == PROCEDURES[1]:
            timing = tr('Die Korrektur erfolgt vor dem Skalieren.')
        elif method == SIGNATURE:
            timing = tr('Die Korrektur erfolgt im 2×-Zwischenbild vor dem Siax-Kacheldurchgang.')
        else:
            timing = tr('Die Korrektur erfolgt nach dem letzten Hires-Samplerschritt.')
        return ' '.join((action, timing, tr('Die fertige Variante enthält die Korrektur. Das Grundbild bleibt zum Vergleich erhalten.')))

    def scale_variant(self):
        return (self.method.get()==PROCEDURES[1] and self.variant is not None
                and (self.single_upscale() or self.variant[1]['method'] in (*HIRES_SIZES,PROCEDURES[2]) or
                     ((self.variant[1].get('detail') or self.variant[1].get('feet')) and self.variant[1]['method'] in BASE_METHODS
                      and not (self.detail.get() or self.feet.get()))))

    def variant_hint(self):
        if not self.base:
            if self.variant:
                return tr('Kein eindeutiges Grundbild im Ordner · Nur Ansicht')
            return tr('Zuerst ein Bild generieren oder öffnen.')
        if self.method.get() not in BASE_METHODS:
            error=self.upscale_error(self.variant_image.size if self.scale_variant() else self.base_image.size)
            if error:return error
        if self.scale_variant():
            dimensions = self.upscale_size(self.variant_image.size)
            if dimensions == self.variant_image.size:
                return tr('Bei {} direkt speichern.', '{} × {} px'.format(*dimensions))
            if dimensions < self.variant_image.size:
                return tr('Das gewählte Ergebnis mit Lanczos verkleinern. Für das Grundbild „Base“ auswählen.')
            return tr('Das gewählte Ergebnis vergrößern. Für das Grundbild „Base“ auswählen.')
        return tr('Ausgabe-Einstellungen auf das angezeigte Grundbild anwenden. Prompt und Seed stammen aus diesem Bild.')

    def refresh(self):
        self.info_button.configure(state='normal' if self.preview_selection is None and (self.variant or self.base) else 'disabled')
        exportable = self.base and ('model' in self.base[1] or self.variant)
        self.export_button.configure(state='normal' if exportable and not self.busy else 'disabled')
        self.embeddings.refresh()
        self.formatbox.set(SIZE_LABELS[self.format.get()])
        w,h=map(int,self.format.get().split(' × '))
        method=self.method.get()
        shared_targets = method not in BASE_METHODS
        single = self.single_upscale()
        if single:
            w,h = (self.variant_image or self.base_image).size
        for control in (self.detail_check,self.feet_check):
            if single or self.prompt_model not in DETAIL_MODELS or UNIX_RUNTIME:
                control.grid_remove()
            else:
                control.grid()
        other = (self.variant_image.size if self.scale_variant() else self.base_image.size) if self.base else None
        # Keep the same selector in place. Only its choices depend on the workflow.
        choices = sizes.CHOICES if shared_targets else tuple(sizes.FIXED_HEIGHTS)
        if method in HIRES_SIZES:
            choices += (WORK_SIZE,)
        if shared_targets and self.height.get() not in choices:
            self.height.set(sizes.UHD)
        if tuple(self.size_menu.choices) != choices:
            self.size_menu.clear_entries()
            for choice in choices:
                self.size_menu.add_choice(self.height_label(choice),choice,None,menu=self.size_menu)
            self.size_menu.update_marks()
        self.size_button.configure(text=self.height_label(self.height.get()))
        for choice, (menu,index) in self.size_menu.choices.items():
            usable = (not shared_targets or choice in sizes.CUSTOM or
                      not self.upscale_error((w,h), choice=choice) or
                      (other and not self.upscale_error(other, choice=choice)))
            menu.entryconfigure(index,label=self.height_label(choice),state='normal' if usable else 'disabled')
        for widget in (self.side_entry,self.side_unit):
            if shared_targets and self.height.get() in sizes.CUSTOM: widget.grid()
            else: widget.grid_remove()
        error=self.upscale_error() if shared_targets else ''
        target=0 if error else self.output_height()
        if not self.busy:
            ui.action(self.start, "start")
            self.start.configure(text=tr('Skalieren' if single else 'Start'),state='disabled' if error else 'normal')
        if self.busy:
            self.append_button.configure(state='normal' if self.series and not self.cancel.is_set() else 'disabled')
        ordinary = ordinary_method(method)
        separate_output = method in (*HIRES_SIZES,PROCEDURES[2])
        if target or shared_targets:
            self.scaling.grid()
        else:
            self.scaling.grid_remove()
        up_label = 'Upscaler'
        if ordinary in (SD15_PIXEL,ULTIMATE,PROCEDURES[2]):
            up_label = 'Hires-Upscaler'
        self.up_label.configure(text=tr(up_label))
        for control in (self.up_label,self.upbox):
            if ordinary in (SIGNATURE,*LATENT_METHODS):
                control.grid_remove()
            else:
                control.grid()
        for control in (self.final_label,self.final_box):
            if separate_output:
                control.grid(pady=(self.px(ui.GAP_LABEL), 0) if ordinary in (SD15_PIXEL, ULTIMATE, PROCEDURES[2]) else (0, 0))
            else:
                control.grid_remove()
        self.height_label_widget.grid()
        self.size_row.grid()
        self.look_controls.update_image()
        a,b=self.upscale_size() if shared_targets and not error else target_size(w,h,target)
        self.summary.set(error or tr('Ausgabe  {} × {} px', a, b))
        can_apply = bool(self.base and self.base[1].get('model') in self.available_models and (target or shared_targets or ((self.detail.get() or self.feet.get()) and self.base[1]['model'] in DETAIL_MODELS)) and method in methods_for(self.base[1]['model'])
                         and (method!=SIGNATURE or self.base[1]['model']==identity(MODELS,self.model.get())))
        needs_up = uses_upscaler(method,w,h,target,a)
        needs_output = separate_output and enlarges(hires_size(method,w,h),(a,b))
        variant_text=tr('Variante berechnen')
        if can_apply:
            extend=self.scale_variant()
            source_size=other
            if shared_targets and self.upscale_error(source_size):
                can_apply = False
            else:
                bw,bh=self.upscale_size(source_size) if shared_targets else target_size(*source_size,self.output_height(source_size))
                needs_up |= uses_upscaler(method,*source_size,bh,bw)
                needs_output |= separate_output and enlarges(hires_size(method,*source_size),(bw,bh))
                label='Variante berechnen · {} × {}'
                if extend:
                    if (bw,bh) != source_size:
                        label='Variante verkleinern · {} × {}' if (bw,bh)<source_size else 'Variante vergrößern · {} × {}'
                variant_text=tr(label,bw,bh)
        # Keep every row in place, including the empty preview and the first render.
        self.apply.configure(text=variant_text,
                             state='normal' if can_apply and not self.busy else 'disabled')
        self.inactive_output.set(tr('Direkt speichern') if (a,b)==hires_size(method,w,h) else 'Lanczos')
        pure_auto = method == PROCEDURES[1] and not needs_up and not error
        if pure_auto:
            self.inactive_output.set(tr('Direkt speichern') if (a,b) == (w,h) else 'Lanczos')
        primary = self.final_up if method == PROCEDURES[1] else self.up
        self.up_menu.set_selection(primary)
        self.upbox.configure(textvariable=self.inactive_output if pure_auto else primary,
                             state='normal' if needs_up and (not self.busy or self.series) else 'disabled')
        self.final_box.configure(textvariable=self.final_up if needs_output else self.inactive_output,
                                 state='normal' if needs_output and (not self.busy or self.series) else 'disabled')
        self.seed_button.configure(state='normal' if self.last_seed is not None else 'disabled')
        for widget in (self.zoom_button,self.fit_button):
            widget.configure(state='normal' if self.base or self.variant else 'disabled')
        # Showing the scaling rows changes the requested form height without
        # resizing the canvas window. Recompute its scroll region after layout.
        self.win.after_idle(self.fit_sidebar)
        index = self.history.current() if self.preview_selection is None else self.preview_selection
        available = len(self.results)>1
        self.prev_button.configure(state='normal' if available and index>0 else 'disabled')
        self.next_button.configure(state='normal' if available and 0<=index<len(self.results)-1 else 'disabled')
        self.history.configure(state='readonly' if available else 'disabled')

    @contextmanager
    def gpu_for_inference(self, *, image, event, status):
        if self.active_compute != NVIDIA:
            # The assistant uses CPU or NVIDIA, so there is no shared GPU here.
            check(event)
            yield
            return
        waiting = ('Bild bereit · Warte auf die Antwort der Prompt-Assistenz …' if image
                   else 'Warte auf die laufende Bildberechnung …')
        with exclusive('image-and-chat-gpu', event, on_wait=lambda: status(tr(waiting))):
            if image:
                self.assistant_runtime.stop(device='cuda')
            else:
                self.engine.stop()
            check(event)
            yield

    def reset_append_feedback(self):
        if self.append_feedback_timer is not None:
            self.win.after_cancel(self.append_feedback_timer)
            self.append_feedback_timer = None
        self.append_button.state(['!selected'])
        self.append_button.configure(text=tr('Auftrag anhängen'))

    def submit(self,reuse,*,prompts=None,append=False):
        if append:
            self.reset_append_feedback()

        def reject(reason):
            self.status.set(reason)
            if append:
                messagebox.showinfo(tr('Auftrag nicht angehängt'), reason, parent=self.win)

        if self.closing:
            return
        if reuse and not self.base:
            return reject(tr('Zuerst ein Bild generieren oder öffnen.'))
        if self.busy and not append:
            return
        if append and (not self.series or self.cancel.is_set()):
            return reject(tr('Zum Anhängen muss eine Serie laufen oder pausiert sein.'))
        if reuse:
            recipe=dict(self.base[1]);base_path=self.base[0]
            if self.single_upscale():
                recipe.update(seed=0, positive='', negative='')
            if self.scale_variant():
                base_path=self.variant[0]
                recipe.update(width=self.variant_image.width,height=self.variant_image.height,
                              source_method=self.variant[1]['method'],original_base=self.base[0].name)
        else:
            subject=prompts[0] if prompts else self.prompt.get('1.0','end-1c')
            if not subject.strip():
                self.prompt_tab.set('Positiv');self.switch_prompt();self.prompt.focus_set()
                return reject(tr('Bitte einen positiven Prompt eingeben.'))
            key=identity(MODELS,self.model.get())
            value=self.seed.get().strip()
            seed=parse_seed(value)
            if value and seed is None:
                messagebox.showerror('Seed',tr('Der Seed muss eine ganze Zahl von 0 bis {} sein.', MAX_SEED),parent=self.win)
                return
            w,h=map(int,self.format.get().split(' × '))
            neg='' if key in DISTILLED else self.negative.get('1.0','end-1c')
            recipe=dict(model=key,checkpoint=MODELS[key],width=w,height=h,seed=seed,subject=subject,positive=subject,negative=neg)
            if self.glasses.get() and key in GLASSES_MODELS:
                recipe['glasses']=True
            base_path=None
        seeds=[recipe['seed']] if reuse else variation_seeds(seed,self.variant_count)
        subjects=tuple(prompts or [recipe['positive']])
        jobs=[(i,subject,current_seed) for i,subject in enumerate(subjects,1) for current_seed in (variation_seeds(None,self.variant_count) if prompts and seed is None else seeds)]
        method=self.method.get()
        single = reuse and self.single_upscale()
        if not single:
            if recipe.get('model') not in self.available_models:
                return reject(tr('Dieses Modell ist auf dieser Plattform noch nicht freigegeben.'))
            if method not in methods_for(recipe['model']):
                return reject(tr('Das gewählte Verfahren ist für dieses Modell nicht verfügbar.'))
        source_size=recipe['width'],recipe['height']
        try:
            exact=self.upscale_size(source_size) if method not in BASE_METHODS else None
        except ValueError as exc:
            return reject(str(exc))
        height=exact[1] if exact else self.output_height(source_size)
        supported = recipe.get('model') in DETAIL_MODELS and not UNIX_RUNTIME
        detail, feet = self.detail.get() and supported, self.feet.get() and supported
        has_variant = bool(height or detail or feet)
        refine=method in (PROCEDURES[2],*HIRES_SIZES)
        if method in (TURBO,TURBO_BASE) and not reuse:recipe['base_pass']='dmd'
        if method in LCM_METHODS and not reuse:recipe['base_pass']='lcm'
        ordinary = ordinary_method(method)
        up=identity(UPSCALERS, (self.final_up if method == PROCEDURES[1] else self.up).get())
        keys=[self.runtime_key]
        if detail or feet:
            keys.append('detailer')
        if detail:
            keys.extend(('detail_face_hand', 'detail_sam'))
        if feet:
            keys.append('detail_foot')
        if not reuse or refine or detail or feet:
            keys.append('dream_checkpoint' if recipe['model']=='dream' else recipe['model'])
            keys.extend(sorted(active_embeddings(recipe['negative'])))
            if use_glasses(recipe):keys.append('glasses')
        if method in (TURBO,TURBO_BASE):keys.append('dmd')
        if method in LCM_METHODS:keys.append('lcm')
        if method==SIGNATURE:keys.append(recipe['model']+'_hires')
        elif method not in LATENT_METHODS and up!='lanczos' and uses_upscaler(method,recipe['width'],recipe['height'],height,exact[0] if exact else 0):keys.append(up)
        final_up = None
        if method in (*HIRES_SIZES, PROCEDURES[2]):
            final_up = output_scaler(method,*source_size,exact,
                                     identity(UPSCALERS,self.final_up.get()))
            if final_up and final_up!='lanczos' and final_up not in keys:
                keys.append(final_up)
        applied_up = None
        if ordinary == PROCEDURES[2]:
            applied_up = up if uses_upscaler(method,*source_size,height) else 'lanczos'
        elif ordinary in (SD15_PIXEL, ULTIMATE) or (method == PROCEDURES[1] and up in keys):
            applied_up = up
        missing=[k for k in keys if (not runtime_ready(k) if k==self.runtime_key else
                 any(not available_path(spec) for spec in CAT[k]))]
        overlapping=set(missing)
        if overlapping.intersection(('dream_checkpoint','BadDream','UnrealisticDream')):
            overlapping.add('dream')
        if self.preloader.active and overlapping.intersection(self.preloader.keys):
            messagebox.showinfo(tr('Modelldownloads'),tr('Dateien für dieses Verfahren werden bereits vorab geladen.'),parent=self.win)
            return
        pending = {}
        if missing:
            try:
                pending = {path: size for key in missing for path, size in inspect_files(key).items()}
            except (OSError, ValueError) as exc:
                messagebox.showerror(tr('Modelldownloads'), str(exc), parent=self.win)
                return
            shared = {}
            native_approved = False
            if append and self.series:
                for job in (self.series, *self.waiting):
                    for path, size in job.approved.items():
                        shared[path] = max(size, shared.get(path, -1))
                    native_approved |= job.native_runtime_approved
            rows = download_view.component_rows({path: size for path, size in pending.items()
                                                 if size > shared.get(path, -1)})
            if UNIX_RUNTIME and self.runtime_key in missing and not native_approved:
                rows.append(('ComfyUI · Python', None))
            if rows and not download_view.confirm(self.win, rows, self.language):
                return
        job_keys=tuple(dict.fromkeys([*keys,*sorted(overlapping-set(keys))]))
        look=None if single else self.look_controls.armed()
        input_image=(self.variant_image or self.base_image) if single else None
        output = self.output
        source = (self.base, self.base_image) if reuse else (None, None)
        def process(store, series):
            store.approve_extra = lambda path, size: self.approve_extra_download(path, size, store.event)
            store.approved_paths = pending
            files=self.prepare(store,keys)
            with self.gpu_for_inference(image=True, event=self.cancel, status=store.status):
                render(store, files, series)

        # Keep published intermediate files across a retry of the same image.
        saved_base = saved_variant = None
        def render(store, files, series):
            nonlocal saved_base, saved_variant
            self.engine.start(files,store.status,self.cancel,ultimate=method == ULTIMATE)
            names={key:p.name for key,p in files.items()}
            def preview(im):self.events.put(('preview',(im,preview_size)))
            for offset in range(series.completed, len(jobs)):
                index,subject,current_seed = jobs[offset]
                n = offset + 1
                check(self.cancel)
                if n>1:
                    self.events.put(('next_image',None))
                current=dict(recipe,seed=current_seed,subject=subject,positive=subject)
                if prompts:current.update(prompt_index=index, prompt_count=len(subjects),prompt_variation=(n-1)%len(seeds)+1)
                if not reuse:current.update(variation=n,variation_count=len(jobs))
                report = store.status
                def node_status(msg,percent):self.events.put(('node_status',(msg,percent)))
                base = saved_base or base_path
                if base is None:
                    report(tr('Grundbild wird generiert …'))
                    graph=base_graph(current,names)
                    preview_size=(current['width'],current['height'])
                    base,elapsed=self.engine.render(graph,current,output,node_status,preview,self.cancel)
                    saved_base = base
                    self.events.put(('base',(base,current,elapsed)))
                if saved_variant is not None:
                    result, variant = saved_variant
                elif has_variant:
                    check(self.cancel)
                    inputfile=self.engine.input/(uuid.uuid4().hex+'.png')
                    try:
                        if input_image is not None:
                            input_image.save(inputfile,format='PNG')
                        elif reuse or method not in (SIGNATURE,*LATENT_METHODS):
                            shutil.copyfile(base,inputfile)
                        report(tr('{} wird vorbereitet …', tr(METHOD_NAMES[method])))
                        graph=output_graph(dict(current,detail=detail,feet=feet),inputfile.name,names,up,height,refine,method=method,fresh=not reuse,
                                           final_upscaler=final_up,upscale_target=exact)
                        variant=dict(current,source=base.name,method=method,upscaler=applied_up,height_output=height)
                        if method == PROCEDURES[1] and exact == source_size:
                            variant['direct'] = True
                        if detail:
                            variant['detail']=True
                        if feet:
                            variant['feet']=True
                        if final_up:
                            variant['final_upscaler']=final_up
                        preview_size=exact or target_size(current['width'],current['height'],height)
                        result,elapsed=self.engine.render(graph,variant,output,node_status,preview,self.cancel)
                        saved_variant = result, variant
                        self.events.put(('variant',(result,variant,elapsed)))
                    finally:
                        inputfile.unlink(missing_ok=True)
                if look:
                    report(tr('LUT wird angewendet …'))
                    original=base.with_name(current.get('original_base',base.name))
                    graded=export_variant(result if has_variant else base,original,output,
                                          variant if has_variant else current,look,self.cancel)
                    self.events.put(('variant',graded))
                saved_base = saved_variant = None
                series.completed = n
                self.events.put(('queue_progress',None))
                if self.stop_after.is_set():
                    break
        series = Series(recipe.get('checkpoint') or tr('Einzelbild'), subjects[0], len(jobs),
                        job_keys, source, process, approved=pending,
                        native_runtime_approved=UNIX_RUNTIME and self.runtime_key in missing)
        # Consent dialogs run a nested Tk loop. The previous series may have finished.
        if self.closing:
            return
        if append and self.cancel.is_set():
            return reject(tr('Die Warteschlange wurde abgebrochen.'))
        self.persist()
        if self.busy:
            self.waiting.append(series)
            self.update_queue()
        else:
            self.start_series(series)
        if append:
            self.append_button.state(['selected'])
            self.append_button.configure(text=tr('✓ Angehängt'))
            self.append_feedback_timer = self.win.after(2000, self.reset_append_feedback)

    def run(self,work, *, after_work=None, play_sound=False, source=None):
        self.after_work = after_work
        self.play_on_finish = play_sound
        # A selection change must never change the source of a running job.
        self.job_source = source if source is not None else (self.base, self.base_image)
        self.follow_latest = True
        self.busy=True;self.cancel.clear()
        if self.assistant is not None:
            self.assistant.update_generate_button()
        self.embeddings.refresh()
        self.look_controls.update_image()
        self.stop_after.clear()
        self.soft_stop.configure(text=tr('Nach Bild pausieren'), state='normal' if self.series else 'disabled')
        if self.series is None:
            self.started_at=monotonic()
        # A valid variant can run even if the new base cannot be enlarged.
        ui.action(self.start, "danger")
        self.start.configure(text=self.abort_label(), state='normal')
        for widget,_ in self.controls:
            if not self.series or widget in (self.language_button,self.compute_button,self.open_image_button):
                set_control_state(widget,'disabled')
        if self.series:
            self.refresh()
        self.apply.configure(state='disabled')
        self.export_button.configure(state='disabled')
        self.status.set(tr('Modelldateien werden geprüft …'))
        self.progress.set(None)
        def worker():
            try:
                work(Store(lambda msg:self.events.put(('status',msg)),self.cancel,lambda value:self.events.put(('progress',value))))
                self.events.put(('done','Gestoppt' if self.stop_after.is_set() else 'Fertig'))
            except Cancelled:
                self.cancel.set()
                self.events.put(('done','Gestoppt'))
            except Exception as exc:
                TechnicalLog(ROOT/'logs/application.log').write(traceback.format_exc())
                self.events.put(('error',str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def approve_extra_download(self, path, size, cancel):
        answer = queue.Queue(maxsize=1)
        self.events.put(('extra_download', (path, size, cancel, answer)))
        while not cancel.is_set():
            try:
                return answer.get(timeout=.1)
            except queue.Empty:
                continue
        return False

    def drain(self):
        self.preloader.tick()
        if self.busy and self.started_at is not None and not self.queue_paused:
            seconds=int(monotonic()-self.started_at)
            self.elapsed.set(f'{seconds//60:02d}:{seconds%60:02d}')
        # A backlog of render events must not monopolize Tk's input loop,
        # particularly when ComfyUI is winding down after a cancellation.
        deadline=monotonic()+EVENT_DRAIN_SECONDS
        while monotonic()<deadline:
            try:kind,value=self.events.get_nowait()
            except queue.Empty:break
            if self.busy and self.cancel.is_set() and kind in ('status','node_status','progress','next_image','preview'):
                continue
            if kind == 'extra_download':
                path, size, cancel, answer = value
                approved = False
                try:
                    if not cancel.is_set():
                        title = 'Additional download' if self.language == 'en' else 'Zusätzlicher Download'
                        approved = messagebox.askyesno(title, f'{path} · {amount(size)}',
                                                       parent=self.win, language=self.language,
                                                       action=('Herunterladen', 'Download'))
                finally:
                    answer.put(approved)
                continue
            if kind=='status':
                self.status.set(tr(value))
                self.progress.set(None)
            elif kind=='node_status':
                message,percent=value
                self.status.set(message)
                self.progress.set(percent)
            elif kind=='progress':
                self.progress.set(value)
            elif kind=='next_image':
                # Only defer intermediate frames. The renderer and progress never wait.
                self.preview_after=monotonic()+SERIES_PREVIEW_SECONDS
            elif kind=='preview':
                if self.follow_latest:
                    self.pending_preview=value
            elif kind in ('base','variant'):
                self.pending_preview=None
                self.preview_after=0.0
                try:
                    picture = self.result_images.read(value[0])
                except OSError as exc:
                    if kind == 'base':
                        # Never associate the next variant with the previous base.
                        self.job_source = (None, None)
                    self.status.set(str(exc))
                    continue
                if kind == 'base':
                    self.accept_base(value, picture)
                else:
                    self.accept_variant(value, picture)
            elif kind == 'queue_progress':
                self.update_queue()
            elif kind in ('done','error'):
                self.pending_preview=None
                self.preview_after=0.0
                was_series = self.series is not None
                if self.series and self.advance_queue(kind, value):
                    continue
                if kind == 'done' and self.stop_after.is_set() and not self.cancel.is_set():
                    value = 'Fertig'
                self.append_button.state(['disabled'])
                self.busy=False
                if self.assistant is not None:
                    self.assistant.update_generate_button()
                self.job_source=None
                self.follow_latest=True
                for widget,state in self.controls:set_control_state(widget,state)
                self.display_result()
                self.schedule_preset_update()
                ui.action(self.start, "start")
                self.start.configure(text=tr('Start'),state='normal');self.job_keys=();self.update_seed_controls();self.refresh()
                if value == 'Fertig' and was_series:
                    self.status.set(tr('Fertig · {} · {}',
                        tr('1 Bild') if self.finished_images == 1 else tr('{} Bilder', self.finished_images),
                        tr('1 Auftrag') if self.finished_jobs == 1 else tr('{} Aufträge', self.finished_jobs)))
                elif value == 'Fertig':
                    self.status.set(tr('Fertig · {:.1f} s', monotonic() - self.started_at))
                else:
                    self.status.set(tr(value))
                self.progress.set(100 if value == 'Fertig' else 0)
                if self.closing:
                    continue
                if kind=='error':messagebox.showerror('Dreamhild',value)
                elif value=='Fertig' and self.after_work:
                    self.after_work()
                elif value=='Fertig' and self.play_on_finish and not self.cancel.is_set():
                    self.play_ready_sound()
        if self.pending_preview is not None and not self.cancel.is_set() and monotonic()>=self.preview_after:
            image, reference_size = self.pending_preview
            if self.preview_selection is None:
                self.preview_selection = self.history.current()
                self.history.set('')
                self.reference_button.grid_remove()
                self.view_title.configure(text=tr('Vorschau'))
                self.view_title.grid()
                self.compare_title.configure(text='')
                self.caption.set('')
                self.info_button.state(['disabled'])
            self.canvas.set_images(image, reference_size=reference_size)
            self.pending_preview=None
        if self.closing and not self.busy and not self.preloader.active:
            self.finish_close()
            return
        self.win.after(1 if not self.events.empty() else 70,self.drain)

    def play_ready_sound(self):
        try:
            import winsound
            winsound.PlaySound(str(RES/'assets/ready.wav'), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except (ImportError, OSError, RuntimeError):
            self.win.bell()

    def reference_variants(self):
        choices = {}
        if self.base is None:
            return choices
        pattern = variant_pattern(result_group(self.base[0]))
        for index, (base, variant) in enumerate(self.results):
            if variant and base == self.base:
                match = pattern.fullmatch(Path(variant[0]).name)
                choices[index] = int(match[1]) if match else variant[1].get('file_number', len(choices) + 1)
        return choices

    def reference_label(self, index, number):
        base, variant = self.results[index]
        label = self.result_label(base, variant, self.result_sizes[index])
        return label if 'file_number' in variant[1] else f'{number:02d} · {label}'

    def fit_reference_title(self, _event=None):
        title = fit_result_name(self.reference_title, self.reference_font.measure,
                                self.reference_button.winfo_width() - self.reference_inset)
        if self.reference_button.cget('text') != title:
            self.reference_button.configure(text=title)

    def update_reference_selector(self):
        variants = self.reference_variants()
        if self.base and len(variants) >= 2:
            title = 'Base'
            if self.reference_index is not None:
                title = self.reference_label(self.reference_index, variants[self.reference_index])
            self.reference_title = title
            self.fit_reference_title()
            self.view_title.grid_remove()
            self.reference_button.grid(row=0, column=0, sticky='ew')
        else:
            self.reference_button.grid_remove()
            self.view_title.grid()

    def fill_reference_menu(self):
        self.reference_menu.clear_entries()
        base = self.base
        self.reference_choice.set('' if self.reference_index is None else str(self.reference_index))
        self.reference_menu.add_choice('Base', '', lambda:self.select_reference(base, None), menu=self.reference_menu)
        for index, number in self.reference_variants().items():
            label = self.reference_label(index, number)
            self.reference_menu.add_choice(label, str(index), lambda i=index:self.select_reference(base, i),
                                           menu=self.reference_menu)
        self.reference_menu.update_marks()

    def reference_matches_result(self, index):
        if index is None:
            return self.variant is None
        return self.variant is not None and self.results[index][1][0] == self.variant[0]

    def select_reference(self, base, index):
        if (self.preview_selection is not None or base != self.base
                or (index is not None and index not in self.reference_variants())):
            return
        try:
            image = None
            if index is not None:
                result = self.results[index][1]
                image = self.variant_image if result == self.variant else self.result_images.read(result[0])
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            messagebox.showerror(tr('Ergebnis öffnen'), str(exc), parent=self.win)
            return
        self.reference_index, self.reference_image = index, image
        self.pending_preview = None
        if self.busy:
            self.follow_latest = False
        self.display_result()
        self.look_controls.update_image()

    def display_result(self, *, reset=False):
        if self.preview_selection is not None:
            if self.history.current() < 0 and 0 <= self.preview_selection < len(self.results):
                self.history.current(self.preview_selection)
            self.preview_selection = None
        if self.reference_index is not None and self.results[self.reference_index][0] != self.base:
            self.reference_index = self.reference_image = None
        if self.reference_image is not None:
            right = None if self.reference_matches_result(self.reference_index) else self.variant_image or self.base_image
            self.canvas.set_images(self.reference_image, right, reset=reset)
        elif self.base is None:
            self.canvas.set_images(self.variant_image, reset=reset)
        else:
            self.canvas.set_images(self.base_image, self.variant_image, reset=reset)
        self.show_caption()

    def show_caption(self):
        self.update_reference_selector()
        if not self.base:
            if self.variant:
                self.view_title.configure(text=tr('Variante'))
                self.caption.set(tr('Kein eindeutiges Grundbild im Ordner · Nur Ansicht'))
            else:
                self.view_title.configure(text=tr('Vorschau'))
                self.caption.set('')
            return
        self.view_title.configure(text='Base')
        recipe = self.base[1]
        if 'model' not in recipe:
            self.view_title.configure(text=tr('Einzelbild'))
            self.caption.set(f"{self.base[0].name} · {recipe['width']} × {recipe['height']} px")
            return
        parts = [f"Base {recipe['width']} × {recipe['height']}", f"Seed {recipe['seed']}"]
        if self.base[2] is not None:
            parts.append(f'{self.base[2]:.1f} s')
        self.caption.set(' · '.join(parts))

    def close(self):
        if self.closing:return
        if self.busy or self.preloader.active:
            if not messagebox.askyesno('Dreamhild',tr('Laufende Aufträge beenden und das Fenster schließen?'),parent=self.win, language=self.language, action=('Beenden und schließen', 'Stop and close')):
                return
            self.closing=True
            self.abort_queue()
            self.preloader.abort()
            self.status.set(tr('Wird beendet …'))
            return
        self.finish_close()

    def finish_close(self):
        if self.assistant is not None:
            self.assistant.shutdown(save_session=not self.restart_requested)
        self.assistant_runtime.stop()
        if not self.restart_requested:
            self.persist()
        self.engine.stop()
        # Destruction can flush queued Configure and idle callbacks after
        # a sibling has already gone away, including on an immediate restart.
        self.closing = True
        self.win.destroy()

def main():
    windows_dpi.enable_dpi()
    win=tk.Tk()
    win.withdraw()
    if sys.platform.startswith("linux"):
        win.update_idletasks()
    win.attributes("-alpha", 0.0)
    if sys.platform == "win32":
        win.iconbitmap(default=str(RES/"assets/dreamhild.ico"))
        set_program_icon(win)
    (ROOT/'work').mkdir(exist_ok=True)
    lock=(ROOT/'work/app.lock').open('a+b');lock.seek(0)
    try:
        if sys.platform=='win32':
            import msvcrt
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(),fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        win.withdraw();messagebox.showinfo('Dreamhild',tr('Dreamhild ist bereits geöffnet.'));win.destroy();return
    try:
        while run_window(win):
            win = tk.Tk()
            win.withdraw()
            if sys.platform.startswith("linux"):
                win.update_idletasks()
            win.attributes("-alpha", 0.0)
    finally:
        lock.close()


def run_window(win):
    app=App(win)
    win.update_idletasks()
    win.deiconify()
    win.update()
    if sys.platform.startswith("linux"):
        if not win.winfo_viewable():
            win.wait_visibility()
        painted = tk.BooleanVar(master=win)
        win.after_idle(lambda: win.after(32, painted.set, True))
        win.wait_variable(painted)
        win.update_idletasks()
    if win.tk.call("info", "commands", str(win)):
        win.update_idletasks()
        ui.fit_initial_position(win)
        win.attributes("-alpha", 1.0)
    if '--queue-display-check' in sys.argv:
        from queue_package_check import check_queue_display
        win.after(250,lambda: check_queue_display(app))
    if '--queue-package-check' in sys.argv:
        from queue_package_check import check_package
        win.after(250,lambda: check_package(app, SIZE_LABELS, 2 if '--short-series' in sys.argv else 20))
    failures = []
    if '--smoke-test' in sys.argv:
        def smoke():
            # Exercise the actual packaged controls, including the language menu.
            win.update_idletasks()
            buttons = (app.compute_button, app.profilebox, app.language_button)
            for button in buttons:
                assert str(button.cget('style')) == 'Header.TMenubutton'
                assert button.winfo_width() >= button.winfo_reqwidth()
            for left, right in zip(buttons, buttons[1:]):
                assert right.winfo_x() - left.winfo_x() - left.winfo_width() == app.px(ui.GAP_CONTROL)
            languages = win.nametowidget(str(app.language_button.cget('menu')))
            for option in ('background', 'foreground', 'activebackground', 'activeforeground'):
                assert str(languages.cget(option)) == str(app.compute_menu.cget(option))
            # Exercise the actual comparison widget in the extracted package.
            from types import SimpleNamespace
            view = app.canvas
            with Image.new('RGB', (480, 320), 'gray') as pixels:
                view.set_images(pixels, pixels, reset=True)
                view.zoom, view.center, view.divider = 1.75, (.4, .6), .25
                win.update_idletasks()
                for widget, state in ((app.prompt, 0), (view, 4), (view, 8)):
                    assert app.look_controls.key_press(SimpleNamespace(widget=widget, keysym="z", state=state)) is None
                    assert not view.actual
                event = SimpleNamespace(widget=view, keysym='z', state=0)
                for _ in range(2):
                    assert app.look_controls.key_press(event) == 'break'
                assert view.actual and view.center == (.5, .5)
                app.look_controls.key_release(event)
                released = tk.BooleanVar(win)
                win.after(45, released.set, True)
                win.wait_variable(released)
                assert not view.actual and (view.zoom, view.center) == (1.75, (.4, .6))
                x, y = view.coords('handle')
                event = SimpleNamespace(x=x + 3, y=y)
                view.press(event)
                assert view.divider == .25
                view.double_click(event)
                assert view.divider == .5 and view.zoom == 1.75
                win.update_idletasks()
                view.press(event)
                win.update_idletasks()
                view.double_click(event)
                assert view.zoom == 1.0 and not view.actual
                view.set_images(None, reset=True)
                win.update_idletasks()
            from looks import Look, apply_look
            assert len(catalog())==50
            assert EXAMPLES.keys()==MODELS.keys()
            # The bundled presets and prompt pairs must be available in a fresh
            # executable even though no JSON files are shipped in user folders.
            for name,preset in BUILTIN_PRESETS.items():
                menu,index=app.profile_menu.choices[preset_key(name)]
                menu.invoke(index)
                assert app.state()==preset
            menu,index=app.profile_menu.choices[preset_key('Standard')]
            menu.invoke(index)
            for name,pair in BUILTIN_PROMPTS.items():
                app.prompts_menu.invoke(tr(name))
                assert app.state()['prompt']==pair['prompt'] and app.state()['negative']==pair['negative']
            menu.invoke(index)
            assert app.examples_menu.index('end')==2
            with Image.new('RGB',(16,16),'gray') as pixels:
                assert apply_look(pixels, Look(next(iter(catalog())),100)).size==pixels.size
            app.method.set(PROCEDURES[2]);app.refresh()
            assert app.height.get()=='2160 px Höhe' and '3157' in app.summary.get()
            app.method.set(PROCEDURES[0])
            app.downloads()
            assert any(isinstance(c,tk.Toplevel) for c in win.winfo_children())
            for c in win.winfo_children():
                if isinstance(c,tk.Toplevel):c.destroy()
            (ROOT/'work').mkdir(exist_ok=True)
            (ROOT/'work/smoke-ok').write_text(VERSION)
            app.close()
        # Tk normally logs callback exceptions and keeps waiting for input.
        # Fail an unattended package check immediately, including nested callbacks.
        def smoke_failure(kind, value, tb):
            failures.append(value.with_traceback(tb))
            win.quit()
        win.report_callback_exception = smoke_failure
        win.after(250, smoke)
    win.mainloop()
    if failures:
        raise failures[0]
    return app.restart_requested


if __name__=='__main__':
    from contextlib import redirect_stderr, redirect_stdout
    prepare_technical_logs(ROOT/'logs')
    with TechnicalLog(ROOT/'logs/application.log') as log, redirect_stdout(log), redirect_stderr(log):
        try:
            main()
        except Exception:
            TechnicalLog(ROOT/'logs/launcher_error.log').write(traceback.format_exc())
            if '--smoke-test' in sys.argv:
                raise
            owner = tk._default_root
            if owner is None:
                owner = tk.Tk()
                owner.withdraw()
            if sys.platform == "win32":
                owner.iconbitmap(default=str(RES/"assets/dreamhild.ico"))
            messagebox.showerror('Dreamhild', 'Start fehlgeschlagen. Details in logs/launcher_error.log.', parent=owner)
            raise
