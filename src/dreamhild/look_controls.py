"""Transient LUT preview and output controls for the comparison pane."""
import ui_standard as ui
import tkinter as tk
from tkinter import font, ttk

import customtkinter as ctk

from language import lut_label, tr
from looks import Look, catalog
from selection_menu import SelectionMenu
from slider_gestures import bind_slider_wheel, bind_slider_reset
from theme import BORDER, DISABLED, GOLD, GOLD_LIGHT, PANEL_BG, MUTED, TEXT, attach_tooltip, checkbox, set_control_state

SECTIONS = {
    'film': 'Farbfilm & Kameralooks', 'monochrome': 'Schwarzweiß & Tonung',
    'cinema': 'Kino-Looks', 'night': 'Nacht & Effekte',
    'retro': 'Retro & Labor', 'mood': 'Licht & Stimmung',
}


class LookControls:
    def __init__(self, app, parent, menu_colors):
        self.app = app
        self.view = app.canvas
        self.enabled = tk.BooleanVar(master=parent, value=False)
        self.keep = tk.BooleanVar(master=parent, value=False)
        self.kept_look = None
        pref = app.settings.get('lut')
        pref = pref if isinstance(pref, dict) else {}
        self.first_key = next(iter(catalog()))
        self.key = tk.StringVar(master=parent, value=self.first_key)
        amount = pref.get('strength')
        self.strength = tk.DoubleVar(master=parent, value=amount if type(amount) is int and 0 <= amount <= 100 else 100)
        self.hover = None
        self.hover_menu = None
        self.held = set()
        self.release_jobs = {}
        self.used_c = False
        self.available = False
        frame = self.frame = tk.Frame(parent, bg=PANEL_BG)
        frame.columnconfigure(1, weight=1)
        row = self.toggles = tk.Frame(frame, bg=PANEL_BG)
        row.grid(row=0, column=0, sticky='w')
        self.check = checkbox(row, tr('LUT anwenden'), variable=self.enabled, command=self.toggle_changed)
        self.check.grid(row=0, column=0, sticky='w', padx=(0, ui.GAP_CONTROL))
        self.keep_check = checkbox(row, tr('Beibehalten'), variable=self.keep, command=self.toggle_keep)
        self.keep_check.grid(row=0, column=1, sticky='w', padx=(0, ui.GAP_CONTROL))
        attach_tooltip(self.keep_check, lambda: tr('LUT und Stärke für weitere Bilder übernehmen.'))
        row = self.settings = tk.Frame(frame, bg=PANEL_BG)
        row.grid(row=0, column=1, sticky='ew')
        row.columnconfigure(2,weight=1)
        row.columnconfigure(3,weight=1)
        self.menu_colors = menu_colors
        # Keep the field's minimum size independent of the selected preset.
        self.picker = tk.Frame(row, bg=PANEL_BG)
        self.picker.grid(row=0, column=2, sticky='ew', padx=(0, ui.GAP_CONTROL))
        self.picker.pack_propagate(False)
        self.choose = ttk.Menubutton(self.picker, style='Input.TMenubutton')
        self.choose.pack(fill='both', expand=True)
        self.menu = None
        # Use StereoFine's LUT slider widget, range and colour treatment.
        self.slider = ctk.CTkSlider(row, from_=0, to=100, width=68, number_of_steps=100,
                                    variable=self.strength, command=self.set_strength, bg_color=PANEL_BG,
                                    fg_color=BORDER, progress_color=GOLD,
                                    button_color=GOLD_LIGHT, button_hover_color=GOLD_LIGHT)
        self.slider.grid(row=0, column=3, sticky='ew')
        self.value = ctk.CTkLabel(row, width=36, height=20, fg_color=PANEL_BG, anchor='e',
                                  text_color=TEXT, font=('Segoe UI', 13))
        self.value.grid(row=0, column=4, padx=(2, ui.GAP_CONTROL))
        self.save_button = ttk.Button(frame, text=tr('Variante mit LUT speichern'),
                                       command=app.create_lut_variant, style='Input.TButton')
        self.save_button.grid(row=0, column=2, sticky='e')
        frame.bind('<Configure>', self.fit_actions)
        bind_slider_wheel(self.slider, self.can_edit_strength, lambda ticks: self.step(5 * ticks))
        bind_slider_reset(self.slider, self.can_edit_strength, lambda: self.set_strength(100))
        app.win.bind('<KeyPress>', self.key_press, add='+')
        app.win.bind('<KeyRelease>', self.key_release, add='+')
        app.win.bind('<FocusOut>', self.check_focus, add='+')
        self.localize()

    def localize(self):
        self.check.configure(text=tr('LUT anwenden'))
        self.keep_check.configure(text=tr('Beibehalten'))
        previous = self.menu
        self.menu = SelectionMenu(self.choose, self.key, **self.menu_colors, postcommand=self.begin_menu)
        self.menu.bind('<Unmap>', self.end_menu)
        groups = {}
        section = 'film'
        for key, entry in catalog().items():
            section = entry.get('section', section)
            groups.setdefault(section, []).append((key, entry))
        for section, options in groups.items():
            group = tk.Menu(self.menu, **self.menu_colors)
            for key, entry in options:
                self.menu.add_choice(lut_label(entry), key, lambda k=key: self.select(k), menu=group)
            group.bind('<<MenuSelect>>', lambda event, g=group, opts=options: self.highlight(g, opts))
            group.bind('<Unmap>', lambda event, g=group: self.end_menu(event, g))
            self.menu.add_category(tr(SECTIONS[section]), group)
        self.menu.update_marks()
        self.choose.configure(menu=self.menu)
        if previous is not None:
            previous.destroy()
        picker_font = font.Font(self.choose, font=ttk.Style(self.choose).lookup(self.choose.cget('style'), 'font'))
        longest = max((lut_label(entry) for entry in catalog().values()), key=picker_font.measure)
        self.choose.configure(text=longest)
        self.picker.configure(width=self.choose.winfo_reqwidth(), height=self.choose.winfo_reqheight())
        self.refresh()
        self.frame.after_idle(self.fit_actions)

    def fit_actions(self, _event=None):
        width = self.frame.winfo_width()
        toggles = self.toggles.winfo_reqwidth()
        tools = self.settings.winfo_reqwidth()
        save = self.save_button.winfo_reqwidth()
        # The dropdown and strength slider share the full width in compact windows.
        compact = width < toggles + tools
        split = width < toggles + tools + save
        side = compact and width >= toggles + save
        layout = (compact, split, side)
        if getattr(self, '_layout', None) == layout:
            return
        self._layout = layout
        self.settings.grid_configure(row=int(compact), column=0 if compact else 1,
                                     columnspan=3 if compact else 1, pady=(ui.GAP_LABEL if compact else 0, 0))
        below = split and not side
        self.save_button.grid_configure(row=1+int(compact) if below else 0,
                                        column=0 if below else 2, columnspan=3 if below else 1,
                                        pady=(ui.GAP_LABEL if below else 0, 0))

    def look(self):
        return Look(self.key.get(), round(self.strength.get()))

    def armed(self):
        return self.look() if self.enabled.get() and round(self.strength.get()) else None

    def update_image(self):
        self.available = (self.app.base is not None and "model" in self.app.base[1]
                          and (not self.app.busy or not self.app.follow_latest))
        self.refresh()

    def clear(self):
        self.hover = self.hover_menu = None
        self.cancel_keys()
        self.enabled.set(False)

    def load_input(self, *, use_kept=True):
        self.key.set(self.first_key)
        self.set_look(self.kept_look if use_kept else None)

    def set_look(self, look):
        self.clear()
        if look is not None:
            self.key.set(look.key)
            self.strength.set(look.strength)
            self.enabled.set(True)

    def toggle_keep(self):
        self.kept_look = self.armed() if self.keep.get() else None

    def update_kept_look(self):
        if self.keep.get():
            self.kept_look = self.armed()

    def toggle_changed(self):
        self.update_kept_look()
        self.hover = self.hover_menu = None
        self.refresh()

    def begin_menu(self):
        self.hover = self.hover_menu = None

    def highlight(self, group, options):
        active = group.index('active')
        self.hover_menu = group
        self.hover = options[active][0] if active is not None else None
        self.refresh()

    def end_menu(self, _event, group=None):
        if group is None or self.hover_menu is group:
            self.hover = self.hover_menu = None
            self.refresh()

    def select(self, key):
        if key != self.key.get():
            self.key.set(key)
        self.hover = self.hover_menu = None
        self.update_kept_look()
        self.refresh()

    def set_strength(self, value):
        if self.can_edit_strength():
            self.strength.set(round(float(value)))
            self.update_kept_look()
            self.refresh()

    def step(self, amount):
        self.set_strength(max(0, min(100, round(self.strength.get()) + amount)))

    def can_edit_strength(self):
        return self.available and self.enabled.get()

    @staticmethod
    def is_text_input(widget):
        return isinstance(widget, (tk.Text, tk.Entry, ttk.Entry, ttk.Combobox, ttk.Spinbox, tk.Spinbox))

    def check_focus(self, _event=None):
        if self.held:
            self.view.after_idle(self.cancel_keys_if_unfocused)

    def cancel_keys_if_unfocused(self):
        focus = self.app.win.focus_get()
        if focus is None or focus.winfo_toplevel() is not self.app.win or self.is_text_input(focus):
            self.cancel_keys()

    def key_press(self, event):
        widget = event.widget
        if self.is_text_input(widget) or isinstance(widget, tk.Menu):
            return None
        key = event.keysym.lower()
        if pending := self.release_jobs.pop(key, None):
            self.view.after_cancel(pending)
        if event.state & 0x0c:  # Ctrl / Alt combinations belong to the application.
            return None
        if key == 'z' and self.view.left is not None:
            if key not in self.held:
                self.held.add(key)
                self.view.hold_detail()
            return 'break'
        if self.available and key == 'c':
            if key not in self.held:
                self.held.add(key)
                self.used_c = False
            return 'break'
        if self.available and 'c' in self.held and key in ('left', 'right', 'up', 'down'):
            self.used_c = True
            if not self.enabled.get():
                self.enabled.set(True)
            if key in ('left', 'right'):
                order = list(catalog())
                index = order.index(self.key.get()) + (1 if key == 'right' else -1)
                self.select(order[index % len(order)])
            else:
                self.step(5 if key == 'up' else -5)
            return 'break'
        if widget is self.view and key in ('left', 'right'):
            return self.view.nudge(-0.025 if key == 'left' else 0.025)
        return None

    def key_release(self, event):
        key = event.keysym.lower()
        if key not in self.held:
            return None
        if key not in self.release_jobs:
            # X11 can emit adjacent synthetic release/press events for a held key.
            self.release_jobs[key] = self.view.after(15, self.finish_release, key)
        return 'break'

    def finish_release(self, key):
        self.release_jobs.pop(key, None)
        self.held.discard(key)
        if key == 'z':
            self.view.release_detail()
        elif not self.used_c and self.available:
            self.enabled.set(not self.enabled.get())
            self.toggle_changed()

    def cancel_keys(self, _event=None):
        for job in self.release_jobs.values():
            self.view.after_cancel(job)
        self.release_jobs.clear()
        self.held.clear()
        self.view.release_detail()

    def refresh(self):
        active = self.available and self.enabled.get()
        state = 'normal' if active else 'disabled'
        set_control_state(self.check, 'normal' if self.available else 'disabled')
        set_control_state(self.keep_check, 'normal' if self.available else 'disabled')
        self.choose.configure(state=state, text=lut_label(catalog()[self.key.get()]))
        self.slider.configure(state=state, progress_color=GOLD if active else BORDER,
                              button_color=GOLD_LIGHT if active else DISABLED,
                              button_hover_color=GOLD_LIGHT if active else DISABLED)
        self.value.configure(text=f'{round(self.strength.get())} %', text_color=TEXT if active else DISABLED)
        self.save_button.configure(state='normal' if active and not self.app.busy and round(self.strength.get()) else 'disabled')
        strength = round(self.strength.get())
        look = Look(self.hover or self.key.get(), strength) if active and strength else None
        self.view.preview_look(look)
        caption = ''
        if self.app.preview_selection is None:
            if look:
                caption = tr('LUT-Vorschau')
            elif self.view.right is not None:
                caption = tr('Variante') if self.app.variant else 'Base'
        self.app.compare_title.configure(text=caption, fg=GOLD_LIGHT if look else MUTED)
