"""Observe the first and repeated F1 journey, isolated from package timing gates."""
from contextlib import contextmanager
import cProfile
from pathlib import Path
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
        folder = Path(self.enterContext(TemporaryDirectory()))
        for target in ('app.ROOT', 'prompt_assistant.ROOT'):
            self.enterContext(patch(target, folder))
        self.enterContext(patch('language._current', 'de'))
        self.enterContext(patch('app_dialogs.ActionDialog.wait_window',
                                side_effect=AssertionError('Unexpected modal dialog')))
        # Tcl retains callbacks registered on variables even after destroying
        # the window. Track only this fixture's registrations and remove them
        # after the measured interactions, before disposing of its interpreter.
        add_trace = tk.Variable.trace_add
        def unregister(variable, mode, token):
            if any(name == token for _,name in variable.trace_info()):
                variable.trace_remove(mode, token)
        def track(variable, mode, callback):
            token = add_trace(variable, mode, callback)
            self.addCleanup(unregister, variable, mode, token)
            return token
        self.enterContext(patch.object(tk.Variable, 'trace_add', track))
        errors = []
        with profile_stage('window'):
            root = tk.Tk()
            check_disposal(self, root)
            self.addCleanup(destroy_root, root)
            root.report_callback_exception = lambda _, ex, tb: errors.append(ex)
            root.withdraw()
            root.attributes('-alpha', 0)
            set_program_icon(root)
            app = App(root)
        with profile_stage('paint'):
            root.update_idletasks()
            root.deiconify()
            root.update()
            root.update_idletasks()
            root.attributes('-alpha', 1)
            root.update()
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
