"""External actions on the ordinary archive. No import from the application."""
from ui_windows import *
import ui_opening
from ui_actions import HELP, required_dialogs, inside, require
from ui_review import box
from ui_ready import sample
from ui_evidence import checked, digest
from PIL import ImageChops

# Client-relative button rectangles from a separate geometry check at 1920x1080.
# Reject unexpected layouts, wrong hits and mismatched dialog titles.
CASES = {(96, 'de'): [[1280, 860],
              {'Modelle vorab laden …': [305, 59, 149, 25],
               'Prompt-Assistenz …': [323, 156, 128, 25],
               'Warteschlange …': [324, 752, 130, 25],
               'F1 · Bedienhilfe': [26, 803, 112, 28]}],
 (96, 'en'): [[1280, 860],
              {'Download models …': [267, 59, 133, 25],
               'Prompt Assistant …': [272, 156, 125, 25],
               'Queue …': [281, 752, 119, 25],
               'F1 · Controls': [26, 803, 112, 28]}],
 (120, 'de'): [[1600, 975],
               {'Modelle vorab laden …': [382, 58, 189, 31],
                'Prompt-Assistenz …': [402, 179, 166, 31],
                'Warteschlange …': [403, 879, 168, 31],
                'F1 · Bedienhilfe': [26, 920, 140, 35]}],
 (120, 'en'): [[1600, 975],
               {'Download models …': [330, 58, 170, 31],
                'Prompt Assistant …': [335, 179, 162, 31],
                'Queue …': [347, 879, 153, 31],
                'F1 · Controls': [26, 920, 140, 35]}],
 (144, 'de'): [[1860, 956],
               {'Modelle vorab laden …': [438, 65, 221, 38],
                'Prompt-Assistenz …': [463, 200, 193, 38],
                'Warteschlange …': [467, 846, 192, 38],
                'F1 · Bedienhilfe': [26, 894, 168, 42]}],
 (144, 'en'): [[1860, 956],
               {'Download models …': [378, 65, 199, 38],
                'Prompt Assistant …': [386, 200, 188, 38],
                'Queue …': [403, 846, 174, 38],
                'F1 · Controls': [26, 894, 168, 42]}]}
PICKER = {'DepthTricia': ('Einzelbild auswählen','Choose a single image'),
          'Wigglinde': ('SBS-Bild auswählen','Choose SBS image')}


def button_position(image, bounds, *, queue=False):
    """Match the full border at the required size, within the expected control group."""
    x, y, w, h = bounds
    edge = (51, 51, 51)
    hits = []
    # At high DPI the adjoining scrollbar shares the top border colour.
    # Require all four button edges, including the two vertical edges.
    for top in range(max(0, y-2*h), min(image.height-h+1, y+2*h+1)):
        for start in range(max(0, x-48), min(image.width-w+1, x+49)):
            if (all(image.getpixel((col, line))[:3] == edge
                    for col in (start, start+w-1) for line in range(top, top+h))
                and all(image.getpixel((col, line))[:3] == edge
                        for line in (top, top+h-1) for col in range(start, start+w))):
                hits.append((start, top))
    # Two equal-sized queue actions are stacked. The queue opens from the lower one.
    if len(hits) == 2 and queue and hits[0][0] == hits[1][0] and h < hits[1][1]-hits[0][1] < 2*h:
        hits = hits[1:]
    require(len(hits) == 1, f"Expected one complete {bounds} button border, found {hits}")
    return hits[0]


def focused(hwnd):
    s = sample(hwnd,time.monotonic())
    return all(s[k] for k in ('foreground','focus','enabled','responded','active')) and s['delay'] <= .35


def wait_for(predicate, seconds=3):
    start = time.monotonic()
    while time.monotonic()-start < seconds:
        if result := predicate():
            return result
        time.sleep(.008)
    raise TimeoutError(predicate.__name__)


def interact(row, proc, name):
    dpi, lang = row['dpi'], row['language']
    index = ('de','en').index(lang)
    h, title, _ = wait_for(lambda: next((w for w in windows(proc.pid) if APP.lower() in w[1].lower()),None),35)
    row['main_opening'] = ui_opening.watch(h,out,name+'-regular')
    work, cr, origin = W.RECT(), W.RECT(), W.POINT()
    require(u.SystemParametersInfoW(48,0,c.byref(work),0),'work area')
    require(u.GetClientRect(h,c.byref(cr)) and u.ClientToScreen(h,c.byref(origin)),'client')
    screen = [work.left,work.top,work.right,work.bottom]
    size, buttons = CASES[dpi,lang]
    # Observe the OS placement first. Move only this separate interaction
    # run into view without changing size, Z order, focus or the application.
    row['system_frame'] = box(h)
    if not inside(row['system_frame'], screen):
        x, y, right, bottom = row['system_frame']
        native = W.RECT()
        require(u.GetWindowRect(h, c.byref(native)), 'window rect')
        dx = max(work.left - x, min(0, work.right - right))
        dy = max(work.top - y, min(0, work.bottom - bottom))
        print('INTERACTION ONLY', name, row['system_frame'], screen, dx, dy, flush=True)
        require(u.SetWindowPos(h, 0, native.left + dx, native.top + dy, 0, 0,
                               0x0001 | 0x0004 | 0x0010), 'position for input')
        wait_for(lambda: inside(box(h), screen))
        origin = W.POINT()
        require(u.ClientToScreen(h, c.byref(origin)), 'new client origin')
    row.update(frame=box(h), client=[cr.right,cr.bottom], dialogs=[])
    require(monitor(h)==u.GetDpiForWindow(h)==dpi and inside(row['frame'],screen),'incorrect DPI or frame')
    require(row['client']==size and focused(h),f'expected {size} and foreground')
    capture(name+'-initial',row['frame'])
    expected = required_dialogs(APP,lang)
    if APP in HELP:
        expected[('F1 · Bedienhilfe','F1 · Controls')[index]] = HELP[APP][index]
    if APP in PICKER:
        expected[('Auswählen','Choose')[index]] = PICKER[APP][index]
    require(buttons and buttons.keys()==expected.keys(),'incomplete scenario')
    u.SetCursorPos(4,4)
    time.sleep(.3)
    client = ImageGrab.grab(bbox=(origin.x,origin.y,origin.x+cr.right,origin.y+cr.bottom))
    for label, (x,y,w,t) in buttons.items():
        x,y = button_position(client, (x,y,w,t), queue=label in ("Warteschlange …", "Queue …"))
        row.setdefault('button_bounds', {})[label] = [x,y,w,t]
        caption = expected[label]
        x += origin.x
        y += origin.y
        region = (x,y,x+w,y+t)
        require(inside(region,row['frame']),label)
        for iteration in range(2):
            u.SetCursorPos(4,4)
            time.sleep(.3)
            before = ImageGrab.grab(bbox=region)
            u.SetCursorPos(x+w//2,y+t//2)
            time.sleep(.32)
            hot = ImageGrab.grab(bbox=region)
            hit = ImageChops.difference(before,hot).getbbox()
            require(hit and hit[2]-hit[0] >= .75*w and hit[3]-hit[1] >= .7*t,f'{label} hover {hit}')
            require(focused(h), 'focus before '+label)
            start = time.monotonic()
            u.mouse_event(2,0,0,0,0)
            time.sleep(.065)
            u.mouse_event(4,0,0,0,0)
            # A licence tooltip may otherwise open beneath the stationary pointer.
            u.SetCursorPos(4,4)
            def single_dialog():
                views = [win for win in windows(proc.pid) if win[0]!=h and win[1]]
                require(len(views)<=1,f'multiple dialogs {views}')
                if views:
                    return views[0]
            dh, visible, _ = wait_for(single_dialog,5)
            elapsed = round(time.monotonic()-start,3)
            if APP in PICKER and visible in PICKER[APP]:
                time.sleep(.6)  # Native file picker.
            else:
                series = ui_opening.watch(dh,out,f'{name}-dialog-{len(row["dialogs"])}',
                                          static=visible in HELP.get(APP, ()))
                row.setdefault('dialog_openings', []).append(series)
            from ui_icons import check_icon
            # Common file pickers are owned by the operating system.
            class_name = c.create_unicode_buffer(128)
            u.GetClassNameW(dh, class_name, len(class_name))
            if class_name.value == 'TkTopLevel':
                check_icon(dh, APP, dpi, visible)
            bounds = box(dh)
            capture(f'{name}-dialog-{len(row["dialogs"])}',bounds)
            row['dialogs'].append([label,visible,elapsed,bounds,hit])
            if APP=='Dreamhild' and caption.startswith('Prompt'):
                visible = visible.partition(' · ')[0]
            require(caption==visible and inside(bounds,screen), f'{caption} vs {visible}, {bounds}')
            require(single_dialog()[0]==dh and focused(dh),'dialog focus')
            time.sleep(.15)
            require(u.GetForegroundWindow()==dh,'focus lost before Escape')
            sent = time.monotonic()
            u.keybd_event(27,0,0,0)
            u.keybd_event(27,0,2,0)
            wait_for(lambda: not u.IsWindowVisible(dh) and focused(h))
            restored = round(1000*(time.monotonic()-sent),1)
            row.setdefault("return_ms",[]).append([label,iteration,restored])
            print("EXE ESCAPE",json.dumps([APP,sha,dpi,lang,label,iteration,restored]),flush=True)
            time.sleep(.2)
            require(not single_dialog() and focused(h),'unexpected dialog or lost focus after Escape')
            require(elapsed <= (4 if APP in PICKER else 2),'dialog response')
    require(len(row['dialogs'])==2*len(expected) and row['frame']==box(h),'dialog count or geometry changed')
    from ui_cascades import check_prompt
    check_prompt(APP, proc.pid, h, origin, screen, row, wait_for, focused)
    require(box(h)==row['frame'], 'window moved during menu traversal')


def run(dpi,lang):
    name = f'regular-{dpi}-{lang}'
    row = dict(dpi=dpi, language=lang, build=build)
    folder = exe.parent
    (folder/'settings.json').write_text(json.dumps(dict(language=lang,schema_version=2)),encoding='utf-8')
    u.SetCursorPos(4,4)
    proc = subprocess.Popen([str(exe)],cwd=exe.parent)
    try:
        interact(row,proc,name)
    except Exception:
        row['failure'] = traceback.format_exc()
        ImageGrab.grab().save(out/(name+'-error.png'))
    finally:
        for hw,_,_ in windows(proc.pid):
            u.PostMessageW(hw,16,0,0)
        try:
            proc.wait(6)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            row['failure'] = row.get('failure','')+' forced termination'
        row['exit']=proc.returncode
    return row


def verify_binary():
    note = os.environ.get('VERIFIED_NAVIGATION')
    if not note:
        return checked(archive,APP,VERSION,digest(exe))
    # The navigation action has already matched the source commit to the
    # GitHub build. Recalculate the ZIP and embedded and extracted EXE hashes.
    import re
    from ui_evidence import describe, identity
    run_id, expected = re.findall(r'\[navigation-test\] ([0-9]+) ([0-9a-f]{64})\b',note)[0]
    original = json.loads(archive.with_name('build.json').read_text(encoding='utf-8-sig'))
    require(digest(archive)==expected and original['run']==run_id,'incorrect navigation ZIP')
    require(re.fullmatch('[a-f0-9]{40}',original['commit']) and original['attempt'].isdigit(),
            'invalid build reference')
    source = identity(APP,VERSION,'regular')
    source.update(run=run_id,commit=original['commit'],attempt=original['attempt'])
    require(describe(archive,source)==original and digest(exe)==original['exe_sha256'],
            'navigation archive or executable changed')
    print('NAVIGATION SOURCE',run_id,original['commit'],expected,flush=True)
    return original


if __name__=='__main__':
    build=verify_binary()
    require(build['mode']=='regular' and not os.getenv('UI04_TEST_EXE'),'regular builds only')
    rows=[]
    try:
        for dpi in (96,120,144):
            scale(dpi)
            for lang in ('de','en'):
                row=run(dpi,lang)
                print('REGULAR',dpi,lang,row.get('failure'),row.get('dialogs'),flush=True)
                rows.append(row)
                (out/'regular.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    finally:
        scale(96)
    require(verify_binary()==build,'package changed')
    require(len(rows)==6 and all(not r.get('failure') and r['exit']==0 for r in rows),'regular checks incomplete')
