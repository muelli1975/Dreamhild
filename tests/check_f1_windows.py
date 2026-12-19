"""Open F1 in the packaged application and capture its untouched opening layout."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import subprocess
import sys
import time

from PIL import ImageGrab


def main():
    executable, title, output = sys.argv[1:]
    executable = Path(executable).resolve()
    user = ctypes.windll.user32
    user.SetProcessDPIAware()
    user.FindWindowW.restype = wintypes.HWND
    user.GetForegroundWindow.restype = wintypes.HWND
    process = subprocess.Popen([executable], cwd=executable.parent)

    def wait_for(titles):
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Application exited with {process.returncode}")
            for name in titles:
                handle = user.FindWindowW(None, name)
                if handle and user.IsWindowVisible(handle):
                    return handle
            time.sleep(.1)
        raise RuntimeError(f"No visible window with title in {titles}")

    try:
        window = wait_for([title])
        user.ShowWindow(window, 9)
        user.SetForegroundWindow(window)
        time.sleep(.5)
        user.keybd_event(0x70, 0, 0, 0)
        user.keybd_event(0x70, 0, 2, 0)
        guide = wait_for(["Bedienhilfe", "Controls"])
        # Wait for the transparent layout pass and the native compositor.
        time.sleep(.5)
        rect = wintypes.RECT()
        origin = wintypes.POINT()
        assert user.GetClientRect(guide, ctypes.byref(rect))
        assert user.ClientToScreen(guide, ctypes.byref(origin))
        # The close button and the client area must be clear of the taskbar.
        work = wintypes.RECT()
        assert user.SystemParametersInfoW(0x0030, 0, ctypes.byref(work), 0)
        assert work.left <= origin.x and work.top <= origin.y
        assert origin.x + rect.right <= work.right and origin.y + rect.bottom <= work.bottom, (
            origin.x, origin.y, rect.right, rect.bottom, work.right, work.bottom)
        image = ImageGrab.grab((origin.x, origin.y, origin.x + rect.right, origin.y + rect.bottom))
        assert len(image.convert("RGB").resize((100, 100)).getcolors(10000)) > 20
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)
        print(f"Packaged F1 opening: {image.width} x {image.height}")
    finally:
        process.terminate()
        process.wait(timeout=15)


if __name__ == "__main__":
    main()
