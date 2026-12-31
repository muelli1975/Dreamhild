"""Stereo-Tools colors and TransCora widget states for the photo app."""
from language import tr
import tkinter as tk
from tkinter import font, ttk
import ui_standard



import customtkinter as ctk

APP_BG = '#111111'
SECONDARY_BG = '#181818'
PANEL_BG = '#202020'
HOVER_BG = '#282828'
BORDER = '#333333'
TEXT = '#f2f2f2'
MUTED = '#b8b8b8'
DISABLED = '#727272'
GOLD = '#9c7c38'
GOLD_LIGHT = '#c6a95e'
DIALOG_PADDING = 10
PREVIEW_BG = '#000000'


def fit_result_name(title, measure, width):
    if measure(title) <= width:
        return title
    if measure('…') > width:
        return ''
    low, high = 0, len(title)
    while low < high:
        mid = (low + high + 1) // 2
        if measure(title[:mid] + '…') <= width:
            low = mid
        else:
            high = mid - 1
    return title[:low].rstrip() + '…'


def attach_text_menu(field):
    """RestoRenate's editing menu, including keyboard access at the insertion point."""
    menu = tk.Menu(field, name='textmenu', tearoff=False, background=SECONDARY_BG,
                   foreground=TEXT, activebackground=HOVER_BG, activeforeground=TEXT,
                   disabledforeground=DISABLED)
    for label, action in [(tr('Ausschneiden'), '<<Cut>>'), (tr('Kopieren'), '<<Copy>>'), (tr('Einfügen'), '<<Paste>>')]:
        menu.add_command(label=label, command=lambda action=action: field.event_generate(action))
    menu.add_command(label=tr('Alles auswählen'), command=lambda: field.tag_add('sel', '1.0', 'end-1c'))

    def show(x, y):
        editable = field.cget('state') != 'disabled'
        selected = bool(field.tag_ranges('sel'))
        menu.entryconfigure(0, state='normal' if editable and selected else 'disabled')
        menu.entryconfigure(1, state='normal' if selected else 'disabled')
        menu.entryconfigure(2, state='normal' if editable else 'disabled')
        field.focus_set()
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()
        return 'break'

    def at_cursor(_event):
        x, y, _, height = field.bbox('insert') or (0, 0, 0, 0)
        return show(field.winfo_rootx() + x, field.winfo_rooty() + y + height)

    field.bind('<Button-3>', lambda event: show(event.x_root, event.y_root))
    field.bind('<Shift-F10>', at_cursor)


def prompt_editor(parent, *, height, width):
    """Use one text editor for prompts and outgoing chat messages."""
    field = tk.Text(parent, height=height, width=width, wrap='word', undo=True,
                    bg=SECONDARY_BG, fg=TEXT, insertbackground=TEXT, relief='flat',
                    selectbackground=HOVER_BG, selectforeground=TEXT, highlightthickness=1,
                    highlightbackground=BORDER, highlightcolor=GOLD_LIGHT,
                    padx=7, pady=6, font=('Segoe UI', 10))
    field.grid(row=0, column=0, sticky='nsew')
    attach_text_menu(field)
    field.bind('<Tab>', 'tk::TabToWindow [tk_focusNext %W]\nbreak')
    field.bind('<Shift-Tab>', 'tk::TabToWindow [tk_focusPrev %W]\nbreak')
    field.bind('<ISO_Left_Tab>', 'tk::TabToWindow [tk_focusPrev %W]\nbreak')
    return field


def bind_editor_focus(window, editors):
    def leave_editor(event):
        # A mouse click on an editor must acquire its focus, even if Windows
        # has not yet delivered the focus change from the previous control.
        # Never clear focus based on that previous control in this case.
        if event.widget in editors:
            if str(event.widget.cget('state')) != 'disabled':
                event.widget.focus_set()
            return
        focused = window.focus_get()
        if focused in editors:
            window.focus_set()
    window.bind('<Button-1>', leave_editor, add='+')


class _CheckBox(ctk.CTkCheckBox):
    """Keep the original box and caption as one keyboard target."""
    _over = _focused = _space_down = False
    _release = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        label = self._text_label
        label.configure(takefocus=self.register(lambda _: int(self._state == 'normal')))
        label.bind('<FocusIn>', self._focus_in)
        label.bind('<FocusOut>', self._focus_out)
        label.bind('<KeyPress-space>', self._press_space)
        label.bind('<KeyRelease-space>', self._release_space)

    def _press_space(self, event):
        if self._release is not None:
            self.after_cancel(self._release)
            self._release = None
        if not self._space_down and self._state == 'normal':
            self._space_down = True
            self.toggle()
        return 'break'

    def _clear_space(self):
        self._space_down = False
        self._release = None

    def _release_space(self, event):
        if self._release is None:
            self._release = self.after_idle(self._clear_space)
        return 'break'

    def _focus_in(self, event):
        self._focused = True
        self._edge()
        # A tab into a scrolled catalogue must expose the entire checkbox.
        parent = self.master
        while parent is not None:
            if isinstance(parent, tk.Canvas) and parent.cget('scrollregion'):
                y = self.winfo_rooty() - parent.winfo_rooty()
                bottom = y + self.winfo_height() - parent.winfo_height()
                offset = min(y, 0) or max(bottom, 0)
                if offset:
                    upper, lower = parent.yview()
                    parent.yview_moveto(upper + offset*(lower-upper)/max(1,parent.winfo_height()))
            parent = parent.master

    def _focus_out(self, event):
        self._focused = self._space_down = False
        self._edge()

    def _on_enter(self, event=0):
        self._over = True
        self._edge()

    def _on_leave(self, event=0):
        self._over = False
        self._edge()

    def _draw(self, no_color_updates=False):
        super()._draw(no_color_updates)
        self._edge()

    def _edge(self):
        enabled = self._state == 'normal'
        color = self._fg_color if self._check_state else self._border_color
        if enabled and self._over and self._hover:
            color = self._hover_color
        color = self._apply_appearance_mode(color)
        canvas = self._canvas
        canvas.itemconfig('border_parts', fill=color, outline=color)
        canvas.delete('key_edge')
        if self._focused and enabled and not self._over:
            w = round(self._apply_widget_scaling(self._checkbox_width)) - 1
            h = round(self._apply_widget_scaling(self._checkbox_height)) - 1
            r = round(self._apply_widget_scaling(self._corner_radius))
            for line in ((r,0,w-r,0),(r,h,w-r,h),(0,r,0,h-r),(w,r,w,h-r)):
                canvas.create_line(*line, fill=GOLD_LIGHT, width=1, dash=(3,2), tags='key_edge')


def checkbox(parent, text, variable, command=None):
    return _CheckBox(parent, text=text, variable=variable, command=command,
                           bg_color=PANEL_BG, fg_color=GOLD, hover_color=GOLD_LIGHT,
                           border_color='#757575', checkmark_color=TEXT, text_color=TEXT,
                           text_color_disabled=DISABLED, corner_radius=4, font=('Segoe UI', 13))


def set_control_state(widget, state):
    if isinstance(widget, ctk.CTkCheckBox):
        widget.configure(state=state, fg_color=DISABLED if state == 'disabled' else GOLD,
                         hover_color=DISABLED if state == 'disabled' else GOLD_LIGHT)
    elif isinstance(widget, ttk.Entry) and not isinstance(widget, ttk.Combobox):
        # The spinbox chooses its text cursor only over the editable area.
        editable = state == 'normal' and not isinstance(widget, ttk.Spinbox)
        widget.configure(state=state, cursor=widget.tk.call('ttk::cursor', 'text' if editable else 'standard'))
    else:
        widget.configure(state=state)


def attach_tooltip(widget, text, *, wrap_to_screen=False):
    """Use the delayed tooltip treatment from StereoFine."""
    pending = None
    window = None

    def hide(_event=None):
        nonlocal pending, window
        if pending is not None:
            widget.after_cancel(pending)
            pending = None
        if window is not None:
            window.destroy()
            window = None

    def show():
        nonlocal pending, window
        pending = None
        message = text()
        if not message:
            return
        window = tk.Toplevel(widget)
        window.withdraw()
        window.overrideredirect(True)
        tk.Label(window, text=message, justify='left', bg=PANEL_BG, fg=TEXT, padx=10, pady=8,
                 wraplength=max(1, widget.winfo_screenwidth() - 30) if wrap_to_screen else 0).pack()
        window.update_idletasks()
        x = min(widget.winfo_rootx(), widget.winfo_screenwidth() - window.winfo_reqwidth())
        y = widget.winfo_rooty() + widget.winfo_height() + 6
        if y + window.winfo_reqheight() > widget.winfo_screenheight():
            y = widget.winfo_rooty() - window.winfo_reqheight() - 6
        window.geometry(f'+{max(0, x)}+{max(0, y)}')
        window.deiconify()

    def enter(_event=None):
        nonlocal pending
        hide()
        pending = widget.after(550, show)

    widget.bind('<Enter>', enter, add='+')
    for event in ('<Leave>', '<ButtonPress>', '<Unmap>', '<Destroy>'):
        widget.bind(event, hide, add='+')


def apply_theme(window):
    ctk.set_appearance_mode('dark')
    style = ttk.Style(window)
    style.theme_use('clam')
    style.configure('.', background=APP_BG, foreground=TEXT, font='TkDefaultFont',
                    bordercolor=BORDER, darkcolor=BORDER, lightcolor=BORDER)
    style.configure('TButton', background=SECONDARY_BG, foreground=TEXT, padding=(9, 5), focusthickness=1,
                    focuscolor=GOLD_LIGHT)
    style.map('TButton', background=[('disabled', SECONDARY_BG), ('active', HOVER_BG)],
              foreground=[('disabled', DISABLED)], bordercolor=[('disabled', BORDER), ('active', GOLD)],
              darkcolor=[('disabled', BORDER), ('active', GOLD)], lightcolor=[('disabled', BORDER), ('active', GOLD)])
    style.configure('Primary.TButton', background=SECONDARY_BG, foreground=GOLD_LIGHT,
                    bordercolor=GOLD, darkcolor=GOLD, lightcolor=GOLD)
    style.map('Primary.TButton', background=[('disabled', SECONDARY_BG), ('active', GOLD_LIGHT)],
              foreground=[('disabled', DISABLED), ('active', APP_BG)],
              bordercolor=[('disabled', BORDER), ('active', GOLD_LIGHT)],
              darkcolor=[('disabled', BORDER), ('active', GOLD_LIGHT)],
              lightcolor=[('disabled', BORDER), ('active', GOLD_LIGHT)])
    style.configure('TMenubutton', background=SECONDARY_BG, foreground=TEXT, arrowcolor=GOLD_LIGHT)
    style.map('TMenubutton', background=[('active', HOVER_BG)], foreground=[('disabled', DISABLED)],
              bordercolor=[('active', GOLD)])
    for input_style in ('Input.TButton', 'Input.Primary.TButton', 'Input.TMenubutton'):
        style.configure(input_style, padding=(5, 2))
    style.configure('Prompt.Input.TMenubutton', width=0, padding=(2, 2))
    info_font = ('Segoe UI Symbol', 16)
    # Match the neighbouring input buttons' height, allowing for the symbol font's line spacing.
    row_font = font.Font(root=window, font=style.lookup('Input.TButton', 'font'))
    symbol_font = font.Font(root=window, font=info_font)
    space = 4 + row_font.metrics('linespace') - symbol_font.metrics('linespace')
    top = space // 2
    if window.tk.call('tk', 'windowingsystem') == 'win32':
        # The Segoe UI Symbol circle sits just below the centre of its line box.
        top -= window.winfo_pixels('0.75p')
    style.configure('ResultInfo.Input.TButton', font=info_font, anchor='center',
                    padding=(5, top, 5, space - top))
    style.configure('TEntry', fieldbackground=SECONDARY_BG, foreground=TEXT, insertcolor=TEXT)
    style.map('TEntry', fieldbackground=[('disabled', SECONDARY_BG), ('readonly', SECONDARY_BG)],
              foreground=[('disabled', DISABLED), ('readonly', TEXT)])
    seed_border = [('disabled', BORDER), ('focus', GOLD_LIGHT), ('!focus', BORDER)]
    style.map('Seed.TEntry', bordercolor=seed_border, lightcolor=seed_border, darkcolor=seed_border)
    # Clam leaves the four corner pixels open and uses the widget background there.
    style.configure('Path.TEntry', background=PANEL_BG)
    style.map('Path.TEntry', background=[('readonly', PANEL_BG), ('disabled', PANEL_BG)])
    style.configure('TSpinbox', fieldbackground=SECONDARY_BG, background=HOVER_BG,
                    foreground=TEXT, insertcolor=TEXT, arrowcolor=GOLD_LIGHT)
    style.map('TSpinbox', fieldbackground=[('disabled', SECONDARY_BG)],
              foreground=[('disabled', DISABLED)], arrowcolor=[('disabled', DISABLED)])
    style.configure('TCombobox', fieldbackground=PANEL_BG, background=HOVER_BG, arrowcolor=GOLD_LIGHT)
    style.map('TCombobox', fieldbackground=[('disabled', PANEL_BG), ('readonly', PANEL_BG)],
              foreground=[('disabled', DISABLED), ('readonly', TEXT)], arrowcolor=[('disabled', DISABLED)],
              background=[('disabled', HOVER_BG), ('active', BORDER)],
              selectbackground=[('disabled', PANEL_BG), ('readonly', PANEL_BG)],
              selectforeground=[('disabled', DISABLED), ('readonly', TEXT)])
    # Target sizes and procedures use native grouped menus. Keep the combobox
    # field, padding and arrow, replacing only its editable area.
    def menu_layout(elements):
        for name, options in elements:
            if 'children' in options:
                options['children'] = list(menu_layout(options['children']))
            yield ('Menubutton.label' if name.endswith('textarea') else name), options
    style.layout('Target.TCombobox', list(menu_layout(style.layout('TCombobox'))))
    style.configure('Target.TCombobox', anchor='w', font='TkTextFont')
    ui_standard.control_colors(style, numbers=True)
    window.option_add('*TCombobox*Listbox.background', SECONDARY_BG)
    window.option_add('*TCombobox*Listbox.foreground', TEXT)
    window.option_add('*TCombobox*Listbox.selectBackground', HOVER_BG)
    window.option_add('*TCombobox*Listbox.selectForeground', TEXT)

    # TransCora's table inherits its border and header contours from clam.
    style.configure('Queue.TFrame', background=APP_BG)
    style.configure('Queue.Treeview', background=PANEL_BG, fieldbackground=PANEL_BG,
                    foreground=TEXT, rowheight=25, font='TkDefaultFont')
    style.map('Queue.Treeview', bordercolor=[('focus', BORDER)], background=[('selected', GOLD_LIGHT)],
              foreground=[('selected', APP_BG)])
    style.configure('Queue.Treeview.Heading', background=PANEL_BG, foreground=GOLD_LIGHT)
    style.map('Queue.Treeview.Heading', background=[('pressed', PANEL_BG), ('active', PANEL_BG)],
              relief=[('pressed', 'raised')])
    style.configure('TFrame', background=PANEL_BG)
    style.configure('TLabel', background=PANEL_BG, foreground=TEXT)
    style.layout('Mode.TRadiobutton', [('Radiobutton.border', {'sticky':'nswe','children':[
        ('Radiobutton.padding', {'sticky':'nswe','children':[('Radiobutton.label', {'sticky':''})]})]})])
    style.configure('Mode.TRadiobutton', background=SECONDARY_BG, foreground=MUTED,
                    padding=(4,5), relief='flat', borderwidth=1)
    style.map('Mode.TRadiobutton', background=[('active',HOVER_BG),('selected',HOVER_BG)],
              foreground=[('disabled',DISABLED),('selected',GOLD_LIGHT)],
              bordercolor=[('disabled',BORDER),('selected',GOLD)],
              lightcolor=[('disabled',BORDER),('selected',GOLD)],
              darkcolor=[('disabled',BORDER),('selected',GOLD)])

    # Colour only the outer edge. Keep the existing padding, hover and disabled states.
    for role in ('TButton', 'Primary.TButton', 'TMenubutton', 'TEntry',
                 'TSpinbox', 'TCombobox', 'Mode.TRadiobutton'):
        edge = style.map(role, 'bordercolor')
        style.map(role, bordercolor=[('focus', '!disabled', '!active', GOLD_LIGHT), *edge])
        if role == 'TEntry':
            for option in ('lightcolor', 'darkcolor'):
                bevel = style.map(role, option)
                style.map(role, **{option: [('focus', '!disabled', style.lookup(role, option)), *bevel]})
        if role.endswith(('TButton', 'TMenubutton')):
            # Hide the dotted inner mark without changing the size of the widget.
            style.map(role, focuscolor=[('focus', '!disabled', '!active',
                                          style.lookup(role, 'background', ('focus',)))])
