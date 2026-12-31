"""Observe the first and repeated F1 journey, isolated from package timing gates."""
from contextlib import contextmanager
import cProfile
import customtkinter as ctk
from pathlib import Path
from time import perf_counter
from tkinter import ttk
import ui_standard as ui
import pstats
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
from unittest import skipUnless
from unittest.mock import patch

from app import App, set_program_icon
from offline import OfflineTestCase
from tk_helpers import check_disposal, destroy_root


@contextmanager
def profile_stage(stage):
    # Cumulative costs overlap. Compare call counts and self time before
    # retesting uninstrumented executables on the same Windows desktop.
    with cProfile.Profile() as profile:
        yield
    stats = pstats.Stats(profile)
    for (path,line,func), (_,count,own,total,_) in sorted(
            stats.stats.items(), key=lambda item: -item[1][3])[:24]:
        print(f'STAGE {stage} {Path(path).name}:{line} {func} '
              f'calls={count} self_ms={own*1000:.2f} cumulative_ms={total*1000:.2f}')


@skipUnless(sys.platform == 'win32', 'Windows opening and first F1')
class FirstHelp(OfflineTestCase):
    def test_start_then_open_close_twice(self):
        self.open_window(True)

    def test_resolve_button_styles_before_mapping(self):
        self.open_window(True, wide=True)

    def test_warm_normal(self):
        self.open_window(True)

    def test_warm_prepared(self):
        self.open_window(True, wide=True)

    def open_window(self, early, wide=False):
        if wide:
            # Measure the cost of repeated 10px image draws without changing
            # the stock element minimum, its border or the pattern phase.
            tile = ui._tile
            create = ttk.Style.element_create
            def expanded(master, spec):
                src = tile(master,spec)
                dest = tk.PhotoImage(master=master,width=124,height=34)
                for x,a,w in ((0,0,2),(2,2,120),(12,122,2)):
                    for y,b,height in ((0,0,2),(2,2,30),(12,32,2)):
                        dest.tk.call(str(dest),'copy',str(src),'-from',x,y,
                                     min(x+min(w,10),14),min(y+min(height,10),14),
                                     '-to',a,b,a+w,b+height)
                return dest
            def fixed(style, name, kind, *args, **kwargs):
                if kind=='image' and name.startswith('Standard04.') and args[0].width()==124:
                    kwargs.update(width=14,height=14)
                return create(style,name,kind,*args,**kwargs)
            self.enterContext(patch.object(ui,'_tile',expanded))
            self.enterContext(patch.object(ttk.Style,'element_create',fixed))
        folder = Path(self.enterContext(TemporaryDirectory()))
        for target in ('app.ROOT', 'prompt_assistant.ROOT'):
            self.enterContext(patch(target, folder))
        self.enterContext(patch('language._current', 'de'))
        self.enterContext(patch('app_dialogs.ActionDialog.wait_window',
                                side_effect=AssertionError('Unexpected modal dialog')))
        # Widget destructors own their traces. Release only the remaining
        # application callbacks after destroy(), while Tcl is still alive.
        traces = []
        add_trace = tk.Variable.trace_add
        def unregister():
            while traces:
                variable, mode, token = traces.pop()
                if any(name == token for _,name in variable.trace_info()):
                    variable.trace_remove(mode, token)
        def track(variable, mode, callback):
            token = add_trace(variable, mode, callback)
            traces.append((variable, mode, token))
            return token
        self.enterContext(patch.object(tk.Variable, 'trace_add', track))
        errors = []
        started = perf_counter()
        with profile_stage('window'):
            root = tk.Tk()
            check_disposal(self, root)
            # A plain tk.Tk with CTk checkboxes does not unregister itself
            # from the process-wide CTk application and scaling registries.
            # Isolate them as in a fresh executable. Restore all previous state.
            for registry, attrs in (
                    (ctk.AppearanceModeTracker, dict(app_list=[], callback_list=[])),
                    (ctk.ScalingTracker, dict(window_widgets_dict={}, window_dpi_scaling_dict={}))):
                for key, value in dict(attrs, update_loop_running=False).items():
                    self.enterContext(patch.object(registry, key, value))
            self.addCleanup(unregister)
            self.addCleanup(destroy_root, root)
            root.report_callback_exception = lambda _, ex, tb: errors.append(ex)
            root.withdraw()
            root.attributes('-alpha', 0)
            set_program_icon(root)
            app = App(root)
        with profile_stage('paint'):
            if early:
                style = ttk.Style(root)
                for name in ('TButton', 'Input.TButton', 'Input.Primary.TButton', 'Append.Input.TButton',
                             'ResultInfo.Input.TButton', 'Prompt.Input.TMenubutton'):
                    ui._button_style(root, style, name, name.endswith('TMenubutton'))
            root.update_idletasks()
            drawn = perf_counter()
            late = []
            watch = root.bind('<<ThemeChanged>>', lambda e: late.append(str(e.widget)), add='+')
            root.deiconify()
            root.update()
            root.update_idletasks()
            mapped = perf_counter()
            root.attributes('-alpha', 1)
            root.update()
            visible = perf_counter()
            root.unbind('<<ThemeChanged>>', watch)
            print('OPENING', 'wide' if wide else 'normal', 'updates', len(late),
                  'before_map_ms', round(1000*(drawn-started)),
                  'map_ms', round(1000*(mapped-drawn)),
                  'show_ms', round(1000*(visible-mapped)),
                  'total_ms', round(1000*(visible-started)),
                  'layout',root.geometry(),app.start.winfo_geometry(),app.append_button.winfo_geometry())
        initial = root.geometry()
        # Changes to a global ttk style notify even the main window. A
        # dialog opening must not force the main form to redraw its theme.
        redraws = []
        root.bind('<<ThemeChanged>>', lambda e: redraws.append(str(e.widget)), add='+')
        sizes = []
        for stage in ('first_f1', 'second_f1'):
            with profile_stage(stage):
                app.help()
                root.update()
            dialog = app.controls_help
            self.assertTrue(dialog.winfo_viewable())
            self.assertEqual(dialog.attributes('-alpha'), 1.0)
            self.assertEqual(redraws, [])
            sizes.append((dialog.winfo_width(), dialog.winfo_height()))
            dialog.event_generate('<Escape>')
            root.update()
            self.assertFalse(dialog.winfo_exists())
            self.assertEqual(root.geometry(), initial)
        self.assertEqual(sizes[0], sizes[1])
        self.assertEqual(errors, [])
