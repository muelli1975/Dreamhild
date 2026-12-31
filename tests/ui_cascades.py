"""Measure a real Win32 prompt cascade in the regular process without invoking a command."""
import ctypes as C
from ctypes import wintypes as W
import json
import time

# Centers in client pixels, based on the six DE/EN probe runs per app.
BUTTONS = {
    'Dreamhild': {96: (60,172), 120: (67,194), 144: (72,225)},
    'RestoRenate': {96: (60,542), 120: (67,613), 144: (72,730)},
}


def check_prompt(app, pid, hwnd, origin, screen, row, wait, focused):
    api = C.WinDLL('user32', use_last_error=True)
    api.SendMessageW.restype = C.c_ssize_t
    api.GetSubMenu.restype = W.HMENU
    api.GetSubMenu.argtypes = [W.HMENU, C.c_int]
    api.GetMenuItemRect.argtypes = [W.HWND, W.HMENU, W.UINT, C.POINTER(W.RECT)]
    api.GetMenuItemCount.argtypes = [W.HMENU]
    api.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    dpi, lang = row['dpi'], row['language']
    chain = [3,0,0] if app == 'Dreamhild' else [0,0]
    results = row['cascades'] = []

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

    def key(vk):
        api.keybd_event(vk,0,0,0)
        api.keybd_event(vk,0,2,0)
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
        check(b[0] >= screen[0] and b[1] >= screen[1] and b[2] <= screen[2] and b[3] <= screen[3],
              'submenu outside work area')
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
            x,y = BUTTONS[app][dpi]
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
                    key(0x24)  # Home
                    for _ in range(index):
                        key(0x28)
                    key(0x27)  # Right
                level(active,target,index,mode)
            time.sleep(.55)
            check(visible(active), 'cascade did not stay open')
            while active:
                key(0x1b)
                active.pop()
                wait(lambda: visible(active))
            wait(lambda: focused(hwnd))
        check(len(results)==2*len(chain), 'missing levels')
    finally:
        for _ in range(len(chain)+1):
            if not menus():
                break
            key(0x1b)
        api.SetCursorPos(4,4)
