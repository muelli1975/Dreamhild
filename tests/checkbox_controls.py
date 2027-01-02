"""Exercise CTk checkbox input, geometry and visible drawing state without running inference."""
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk

root = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root / "_internal" if (root / "_internal").is_dir() else root))
import theme
from theme import ctk


def color(canvas, part):
    # Read the actual image displayed on the CTk canvas.
    image = canvas.itemcget("indicator", "image")
    n = int(canvas.tk.call("image", "width", image))
    if part == "mark":
        points = ((x, y) for x in range(n//4, 3*n//4) for y in range(n//4, 3*n//4))
        rgb = max((canvas.tk.call(image, "get", x, y) for x, y in points), key=sum)
    else:
        rgb = canvas.tk.call(image, "get", 0 if part == "edge" else n//5, n//3)
    return "#%02x%02x%02x" % tuple(rgb)


def exercise(win, label, compact):
    frame = tk.Frame(win, bg=theme.PANEL_BG)
    frame.pack()
    before = ttk.Button(frame,text="1")
    before.pack()
    hidden = tk.Frame(frame)
    passive = theme.checkbox(hidden, label, tk.BooleanVar(win))
    passive._draw()
    assert color(passive._canvas, "edge") == "#757575"
    passive.select()
    assert color(passive._canvas, "edge") == theme.GOLD
    theme.set_control_state(passive, "disabled")
    assert color(passive._canvas, "edge") == "#333333"
    assert color(passive._canvas, "mark") == "#b8b8b8"
    theme.set_control_state(passive,"normal")
    passive.pack()
    var = tk.BooleanVar(win)
    events = []
    check = theme.checkbox(frame,label,var,lambda: events.append(var.get()))
    if compact:
        check.configure(height=24)
    check.pack()
    other = tk.Frame(frame)
    theme.checkbox(other,label,tk.BooleanVar(win)).pack()
    after = ttk.Button(frame,text="2")
    after.pack()
    win.update()
    field,box = check._text_label,check._canvas
    def geometry():
        return [(w.winfo_width(),w.winfo_height()) for w in (frame,check,field,box)]
    side = 24
    assert check.cget("corner_radius") == 2
    assert check.cget("checkbox_width") == check.cget("checkbox_height") == side
    initial = geometry()
    assert box.winfo_width() == box.winfo_height() == round(check._apply_widget_scaling(side))
    assert check.winfo_height() >= box.winfo_height()
    assert field.winfo_reqwidth() <= field.winfo_width(), (label,initial)
    assert before.tk_focusNext() is field and after.tk_focusPrev() is field, "hidden tab target"
    before.focus_force()
    win.update()
    before.event_generate("<Tab>")
    win.update()
    assert win.focus_get() is field and box.find_withtag("key_edge")
    assert color(box, "edge") == "#757575"
    for child in (field,box):
        child.event_generate("<Enter>")
        win.update()
        assert color(box, "fill") == theme.PANEL_BG
        assert color(box, "edge") == theme.GOLD_LIGHT
        child.event_generate("<Button-1>")
        win.update()
        assert var.get() and color(box, "fill") == theme.GOLD
        assert color(box, "edge") == theme.GOLD_LIGHT
        assert color(box, "mark") == theme.TEXT
        child.event_generate("<Leave>")
        win.update()
        assert color(box, "edge") == theme.GOLD
        field.focus_force()
        win.update()
        for _ in range(3):
            field.event_generate("<KeyPress-space>")
        field.event_generate("<KeyRelease-space>")
        win.update()
        assert not var.get() and color(box, "mark") == "#202020"
    assert events==[True,False]*2,events
    var.set(True)
    theme.set_control_state(check,"disabled")
    win.update()
    assert before.tk_focusNext() is after and after.tk_focusPrev() is before
    for child in (field,box):
        child.event_generate("<Enter>")
        child.event_generate("<Button-1>")
        win.update()
        assert color(box, "fill") == "#444444"
        assert color(box, "mark") == "#b8b8b8" and not box.find_withtag("key_edge")
        child.event_generate("<Leave>")
    assert events==[True,False]*2 and var.get() and geometry()==initial
    theme.set_control_state(check,"normal")
    after.focus_force()
    win.update()
    after.event_generate("<Shift-Tab>")
    win.update()
    assert win.focus_get() is field and box.find_withtag("key_edge")
    assert geometry()==initial
    frame.destroy()
    print("CHECKBOX",label,compact,initial,events,flush=True)


def scrolled(win):
    canvas=tk.Canvas(win,width=460,height=130,yscrollincrement=1,bd=0,highlightthickness=0)
    canvas.pack()
    content=tk.Frame(canvas)
    canvas.create_window(0,0,anchor="nw",window=content)
    controls=[theme.checkbox(content,str(i),tk.BooleanVar(win)) for i in range(20)]
    for control in controls:
        control.pack()
    win.update()
    canvas.configure(scrollregion=canvas.bbox("all"))
    for control in controls+list(reversed(controls)):
        control.focus_force()
        win.update()
        top=control.winfo_rooty()-canvas.winfo_rooty()
        assert 0<=top<=canvas.winfo_height()-control.winfo_height(), (top,canvas.yview())
    canvas.destroy()


def check_help(root):
    import ui_standard
    from language import configure_language
    from controls_help import GuidePanels
    for dpi in (96, 120, 144):
        root.tk.call('tk', 'scaling', dpi / 72)
        ui_standard.control_fonts(root)
        for language in ('de', 'en'):
            configure_language(language)
            dialog = tk.Toplevel(root)
            guide = GuidePanels(dialog)
            guide.pack(fill='both', expand=True)
            dialog.maxsize(2400, 1800)
            dialog.geometry(f'{guide.px(1016)}x{guide.px(580)}+0+0')
            root.update()
            # Reproduce the old Tk layout using the actual desktop font and label insets.
            line = guide.bold.metrics('linespace')
            old = tk.Label(dialog, text='F1', font=guide.bold, padx=0, borderwidth=0, highlightthickness=0)
            previous = old.winfo_reqheight() + 2 * max(2, round(line / 5))
            old.destroy()
            assert guide.columns == 2 and guide.rows
            pitches = []
            for key, action in guide.rows:
                assert key.winfo_rooty() + guide.bold.metrics('ascent') == (
                    action.winfo_rooty() + guide.text_font.metrics('ascent'))
                assert key.winfo_rootx() + key.winfo_width() + guide.px(16) - 1 <= action.winfo_rootx()
                assert action.winfo_rootx() + action.winfo_width() <= guide.canvas.winfo_rootx() + guide.canvas.winfo_width()
                row = key.grid_info()['row']
                pitch = key.master.grid_bbox(0, row, 1, row)[3]
                pitches.append(pitch)
                assert pitch >= guide.px(30)
                for label in (key, action):
                    assert label.winfo_height() >= label.winfo_reqheight()
            print('F1 METRICS', dpi, language, 'font', line, 'previous', previous,
                  'new', min(pitches), 'rows', len(pitches), 'wrapped', sum(p > guide.px(30) for p in pitches))
            assert abs(min(pitches) - 30 * dpi / 96) <= 1
            dialog.destroy()


win=tk.Tk()
theme.ui_standard.install(win)
win.geometry("800x600+0+0")
try:
    for size in (1,1.25,1.5):
        ctk.set_widget_scaling(size)
        for label in ("Gesichter und Hände verfeinern","Refine faces and hands"):
            for compact in (False,True):
                exercise(win,label,compact)
        scrolled(win)
    check_help(win)
finally:
    win.destroy()
print("CHECKBOX PASS 12 field cases, 120 focus positions")
