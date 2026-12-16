"""Portable Unix entry point; all data stays next to the unpacked application."""
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import runpy
import sys
import traceback

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE))
from technical_logs import TechnicalLog
from storage import ROOT

def main():
    with TechnicalLog(ROOT/'logs/application.log') as log:
        with redirect_stdout(log), redirect_stderr(log):
            try:
                runpy.run_path(str(CODE/'app.py'), run_name='__main__')
            except Exception:
                log.write(traceback.format_exc())
                return 1
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
