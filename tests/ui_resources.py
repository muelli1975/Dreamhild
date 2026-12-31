"""Measure the released and candidate programs on the same disposable desktop."""
from statistics import median
import psutil
from ui_windows import APP, VERSION, archive, exe, sha, out, scale, monitor, windows, u
from ui_evidence import checked, digest
from ui_ready import sample
from ui_review import box
from ui_actions import HELP
from pathlib import Path
import json
import subprocess
import time
import zipfile

from ui_evidence import describe
import sys
REFERENCE = '3135a6b9baf8134b0ef46e4b6e116a529c493aec51217a8fa6309002aeb5c1cb'


def wait(f, timeout=5):
    deadline = time.monotonic()+timeout
    while time.monotonic()<deadline:
        if result := f():
            return result
        time.sleep(.015)
    raise TimeoutError(f.__name__)


def key(hwnd, code):
    assert u.GetForegroundWindow() == hwnd
    u.keybd_event(code,0,0,0)
    time.sleep(.03)
    u.keybd_event(code,0,2,0)


def benchmark(binary, dpi=96, fresh=False):
    settings = binary.parent/"settings.json"
    assert settings.parent == binary.parent
    if fresh:
        settings.unlink(missing_ok=True)
    else:
        settings.write_text(json.dumps(dict(language="de",schema_version=2)),encoding="utf-8")
    u.SetCursorPos(4,4)
    start = time.monotonic()
    proc = subprocess.Popen([str(binary)],cwd=binary.parent)
    try:
        process = psutil.Process(proc.pid)
        hwnd,title,_ = wait(lambda: next((w for w in windows(proc.pid) if APP in w[1]),None),40)
        state = sample(hwnd,start)
        desktop,window=monitor(hwnd),u.GetDpiForWindow(hwnd)
        print("DPI", title, dpi, desktop, window,flush=True)
        assert desktop==dpi, (title,dpi,desktop,window)
        if window!=dpi and binary!=exe and fresh and dpi!=96:
            # Never present a system-DPI legacy window as a matched measurement.
            # Repeat both programs at native 96 dpi later in this sequence.
            print("INCOMPARABLE",title,dpi,window,flush=True)
            return dict(title=title,skipped=True,requested=dpi,observed=window)
        assert window==dpi, (title,dpi,desktop,window)
        assert all(state[field] for field in ("foreground","active","focus","enabled","responded")),state
        time.sleep(3)
        assert u.GetForegroundWindow()==hwnd
        row = dict(dpi=dpi, fresh=fresh, title=title,exe=digest(binary),first=state,dialogs=[],close=[],rss=[],idle=[],resize=[])
        def idle():
            row["idle"].append(process.cpu_percent(interval=2))
            row["rss"].append(process.memory_info().rss)
        def children():
            return [w for w in windows(proc.pid) if w[0]!=hwnd and w[1]]
        idle()
        for i in range(6):
            t = time.monotonic()
            key(hwnd,112)
            def opened():
                views = children()
                assert len(views)<=1
                return views[0] if views and u.GetForegroundWindow()==views[0][0] else None
            dh,caption,_ = wait(opened)
            assert caption in (HELP[APP] if fresh else HELP[APP][:1]), caption
            assert sample(dh,t)["responded"]
            row["dialogs"].append(round(time.monotonic()-t,3))
            time.sleep(.35)
            t = time.monotonic()
            key(dh,27)
            wait(lambda: not children() and u.GetForegroundWindow()==hwnd)
            row["close"].append(round(time.monotonic()-t,3))
            time.sleep(.3)
            if i in (1,5):
                idle()
        if dpi==96:
            original = box(hwnd)
            for action in (3,9,3,9):
                t = time.monotonic()
                u.ShowWindowAsync(hwnd,action)
                wait(lambda: bool(u.IsZoomed(hwnd))==(action==3) and (box(hwnd)==original)==(action==9))
                assert sample(hwnd,t)["responded"]
                row["resize"].append(round(time.monotonic()-t,3))
                time.sleep(.45)
        row["summary_ms"] = {k:[round(1000*median(row[k])), round(1000*max(row[k]))]
                             for k in ("dialogs","close","resize") if row[k]}
        print("RESOURCES",json.dumps(row),flush=True)
        return row
    finally:
        for hw,_,_ in windows(proc.pid):
            u.PostMessageW(hw,16,0,0)
        try:
            proc.wait(12)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        assert proc.returncode==0


# Retests are explicitly separate from the current build. A retest never
# certifies the current revision or replaces its fail-fast startup assessment.
replay = len(sys.argv)>3 and sys.argv[3]=="--repeat"
if replay:
    import os
    run, expected = sys.argv[4:]
    BUILD = json.loads(archive.with_name("build.json").read_text(encoding="utf-8"))
    identity = {k:BUILD[k] for k in ("app","version","mode","platform","repository","commit","run","attempt")}
    assert BUILD==describe(archive,identity)
    assert BUILD["archive_sha256"]==expected and BUILD["exe_sha256"]==sha
    assert BUILD["run"]==run and BUILD["repository"]==os.environ["GITHUB_REPOSITORY"]
    assert BUILD["app"]==APP and BUILD["version"]==VERSION and BUILD["platform"]=="Windows_x64"
    print("RETEST ONLY",BUILD,flush=True)
else:
    BUILD=checked(archive,APP,VERSION,sha)
assert BUILD["mode"]=="regular"
previous = Path("reference.zip")
assert digest(previous)==REFERENCE
folder = Path("reference-app").resolve()
assert not folder.exists()
with zipfile.ZipFile(previous) as z:
    z.extractall(folder)
prior, = [f for f in folder.rglob(APP+".exe") if "_internal" not in f.parts]
scale(96)
results = {"build":BUILD,"reference_sha256":REFERENCE}
if replay:
    cases = [("candidate",exe),("released",prior)]
    results["rounds"]=[]
    try:
        # First use, reversed order and repeated launches on the same desktop.
        for dpi,reverse in ((144,False),(120,True),(96,False),(96,True),(144,True),(96,False)):
            scale(dpi)
            for label,binary in (cases[::-1] if reverse else cases):
                measurement=benchmark(binary,dpi,fresh=True)
                results["rounds"].append(dict(name=label,observation=measurement))
                (out/"repeat.json").write_text(json.dumps(results,indent=2))
        assert len(results["rounds"])==12
        # The historical version can only be matched at 96 DPI. Retain all
        # scaled runs of the candidate as mandatory first-use measurements.
        current = [m["observation"] for m in results["rounds"] if m["name"] == "candidate"]
        assert [m["dpi"] for m in current] == [144, 120, 96, 96, 144, 96]
        for sample_row in current:
            first = sample_row["first"]
            assert sample_row["fresh"] and sample_row["exe"] == sha
            assert first["responded"] and first["foreground"] and first["focus"]
            assert 0 < first["at"] <= first["ready"]
            assert len(sample_row["dialogs"]) == len(sample_row["close"]) == 6
        for label in ("released","candidate"):
            matched=[m["observation"] for m in results["rounds"] if m["name"]==label
                     and m["observation"].get("dpi")==96]
            assert len(matched)==3 and all(len(r["dialogs"])==6 for r in matched)
            assert all(r["fresh"] and r["first"]["responded"] and
                       r["first"]["foreground"] and r["first"]["focus"] for r in matched)
            summary = dict(name=label, dpi=96, samples=len(matched),
                           visible_ms=round(1000*median(r["first"]["at"] for r in matched)),
                           ready_ms=round(1000*median(r["first"]["ready"] for r in matched)),
                           first_help_ms=round(1000*median(r["dialogs"][0] for r in matched)),
                           reopen_ms=round(1000*median(t for r in matched for t in r["dialogs"][1:])))
            print("MATCHED",json.dumps(summary),flush=True)
            results.setdefault("matched",[]).append(summary)
        (out/"repeat.json").write_text(json.dumps(results,indent=2))
    finally:
        scale(96)
else:
    for label, binary in (("released",prior),("candidate",exe)):
        results[label] = benchmark(binary)
        (out/"resources.json").write_text(json.dumps(results,indent=2))
assert digest(exe)==sha and digest(archive)==BUILD["archive_sha256"]
