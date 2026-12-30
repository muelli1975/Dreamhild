"""Dispose of a test's own Tcl interpreter without leaving delayed callbacks."""
def destroy_root(root):
    for job in root.tk.splitlist(root.tk.call('after', 'info')):
        root.tk.call('after', 'cancel', job)
    root.destroy()
