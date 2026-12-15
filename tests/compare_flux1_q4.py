"""Render the three catalog examples through Dreamhild's FLUX.1 workflow."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import threading

from PIL import Image, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import App
from dreamhild_workflows import base_graph
from engine import Engine
from seeds import png_values
from storage import CAT, CPU, ROOT, Store

parser = argparse.ArgumentParser()
parser.add_argument("quant", choices=("Q4_K_S", "Q4_K_M"))
args = parser.parse_args()
if args.quant == "Q4_K_M":
    name = "flux1-schnell-Q4_K_M.gguf"
    CAT["schnell"][0] = dict(
        path="models/diffusion_models/" + name,
        size=7441597472,
        sha256="d467bf8de2486dba276d0962363983424ca860a5161491e229ee42e897aeab1e",
        url="https://huggingface.co/unsloth/FLUX.1-schnell-GGUF/resolve/"
            "8c90c328734d443a0d7bbc2978611f4a2f90d37f/" + name,
    )
event = threading.Event()
store = Store(lambda msg: print(msg, flush=True) if " MB" not in msg else None, event)
store.runtime()
paths = App.prepare(None, store, ["schnell"])
examples = json.loads((ROOT / "assets/examples.json").read_text(encoding="utf-8"))["schnell"]
assert len(examples) == 3
dest = ROOT / "work" / "ab" / args.quant
dest.mkdir(parents=True, exist_ok=True)
engine = Engine(CPU)
try:
    engine.start(paths, print, event)
    for index, example in enumerate(examples, 1):
        recipe = dict(model="schnell", width=1536, height=1024, seed=42,
                      positive=example["prompt"], negative="")
        graph = base_graph(recipe, {key: path.name for key, path in paths.items()})
        print("Rendering", args.quant, index, flush=True)
        path, elapsed = engine.render(graph, recipe, ROOT / "work/qa",
                                      lambda msg, percent: print(msg, flush=True),
                                      lambda preview: None, event)
        with Image.open(path) as im:
            values = png_values(im.info)
            assert values["checkpoint"] == paths["flux_model"].name
            assert values["seed"] == 42 and values["positive"] == example["prompt"]
            assert im.size == (1536, 1024) and max(ImageStat.Stat(im.convert("RGB")).stddev) > 5
        shutil.copyfile(path, dest / f"{index}-{args.quant}.png")
        print("Saved", index, "in", elapsed, "seconds", flush=True)
finally:
    engine.stop()
