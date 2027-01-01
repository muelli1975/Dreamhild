"""Aligned comparison in fitted view or at one output pixel per screen pixel."""
import math
import tkinter as tk
from looks import apply_look
from PIL import Image, ImageTk, ImageDraw, ImageFilter

HANDLE_SIZE = 44
HANDLE_RADIUS = 17


def slider_handle():
    """Draw a small neutral grip at higher resolution for smooth edges."""
    scale = 4
    size = HANDLE_SIZE * scale
    middle = size // 2
    radius = HANDLE_RADIUS * scale
    shadow = Image.new('RGBA', (size, size))
    ImageDraw.Draw(shadow).ellipse(
        (middle - radius, middle - radius + scale, middle + radius, middle + radius + scale),
        fill=(0, 0, 0, 115),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(2 * scale))
    face = Image.new('RGBA', (size, size))
    draw = ImageDraw.Draw(face)
    draw.ellipse((middle - radius, middle - radius, middle + radius, middle + radius),
                 fill='#fafafa', outline='#d7d7d7', width=scale)
    for direction in (-1, 1):
        points = [(middle + direction * x * scale, middle + y * scale) for x, y in ((4, -4), (8, 0), (4, 4))]
        draw.line(points, fill='#292929', width=2 * scale, joint='curve')
    return Image.alpha_composite(shadow, face).resize((HANDLE_SIZE, HANDLE_SIZE), Image.Resampling.LANCZOS)


def handle_position(divider, left, top, right, bottom):
    inset = min(HANDLE_SIZE // 2, (right - left) // 2)
    return max(left + inset, min(right - inset, divider)), (top + bottom) // 2


def fit_scale(width, height, cw, ch):
    return min(1.0, cw / width, ch / height)


def viewport(reference, canvas, actual, center, zoom=1.0):
    width, height = reference
    cw, ch = canvas
    scale = 1.0 if actual else fit_scale(width, height, cw, ch) * zoom
    sw, sh = min(width, cw / scale), min(height, ch / scale)
    x = max(0, min(width - sw, center[0] * width - sw / 2))
    y = max(0, min(height - sh, center[1] * height - sh / 2))
    if actual:
        x, y = round(x), round(y)
    return (x, y, x + sw, y + sh), (max(1, round(sw * scale)), max(1, round(sh * scale)))


class Comparison(tk.Canvas):
    def __init__(self, parent, fit):
        super().__init__(parent, bg='#000000', highlightthickness=0, takefocus=True, width=300, height=240)
        self.left = self.right = self.look = self.reference_size = None
        self.handle = ImageTk.PhotoImage(slider_handle(),master=self)
        self.zoom = 1.0
        self.actual = False
        self.center = (0.5, 0.5)
        self.divider = 0.5
        self.pressed_handle = False
        self.detail_state = None
        self.fit = fit
        self.pending = self.cache_key = None
        self.view = None
        self.bind('<Configure>', lambda _: self.redraw())
        self.bind('<ButtonPress-1>', self.press)
        self.bind('<B1-Motion>', self.drag)
        self.bind('<Double-Button-1>', self.double_click)
        self.bind('<Enter>', self.pointer)
        self.bind('<Motion>', self.pointer)
        self.bind('<Leave>',lambda _:self.update_pointer())
        self.bind('<MouseWheel>', self.wheel)
        self.bind('<ButtonPress-2>', self.pan_start)
        self.bind('<B2-Motion>', self.pan_move)

    def preview_look(self, look):
        if self.look != look:
            self.look = look
            self.redraw()

    @property
    def comparing(self):
        return self.right is not None or self.look is not None

    def set_images(self, left, right=None, reset=False, *, reference_size=None):
        # A latent preview is a thumbnail of the full output, even at 100% zoom.
        self.reference_size = reference_size
        self.left, self.right = left, right
        if reset:
            self.detail_state = None
            self.pressed_handle = False
            self.actual, self.zoom = False, 1.0
            self.center = (0.5, 0.5)
            self.divider = 0.5
        self.cache_key = None
        self.redraw()

    def hold_detail(self):
        if self.left is not None and self.detail_state is None:
            self.detail_state = self.zoom, self.actual, self.center
            self.set_zoom(True)

    def release_detail(self):
        if self.detail_state is not None:
            self.zoom, self.actual, self.center = self.detail_state
            self.detail_state = None
            self.redraw()

    def set_zoom(self, actual):
        self.actual, self.zoom = actual, 1.0
        self.center = (0.5, 0.5)
        self.redraw()

    def redraw(self):
        if self.pending is None:
            self.pending = self.after_idle(self.draw)

    def draw(self):
        self.pending = None
        if self.left is None:
            self.view = None
            self.update_pointer()
            self.delete('all')
            return
        reference = self.reference_size or (self.right if self.right is not None else self.left).size
        canvas = max(1, self.winfo_width()), max(1, self.winfo_height())
        box, size = viewport(reference, canvas, self.actual, self.center,self.zoom)
        ox, oy = (canvas[0] - size[0]) // 2, (canvas[1] - size[1]) // 2
        key = (box, size, reference, ox, oy, self.look)
        if key != self.cache_key:
            self.delete('all')
            self.layers = []
            right = self.right if self.right is not None else (self.left if self.look else None)
            for index,image in enumerate((self.left, right)):
                if image is None:
                    continue
                rx, ry = image.width / reference[0], image.height / reference[1]
                crop = tuple(min(limit, v * factor) for v, factor, limit in zip(
                    box, (rx, ry, rx, ry), (image.width, image.height) * 2))
                layer = image.resize(size,Image.Resampling.LANCZOS,box=crop)
                if index and self.look:
                    layer=apply_look(layer,self.look)
                self.layers.append(ImageTk.PhotoImage(layer,master=self))
            self.photo = self.layers[0]
            self.split_column = size[0]
            if self.comparing:
                self.photo = tk.PhotoImage(master=self,width=size[0],height=size[1])
                self.tk.call(str(self.photo),'copy',str(self.layers[0]))
            self.create_image(ox,oy,image=self.photo,anchor='nw')
            if self.comparing:
                self.create_line(0,0,0,0,fill='#202020',width=3,tags='shadow')
                self.create_line(0,0,0,0,fill='#f2f2f2',width=1,tags='divider')
                self.create_image(0,0,image=self.handle,tags='handle')
            self.cache_key = key
        split = round(size[0] * self.divider)
        if self.comparing:
            # Transfer only the strip exposed since the last pointer event.
            start,end = sorted((split,self.split_column))
            if start < end:
                layer = self.layers[0 if split > self.split_column else 1]
                self.tk.call(str(self.photo),'copy',str(layer),'-from',start,0,end,size[1],'-to',start,0)
                self.split_column = split
            x = ox+split
            for tag in ('shadow','divider'):
                self.coords(tag,x,oy,x,oy+size[1])
            self.coords('handle',*handle_position(x,ox,oy,ox+size[0],oy+size[1]))
        self.view = ox,oy,size,box,reference
        # The divider can move or disappear without any mouse motion.
        if not self.comparing:
            self.update_pointer()
        else:
            x,y = self.winfo_pointerxy()
            self.update_pointer(x-self.winfo_rootx(), y-self.winfo_rooty())

    def pointer(self,event):
        self.update_pointer(event.x,event.y)

    def update_pointer(self,x=None,y=None):
        over = False
        if x is not None and self.comparing:
            line=self.coords('divider')
            over=bool(line and line[1]<=y<=line[3] and abs(line[0]-x)<=9)
            over |= self.over_handle(x, y)
        cursor='sb_h_double_arrow' if over else ''
        if cursor != self.cget('cursor'):
            self.configure(cursor=cursor)

    def over_handle(self, x, y):
        grip = self.coords('handle')
        return bool(grip) and math.hypot(x - grip[0], y - grip[1]) <= HANDLE_RADIUS

    def press(self,event):
        self.focus_set()
        # The first click on the picture can move the handle under the pointer.
        self.pressed_handle = self.over_handle(event.x, event.y)
        if not self.pressed_handle:
            self.drag(event)

    def double_click(self, event):
        if self.pressed_handle and self.over_handle(event.x, event.y):
            self.divider = 0.5
            self.redraw()
        else:
            self.fit()
        return 'break'

    def drag(self,event):
        if self.view and self.comparing:
            ox,_,size,_,_=self.view
            self.divider=max(0,min(1,(event.x-ox)/size[0]))
            self.redraw()

    def nudge(self,delta):
        if self.comparing:
            self.divider=max(0,min(1,self.divider+delta))
            self.redraw()
        return 'break'

    def pan_start(self,event):
        if self.view:
            _,_,size,(x0,y0,x1,y1),(w,h)=self.view
            self.anchor=(event.x,event.y,(x0+x1)/2,(y0+y1)/2,w,h,(x1-x0)/size[0],(y1-y0)/size[1])

    def pan_move(self,event):
        if self.view and hasattr(self,'anchor'):
            x,y,cx,cy,w,h,sx,sy=self.anchor
            self.center=((cx+(x-event.x)*sx)/w,(cy+(y-event.y)*sy)/h)
            self.redraw()

    def wheel(self,event):
        if not self.view or not event.delta:
            return
        ox,oy,size,(x0,y0,x1,y1),(w,h)=self.view
        cw,ch=self.winfo_width(),self.winfo_height()
        fit=fit_scale(w,h,cw,ch)
        current=1.0 if self.actual else fit*self.zoom
        scale=max(min(fit,current),min(max(current,8*fit),current*(1.25 if event.delta>0 else 0.8)))
        if scale==current:
            return 'break'
        if (current>fit>=scale) or (current<fit<=scale):
            self.set_zoom(False)
            return 'break'
        fx=max(0,min(1,(event.x-ox)/size[0]))
        fy=max(0,min(1,(event.y-oy)/size[1]))
        self.center=((x0+fx*(x1-x0)+(cw/2-event.x)/scale)/w,
                     (y0+fy*(y1-y0)+(ch/2-event.y)/scale)/h)
        self.actual,self.zoom=False,scale/fit
        self.redraw()
        return 'break'
