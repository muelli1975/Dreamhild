"""Dispose of a test's own Tcl interpreter without leaving delayed callbacks."""
import gc
import weakref


def check_disposal(case, root):
    # Test methods have their own interpreters. The next network fixture may
    # collect cycles on a worker, where a Tcl destructor would abort Python.
    ref = weakref.ref(root)
    def collect_on_owner():
        gc.collect()
        case.assertIsNone(ref(), 'A test retained its disposed Tk root')
    case.addCleanup(collect_on_owner)


def destroy_root(root):
    for job in root.tk.splitlist(root.tk.call('after', 'info')):
        root.tk.call('after', 'cancel', job)
    root.destroy()
