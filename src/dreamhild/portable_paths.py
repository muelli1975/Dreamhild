"""Keep bundled resources independent of the current working directory."""
from pathlib import Path
import sys

CODE = Path(__file__).resolve().parent
FROZEN = getattr(sys, 'frozen', False)
RES = CODE if FROZEN or CODE.name == '_internal' else CODE.parents[1]
ROOT = Path(sys.executable).resolve().parent if FROZEN else (RES.parent if CODE.name == '_internal' else RES)
