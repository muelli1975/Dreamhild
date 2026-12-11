"""Aligned comparison in fitted view or at one output pixel per screen pixel."""
import tkinter as tk
from PIL import Image, ImageTk


def viewport(reference, canvas, actual, center):
    width, height = reference
    cw, ch = canvas
    scale = 1.0 if actual else min(cw / width, ch / height)
    sw, sh = min(width, cw / scale), min(height, ch / scale)
    x = max(0, min(width - sw, center[0] * width - sw / 2))
    y = max(0, min(height - sh, center[1] * height - sh / 2))
    if actual:
        x, y = round(x), round(y)
    return (x, y, x + sw, y + sh), (max(1, round(sw * scale)), max(1, round(sh * scale)))


class Comparison(tk.Canvas):
    def __init__(self, parent, fit, icon_path):
        super().__init__(parent, bg='#000000', highlightthickness=0, width=300, height=240)
        with Image.open(icon_path) as source:
            self.identity = ImageTk.PhotoImage(source.convert('RGBA').resize((88,88), Image.Resampling.LANCZOS))
        self.left = self.right = None
        self.actual = False
        self.center = (0.5, 0.5)
        self.divider = 0.5
        self.pending = self.cache_key = self.drag_mode = None
        self.view = None
        self.bind('<Configure>', lambda _: self.redraw())
        self.bind('<ButtonPress-1>', self.press)
        self.bind('<B1-Motion>', self.drag)
        self.bind('<ButtonRelease-1>', lambda _: setattr(self, 'drag_mode', None))
        self.bind('<Double-Button-1>', lambda _: fit())
        self.bind('<Motion>', self.pointer)

    def set_images(self, left, right=None, reset=False):
        self.left, self.right = left, right
        if reset:
            self.center = (0.5, 0.5)
            self.divider = 0.5
        self.cache_key = None
        self.redraw()

    def set_zoom(self, actual):
        self.actual = actual
        self.redraw()

    def redraw(self):
        if self.pending is None:
            self.pending = self.after_idle(self.draw)

    def draw(self):
        self.pending = None
        self.delete('all')
        self.view = None
        if self.left is None:
            x, y = self.winfo_width() // 2, self.winfo_height() // 2
            if self.winfo_height() > 165:
                self.create_image(x, y-15, image=self.identity)
                y += 46
            self.create_text(x, y, text='Prompt eingeben und „Generieren“ wählen.', fill='#b8b8b8',
                             width=max(100,self.winfo_width()-24),justify='center',font=('Segoe UI', 10))
            return
        reference = (self.right if self.right is not None else self.left).size
        canvas = max(1, self.winfo_width()), max(1, self.winfo_height())
        box, size = viewport(reference, canvas, self.actual, self.center)
        ox, oy = (canvas[0] - size[0]) // 2, (canvas[1] - size[1]) // 2
        key = (box, size, reference)
        if key != self.cache_key:
            self.layers = []
            for image in (self.left, self.right):
                if image is None:
                    continue
                rx, ry = image.width / reference[0], image.height / reference[1]
                crop = tuple(min(limit, v * factor) for v, factor, limit in zip(
                    box, (rx, ry, rx, ry), (image.width, image.height) * 2))
                self.layers.append(image.resize(size, Image.Resampling.LANCZOS, box=crop))
            self.cache_key = key
        display = self.layers[0]
        split = round(size[0] * self.divider)
        if len(self.layers) == 2:
            display = display.copy()
            display.paste(self.layers[1].crop((split, 0, *size)), (split, 0))
        self.photo = ImageTk.PhotoImage(display)
        self.create_image(ox, oy, image=self.photo, anchor='nw')
        if self.right is not None:
            self.create_line(ox + split, oy, ox + split, oy + size[1], fill='#c6a95e', width=2)
        self.view = ox, size[0], ox + split, box, reference

    def near_divider(self, x):
        return self.right is not None and self.view and abs(x - self.view[2]) <= 9

    def pointer(self, event):
        cursor = 'sb_h_double_arrow' if self.near_divider(event.x) else ('fleur' if self.actual else '')
        self.configure(cursor=cursor)

    def press(self, event):
        if not self.view:
            return
        if self.near_divider(event.x) or (self.right is not None and not self.actual):
            self.drag_mode = 'divider'
            self.drag(event)
        elif self.actual:
            _, _, _, (x0, y0, x1, y1), (w, h) = self.view
            self.anchor = (event.x, event.y, (x0 + x1) / 2, (y0 + y1) / 2, w, h)
            self.drag_mode = 'pan'

    def drag(self, event):
        if not self.view:
            return
        if self.drag_mode == 'divider':
            self.divider = max(0, min(1, (event.x - self.view[0]) / self.view[1]))
        elif self.drag_mode == 'pan':
            x, y, cx, cy, w, h = self.anchor
            self.center = (cx + x - event.x) / w, (cy + y - event.y) / h
        self.redraw()
