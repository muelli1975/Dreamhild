"""Measure a real Win32 prompt cascade in the regular process without invoking a command."""
import ctypes as C
from ctypes import wintypes as W
import json
import time

# The prompt menu and assistant share one row. Locate it using the assistant's
# measured border so compact spacing changes do not target the method selector.
def prompt_point(row):
    # ui_regular has already matched all expected captions for the language.
    bounds, = (box for name, box in row['button_bounds'].items() if name.startswith('Prompt'))
    _, top, _, height = bounds
    return {96: 60, 120: 67, 144: 72}[row['dpi']], top + height//2


def check_prompt(app, pid, hwnd, origin, screen, row, wait, focused):
    row['cascades'] = []
    traverse(app, pid, hwnd, origin, screen, row, wait, focused, row['cascades'])
    # Expose the prompt at the right edge without changing the window size,
    # the working area, the scale or the package. Restore even on failure.
    api = C.WinDLL('user32', use_last_error=True)
    api.SetWindowPos.argtypes = [W.HWND, W.HWND, C.c_int, C.c_int, C.c_int, C.c_int, W.UINT]
    api.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
    api.ClientToScreen.argtypes = [W.HWND, C.POINTER(W.POINT)]
    bounds = W.RECT()
    if not api.GetWindowRect(hwnd, C.byref(bounds)):
        raise C.WinError(C.get_last_error())

    def move(left):
        if not api.SetWindowPos(hwnd, None, left, bounds.top, 0, 0, 0x0015):
            raise C.WinError(C.get_last_error())
        expected = origin.x + left - bounds.left

        def position():
            point = W.POINT()
            if not api.ClientToScreen(hwnd, C.byref(point)):
                raise C.WinError(C.get_last_error())
            if (point.x, point.y) == (expected, origin.y) and focused(hwnd):
                return point

        return wait(position)

    left = row['left_cascades'] = []
    try:
        moved = move(screen[2] - round(190 * row['dpi']/96))
        traverse(app, pid, hwnd, moved, screen, row, wait, focused, left)
        for mode in ('mouse', 'keys'):
            if not any(r[0] == mode and r[4][0] < r[3][0] for r in left):
                raise AssertionError(('missing left-opening menu', mode, left))
        print('LEFT CASCADE', json.dumps([app, row['dpi'], row['language'], left]), flush=True)
    finally:
        move(bounds.left)


def traverse(app, pid, hwnd, origin, screen, row, wait, focused, results):
    api = C.WinDLL('user32', use_last_error=True)
    api.SendMessageW.restype = C.c_ssize_t
    api.GetSubMenu.restype = W.HMENU
    api.GetSubMenu.argtypes = [W.HMENU, C.c_int]
    api.GetMenuItemRect.argtypes = [W.HWND, W.HMENU, W.UINT, C.POINTER(W.RECT)]
    api.GetMenuItemCount.argtypes = [W.HMENU]
    api.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    api.GetMenuState.argtypes = [W.HMENU,W.UINT,W.UINT]
    api.GetMenuState.restype = W.UINT
    overflow = []
    dpi, lang = row['dpi'], row['language']
    chain = [3,0,0] if app == 'Dreamhild' else [0,0]

    def check(ok, detail):
        if not ok:
            raise AssertionError((app, dpi, lang, detail, results))

    def menus():
        found = {}
        @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        def visit(window, _):
            owner, name = W.DWORD(), C.create_unicode_buffer(64)
            api.GetWindowThreadProcessId(window, C.byref(owner))
            if owner.value == pid and api.IsWindowVisible(window):
                api.GetClassNameW(window, name, len(name))
                if name.value == '#32768':
                    menu = api.SendMessageW(window, 0x1e1, 0, 0)  # MN_GETHMENU
                    r = W.RECT()
                    if menu and api.GetWindowRect(window, C.byref(r)) and r.right > r.left:
                        found[menu] = [r.left,r.top,r.right,r.bottom]
            return True
        api.EnumWindows(visit, 0)
        return found

    def item(menu, index):
        r = W.RECT()
        check(api.GetMenuItemRect(None, menu, index, C.byref(r)), ('entry', index))
        return ((r.left+r.right)//2, (r.top+r.bottom)//2)

    def marked(menu):
        return [i for i in range(api.GetMenuItemCount(menu))
                if api.GetMenuState(menu,i,0x400) & 0x80]  # by position, MF_HILITE

    def key(vk):
        flags = 0 if vk == 0x1b else 1
        scan = api.MapVirtualKeyW(vk,0)
        api.keybd_event(vk,scan,flags,0)
        api.keybd_event(vk,scan,flags|2,0)
        time.sleep(.09)

    def visible(active):
        return set(menus()) == set(active)

    def level(active, target, index, mode):
        parent = active[-1]
        wait(lambda: visible(active+[target]))
        time.sleep(.24)
        opened = menus()
        a,b = opened[parent],opened[target]
        gap = max(b[0]-a[2],a[0]-b[2])
        points = [item(parent,index), item(target,0)]
        results.append([mode,len(active),index,a,b,gap,api.GetMenuItemCount(target)])
        print('CASCADE', json.dumps([app,dpi,lang,*results[-1]]), flush=True)
        check(gap <= 0 and max(a[1],b[1]) < min(a[3],b[3]), 'gap or disconnected menus')
        check(gap >= -round(8*dpi/96), 'submenu obscures parent entries')
        if not (b[0] >= screen[0] and b[1] >= screen[1] and b[2] <= screen[2] and b[3] <= screen[3]):
            overflow.append((mode,len(active),b,screen))
        active.append(target)
        if mode == 'mouse':
            # Cross the shared edge along the selected parent row, then move inside the child.
            (x,y),(xx,yy) = points
            to_right = b[0] > a[0]
            beyond = b[0]+5 if to_right else b[2]-6
            check(b[1] <= y < b[3], 'no horizontal path')
            for end_x,end_y in [(beyond,y),(xx,yy)]:
                for step in range(1,13):
                    api.SetCursorPos(x+(end_x-x)*step//12,y+(end_y-y)*step//12)
                    time.sleep(.012)
                x,y=end_x,end_y
            check(visible(active), 'lost a menu in transit')

    try:
        for mode in ('mouse','keys'):
            x,y = prompt_point(row)
            check(focused(hwnd) and not menus(), 'not at main window')
            api.SetCursorPos(origin.x+x,origin.y+y)
            time.sleep(.1)
            api.mouse_event(2,0,0,0,0)
            api.mouse_event(4,0,0,0,0)
            wait(lambda: len(menus()) == 1)
            time.sleep(.25)
            active = list(menus())
            check(len(active)==1, 'expected one prompt menu')
            for index in chain:
                target = api.GetSubMenu(active[-1],index)
                check(target, ('not a cascade',index,api.GetMenuItemCount(active[-1])))
                if mode == 'mouse':
                    api.SetCursorPos(*item(active[-1],index))
                else:
                    # A native popup may already have its first selectable row highlighted.
                    # Disabled commands and separators do not always consume a key.
                    menu = active[-1]
                    for _ in range(api.GetMenuItemCount(menu)+1):
                        if marked(menu)==[index]:
                            break
                        key(0x28)  # Down
                    print('NATIVE SELECTION',len(active),index,marked(menu),menus(),flush=True)
                    check(marked(menu)==[index], 'keyboard did not reach the cascade')
                    if target not in menus():
                        key(0x27)  # Right
                level(active,target,index,mode)
            time.sleep(.55)
            check(visible(active), 'cascade did not stay open')
            while active:
                if mode == 'keys' and len(active)>1:
                    m = active[-1]
                    last = api.GetMenuItemCount(m)-1
                    # Windows menus can leave the first item highlighted on End.
                    # Traverse the menu by arrow without invoking a command.
                    for _ in range(last+1):
                        if marked(m)==[last]:
                            break
                        key(0x28)  # Down
                    print('NATIVE KEY LAST',dpi,lang,len(active),item(m,last),last,marked(m),flush=True)
                    check(visible(active) and marked(m)==[last], 'last row not accessible by keyboard')
                if mode == 'mouse' and len(active)>1:
                    m = active[-1]
                    last = api.GetMenuItemCount(m)-1
                    point = item(m,last)
                    api.SetCursorPos(*point)
                    time.sleep(.14)
                    print('NATIVE LAST',dpi,lang,len(active),point,last,marked(m),screen,flush=True)
                    check(marked(m)==[last], 'last row not accessible by mouse')
                key(0x1b)
                active.pop()
                wait(lambda: visible(active))
            wait(lambda: focused(hwnd))
        check(len(results)==2*len(chain), 'missing levels')
        check(not overflow, ('submenu outside work area',overflow))
    finally:
        for _ in range(len(chain)+1):
            if not menus():
                break
            key(0x1b)
        api.SetCursorPos(4,4)
