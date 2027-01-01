"""Live Windows geometry sweep. Run each display scale in a fresh interpreter."""
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/dreamhild'))
from ui_display import scale, u
from offline import OfflineTestCase
from tk_helpers import destroy_root
from app import App, AMD, CPU
from dreamhild_workflows import method_groups, sizes_for


def rectangle(widget):
    return (widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_width(), widget.winfo_height())


def inside(parent, widget):
    x,y,w,h = rectangle(parent)
    a,b,c,d = rectangle(widget)
    return widget.winfo_ismapped() and x <= a and a+c <= x+w and y <= b and b+d <= y+h


def choose(menu, name):
    item,index = menu.choices[name]
    item.invoke(index)


class FormSweep(OfflineTestCase):
    def test_all_methods(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        for name in ('app.ROOT','prompt_assistant.ROOT'):
            self.enterContext(patch(name,folder))
        self.enterContext(patch('language._current','de'))
        self.enterContext(patch('app_dialogs.ActionDialog.wait_window',
                                side_effect=AssertionError('Unexpected modal dialog')))
        win = tk.Tk()
        self.addCleanup(destroy_root,win)
        errors = []
        win.report_callback_exception = lambda _,ex,tb: errors.append(ex)
        win.withdraw()
        app = App(win)
        self.assertEqual(win._display_dpi, dpi)
        app.active_compute = AMD
        app.compute.set(CPU)
        app.update_compute_label()
        win.deiconify()
        win.update()
        self.assertEqual(u.GetDpiForWindow(win.winfo_id()), dpi)
        panel = app.soft_stop.master.master
        canvas = next(w for w in panel.winfo_children() if isinstance(w,tk.Canvas))
        bar = next(w for w in panel.winfo_children() if isinstance(w,ttk.Scrollbar))
        form, = canvas.winfo_children()
        status, = app.progress.master.grid_slaves(row=0,column=1)
        for language in ('de','en'):
            app.change_language(language)
            win.update()
            for control in (app.info_button, app.zoom_button, app.fit_button):
                self.assertTrue(inside(win, control), (dpi, language, rectangle(control)))
                self.assertEqual(control.winfo_height(), app.history.winfo_height())
            self.assertEqual(app.info_icons[0].height(), round(18 * dpi / 96))
            self.assertIn('↻',app.compute_button.cget('text'))
            fixed = (win.winfo_width(), win.winfo_height())
            heights = []
            for key, name in app.available_models.items():
                choose(app.model_menu,name)
                for method in (m for _, group in method_groups(key) for m in group):
                    choose(app.method_menu,method)
                    win.update()
                    case = (dpi,language,key,method)
                    self.assertFalse(errors,case)
                    self.assertEqual(app.state()['model'],key,case)
                    self.assertEqual(app.state()['method'],method,case)
                    self.assertEqual(fixed,(win.winfo_width(),win.winfo_height()),case)
                    self.assertEqual(rectangle(app.start)[2:],rectangle(app.append_button)[2:],case)
                    for w in (status,app.start,app.append_button,app.compute_button,app.language_button,app.profilebox):
                        self.assertTrue(inside(win,w),(case,rectangle(win),str(w),rectangle(w)))
                    self.assertGreaterEqual(app.compute_button.winfo_width(),app.compute_button.winfo_reqwidth(),case)
                    heights.append((form.winfo_reqheight(), key, method, canvas.winfo_height()))
                    required, available = form.winfo_reqheight(), canvas.winfo_height()
                    region = tuple(map(int, canvas.tk.splitlist(canvas.cget('scrollregion'))))
                    metrics = case, required, available, region
                    self.assertEqual(bool(bar.winfo_ismapped()), required > available, metrics)
                    self.assertEqual(region[3], max(required, available), metrics)
                    if key == 'pony' and method == 'Hochskalieren und verfeinern':
                        print("PONY_SCROLL", metrics, bool(bar.winfo_ismapped()), flush=True)
                    app.prompt.focus_force()
                    win.update()
                    self.assertTrue(inside(canvas,app.prompt),(case, rectangle(canvas),rectangle(app.prompt)))
                    self.assertGreater(status.winfo_width(),100,case)
                    before = [rectangle(w) for w in (win,app.compute_button,app.start,app.append_button,status,app.prompt)]
                    win.update_idletasks()
                    self.assertEqual(before,[rectangle(w) for w in (win,app.compute_button,app.start,app.append_button,status,app.prompt)],case)
                for x,y in sizes_for(key):
                    size = f"{x} × {y}"
                    app.restore(dict(model=key, size=size, seed="215", variants=2, prompt="Flussufer"))
                    self.assertEqual(app.state()['size'],size,(key,size))
            print("FORM_MATRIX",dpi,language,len(app.available_models),len(heights),fixed,
                  "tallest",max(heights),"scrolling",sum(h>c for h,_,_,c in heights),flush=True)
        self.assertEqual(errors,[])


if __name__ == "__main__":
    dpi = int(sys.argv.pop(1))
    try:
        print("SET_DISPLAY", dpi, scale(dpi), flush=True)
        unittest.main()
    finally:
        scale(96)
