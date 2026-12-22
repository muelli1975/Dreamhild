"""Capture the released TransCora window beside the tested Dreamhild dialog at native scale."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import subprocess
import sys
import time

from PIL import Image, ImageGrab


def capture(executable):
    user = ctypes.windll.user32
    user.SetProcessDPIAware()
    process = subprocess.Popen([str(executable)], cwd=executable.parent)
    handles = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @callback_type
    def visit(hwnd, _):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        title = ctypes.create_unicode_buffer(256)
        user.GetWindowTextW(hwnd, title, len(title))
        if pid.value == process.pid and user.IsWindowVisible(hwnd) and 'TransCora' in title.value:
            handles.append(hwnd)
        return True

    try:
        until = time.monotonic() + 60
        while not handles:
            if time.monotonic() >= until or process.poll() is not None:
                raise RuntimeError('TransCora main window did not appear')
            user.EnumWindows(visit, 0)
            time.sleep(.2)
        hwnd = wintypes.HWND(handles[0])
        user.ShowWindow(hwnd, 9)
        user.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 1 | 0x40)
        user.SetForegroundWindow(hwnd)
        time.sleep(2)
        ctypes.windll.dwmapi.DwmFlush()
        rect = wintypes.RECT()
        if not user.GetWindowRect(hwnd, ctypes.byref(rect)):
            raise ctypes.WinError()
        # The upper part contains the real title, toolbar, table headings and rows.
        return ImageGrab.grab((max(0, rect.left), max(0, rect.top),
                               min(rect.right, user.GetSystemMetrics(0)), min(rect.bottom, rect.top+420)))
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=20)


if __name__ == '__main__':
    executable, folder = map(Path, sys.argv[1:])
    reference = capture(executable.resolve()).convert('RGB')
    with Image.open(folder/'Dreamhild-Queue.png') as queue:
        sheet = Image.new('RGB', (queue.width+12+reference.width, max(queue.height, reference.height)), '#181818')
        sheet.paste(queue, (0,0))
        sheet.paste(reference, (queue.width+12,0))
        sheet.save(folder/'Dreamhild-TransCora-Warteschlange.png')
