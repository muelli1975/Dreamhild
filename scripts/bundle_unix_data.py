"""Use the same verified model bundle and initial prompt as Windows."""
from pathlib import Path
import shutil
import sys
from threading import Event

source = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(source))
from preset_files import change_file
from prompting import START_PROMPT
from storage import Store, bundled_upscalers

root = Path(sys.argv[1])
change_file(root/'prompts', '.json', 'Fee im nächtlichen Wald',
            {'prompt': START_PROMPT, 'negative': ''}, existing=False)
for relative, model in bundled_upscalers(Store(print, Event())).items():
    destination = root/relative
    destination.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(model, destination)
