"""Use the existing queue journey offline, substituting only the inference boundary."""
from contextlib import ExitStack
from pathlib import Path
import json
import sys
import tempfile
import threading
import tkinter as tk
from unittest.mock import patch
from PIL import Image, PngImagePlugin

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from offline import offline
import windows_dpi
import app
from output_names import save_png
import queue_package_check as journey
import storage


def main():
    windows_dpi.enable_dpi()
    with ExitStack() as context:
        root = Path(context.enter_context(tempfile.TemporaryDirectory()))
        context.enter_context(offline())
        for module in (app, storage, journey):
            context.enter_context(patch.object(module, "ROOT", root))
        context.enter_context(patch("prompt_assistant.ROOT", root))
        context.enter_context(patch("app_dialogs.ActionDialog.wait_window",
                                    side_effect=AssertionError("Unexpected modal dialog")))
        (root/"settings.json").write_text(json.dumps(dict(compute=storage.CPU,language="de")))
        if "--display" in sys.argv:
            folder = root/"work/queue-display"
            folder.mkdir(parents=True)
            sys.argv.append("--queue-display-check")
            win = tk.Tk()
            win.withdraw()
            app.run_window(win)
            if (folder/"error.txt").exists():
                raise AssertionError((folder/"error.txt").read_text(encoding="utf-8"))
            print("OFFLINE_DISPLAY",json.loads((folder/"result.json").read_text(encoding="utf-8")))
            return
        folder = root/"work/queue-check"
        folder.mkdir(parents=True)
        win = tk.Tk()
        ui = app.App(win)
        source = root/"generated.png"
        release = threading.Event()
        pause = ui.stop_after_current
        def request_pause():
            pause()
            release.set()
        ui.soft_stop.configure(command=request_pause)
        def render(graph, recipe, output, status, preview, cancel):
            assert release.wait(25), "The first item must still be running at append"
            assert recipe["model"]=="photon" and recipe["variation_count"]==2
            size = recipe["width"], recipe["height"]
            assert size==(192,128)
            image = Image.new("RGB",size,"#274658")
            image.paste("#fbc641",(20,20,90,60))
            # Make the pixels unique per seed, independent of the PNG metadata.
            image.putpixel((0, 0), (recipe["seed"] // 256, recipe["seed"] % 256, 91))
            meta = PngImagePlugin.PngInfo()
            meta.add_text("prompt",json.dumps(graph))
            image.save(source,pnginfo=meta)
            return save_png(source, output, recipe, size), .1
        context.enter_context(patch.object(ui,"prepare",return_value={
            "checkpoint": Path(storage.CAT["photon"][0]["path"])}))
        context.enter_context(patch.object(ui.engine,"start",return_value=None))
        context.enter_context(patch.object(ui.engine,"render",new=render))
        context.enter_context(patch.object(ui,"play_ready_sound"))
        context.enter_context(patch.object(app,"runtime_ready",return_value=True))
        context.enter_context(patch.object(app,"available_path",return_value=source))
        win.after(300,lambda:journey.check_package(ui,app.SIZE_LABELS,2,
                                                  backend="Offline PNG fixture, no inference"))
        win.mainloop()
        if (folder/"error.txt").exists():
            raise AssertionError((folder/"error.txt").read_text(encoding="utf-8"))
        result = json.loads((folder/"result.json").read_text(encoding="utf-8"))
        assert len(result["outputs"])==4
        outputs = sorted((folder / "output").glob("*.png"))
        assert len(outputs) == 4
        for path, (seed, _, _) in zip(outputs, result["outputs"], strict=True):
            with Image.open(path) as image:
                assert image.getpixel((0, 0)) == (seed // 256, seed % 256, 91), path
                assert image.getpixel((20, 20)) == (251, 198, 65), path
                assert image.getpixel((191, 127)) == (39, 70, 88), path
        print("OFFLINE_QUEUE",result)


if __name__=="__main__":
    main()
