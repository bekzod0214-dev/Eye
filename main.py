"""Crimson Eye - Android ilova (Kivy). Ko'z telefon ekranining butun o'lchamiga moslashadi.
Barmoq -> ko'z qaraydi, bosish -> torayadi, bosib turish -> zoom,
4 soniya tegmasangiz -> ko'z o'zi qaraydi."""
import time

import numpy as np
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.graphics.texture import Texture
from kivy.uix.widget import Widget

import eye_core as core
from eye_core import W, Eye, Director, smooth, build_atlas, grid_to_image, window_fx

CW, CH = 9, 16                 # bitta belgi kattaligi (piksel)
COLS = W // CW
MIN_H, MAX_H = 640, 1920       # virtual kanvas balandligi chegaralari
FPS = 20


class EyeWidget(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.atlas = build_atlas(CW, CH)
        self.rng = np.random.default_rng(2)
        self.director = Director(self.rng)
        self.eye = None
        self.tex = None
        self.rows = 0
        self.view = (0, 0)
        self.scale = 1.0
        with self.canvas:
            Color(1, 1, 1, 1)
            self.rect = Rectangle(pos=self.pos, size=self.size)

        self.pressed = False
        self.press_t = 0.0
        self.last_input = -99.0
        self.t0 = time.perf_counter()
        self.last = self.t0
        self.bind(pos=self._layout, size=self._layout)
        self._layout()

    def _setup(self, w, h):
        """Ekran nisbatiga qarab ko'z kanvasini (balandligini) qayta quradi."""
        aspect = w / float(h)
        rows = int(round((W / aspect) / CH))
        rows = max(MIN_H // CH, min(MAX_H // CH, rows))
        if rows == self.rows:
            return
        self.rows = rows
        core.set_canvas(rows * CH)
        self.eye = Eye(1, COLS, rows)
        self.tex = Texture.create(size=(COLS * CW, rows * CH), colorfmt="rgb")
        self.tex.flip_vertical()
        self.rect.texture = self.tex
        self.rect.tex_coords = self.tex.tex_coords
        self.mouse = (core.CX, core.CY)

    def _layout(self, *args):
        w, h = self.width, self.height
        if w < 10 or h < 10:
            return
        self._setup(w, h)
        vh = self.rows * CH
        self.scale = min(w / float(W), h / float(vh))
        rw, rh = W * self.scale, vh * self.scale
        self.rect.size = (rw, rh)
        self.rect.pos = (self.x + (w - rw) / 2, self.y + (h - rh) / 2)

    def _to_virtual(self, x, y):
        vx = (x - self.rect.pos[0]) / self.scale
        vy = (self.rect.pos[1] + self.rect.size[1] - y) / self.scale
        return vx, vy

    def _now(self):
        return time.perf_counter() - self.t0

    def on_touch_down(self, touch):
        self.mouse = self._to_virtual(touch.x, touch.y)
        self.last_input = self._now()
        self.pressed, self.press_t = True, self.last_input
        return True

    def on_touch_move(self, touch):
        self.mouse = self._to_virtual(touch.x, touch.y)
        self.last_input = self._now()
        return True

    def on_touch_up(self, touch):
        self.pressed = False
        self.last_input = self._now()
        return True

    def tick(self, _dt):
        if self.eye is None:
            return
        now = time.perf_counter()
        t, dt = now - self.t0, min(now - self.last, 0.1)
        self.last = now

        auto = (t - self.last_input > 4.0) and not self.pressed
        cursor = self.director.wander(t) if auto else self.mouse
        held_for = (t - self.press_t) if self.pressed else 0.0
        blink, click, zoom, glitch = self.director.update(t, dt, self.pressed, held_for, auto)
        if t < 0.9:
            glitch = max(glitch, 1 - t / 0.9)

        rgb = self.eye.render(t, dt, cursor, blink, click, zoom, smooth(t, 0.1, 1.0))
        img = grid_to_image(self.atlas, rgb, CW, CH)
        img = window_fx(img, glitch, self.rng)
        self.tex.blit_buffer(np.ascontiguousarray(img).tobytes(),
                             colorfmt="rgb", bufferfmt="ubyte")
        self.canvas.ask_update()


class CrimsonEyeApp(App):
    title = "Crimson Eye"

    def build(self):
        Window.clearcolor = (0, 0, 0, 1)
        widget = EyeWidget()
        Clock.schedule_interval(widget.tick, 1.0 / FPS)
        return widget

    def on_pause(self):
        return True


if __name__ == "__main__":
    CrimsonEyeApp().run()
