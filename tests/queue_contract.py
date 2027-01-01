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

from offline import offline

packaged = "--package" in sys.argv
if packaged:
    import hashlib
    import os
    if not __debug__ or os.getenv("GH_TOKEN"):
        raise RuntimeError("Use the isolated package test desktop")
    sys.path.insert(0, str(Path("queue-support/tests").resolve()))
    from prompt_navigation import from_package
    from navigation_scales import build, exe
    assert build["app"] == "Dreamhild" and build["mode"] == "regular"
    with exe.open("rb") as binary:
        assert hashlib.file_digest(binary, "sha256").hexdigest() == build["exe_sha256"]
    with offline():
        from_package()
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/dreamhild'))
import windows_dpi
import app
from output_names import save_png
import queue_package_check as journey
import storage


def install_presets(root):
    from builtin_presets import BUILTIN_PRESETS
    presets = root / "presets"
    presets.mkdir()
    samples = {}
    for index, method in enumerate((app.LATENT, app.LATENT_TWO_PASS, app.TURBO)):
        # Dreamhild 1.0 recorded the final upscaler twice for these methods.
        name = f"Übernahme {index}"
        data = dict(BUILTIN_PRESETS["Standard"], method=method, seed=str(520 + index),
                    variants=2, prompt="blue lake", negative="fog",
                    hires_up=app.UPSCALERS["clear"], final_up=app.UPSCALERS["ultra"],
                    up=app.UPSCALERS["ultra"])
        path = presets / (name + ".json")
        original = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
        path.write_bytes(original)
        expected = data.copy()
        expected["up"] = expected.pop("hires_up")
        samples[name] = path, original, expected
    return samples


def check_presets(ui, root, samples):
    for name, (path, original, expected) in samples.items():
        key = app.preset_key(name, custom=True)
        menu, index = ui.profile_menu.choices[key]
        menu.invoke(index)
        ui.win.update()
        state = ui.state()
        assert state == expected, [k for k in state.keys() | expected.keys()
                                   if state.get(k) != expected.get(k)]
        assert ui.profile.get() == key
        saved = json.loads((root/"settings.json").read_text(encoding="utf-8"))
        assert saved["preset_selection"] == key
        assert path.read_bytes() == original
        print("PRESET RESTORED", name, state["method"], state["seed"], flush=True)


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
        if packaged:
            assert all(Path(sys.modules[name].__file__).resolve().is_relative_to(exe.parent)
                       for name in ("app", "storage", "queue_package_check", "output_names",
                                    "generation_queue", "preset_files", "dreamhild_workflows"))
            samples = install_presets(root)
        win = tk.Tk()
        ui = app.App(win)
        if packaged:
            check_presets(ui, root, samples)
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
        if packaged:
            assert all(path.read_bytes() == original for path, original, _ in samples.values())
            print("PACKAGED QUEUE", build["run"], build["exe_sha256"], flush=True)
        print("OFFLINE_QUEUE",result)


if __name__=="__main__":
    main()
