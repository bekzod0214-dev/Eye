"""
eye_core.py - ASCII qizil ko'zning "miyasi" (pygame ham, Kivy ham kerak emas).
Faqat numpy va Pillow ishlatadi.
"""
import math
import os

import numpy as np

# ----------------------------------------------------------------- sozlamalar
W, EYE_H = 720, 640            # "virtual" kanvas
CX, CY = W / 2, EYE_H / 2 + 10
HALF_W = 345
RAMP = " .:-=+*#%&@"
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_PATHS = [
    os.path.join(HERE, "assets", "DejaVuSansMono.ttf"),   # ilovaga qo'shib berilgan shrift
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/system/fonts/DroidSansMono.ttf",
    "/system/fonts/RobotoMono-Regular.ttf",
]


def set_canvas(height):
    """Virtual kanvas balandligini o'zgartiradi (ekran nisbatiga moslash uchun)."""
    global EYE_H, CY
    EYE_H = int(height)
    CY = EYE_H / 2 + 10


def smooth(x, a=0.0, b=1.0):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- tomirlar
def make_veins(rng):
    """Oq qismdagi qizil tomirlar teksturasi (EYE_H x W, 0..1)."""
    tex = np.zeros((EYE_H, W), np.float32)

    def dot(x, y, val, rad):
        xi, yi = int(x), int(y)
        y0, y1 = max(0, yi - rad), min(EYE_H, yi + rad + 1)
        x0, x1 = max(0, xi - rad), min(W, xi + rad + 1)
        if y0 < y1 and x0 < x1:
            tex[y0:y1, x0:x1] = np.maximum(tex[y0:y1, x0:x1], val)

    def branch(x, y, ang, length, depth):
        for i in range(int(length / 3)):
            ang += rng.normal(0, 0.17)
            x += math.cos(ang) * 3
            y += math.sin(ang) * 3
            dot(x, y, 0.85 - depth * 0.15, 2 if depth == 0 else 1)
            if depth < 3 and i % 12 == 6 and rng.random() < 0.55:
                branch(x, y, ang + rng.choice([-1, 1]) * rng.uniform(0.4, 1.0), length * 0.5, depth + 1)

    for side in (-1, 1):
        for _ in range(9):
            sx = CX + side * rng.uniform(250, 340)
            sy = CY + rng.uniform(-40, 50)
            ang = (math.pi if side > 0 else 0.0) + rng.normal(0, 0.45)
            branch(sx, sy, ang, rng.uniform(110, 190), 0)
    return tex


# --------------------------------------------------------------- ko'z renderi
class Eye:
    """Ko'zni cols x rows belgilar to'riga (RGB 0..1) chizadi."""

    def __init__(self, seed, cols, rows):
        self.rng = np.random.default_rng(seed)
        self.veins = make_veins(self.rng)
        self.cols, self.rows = cols, rows
        self.cw, self.ch = W / cols, EYE_H / rows
        px = (np.arange(cols) + 0.5) * self.cw
        py = (np.arange(rows) + 0.5) * self.ch
        self.PX, self.PY = np.meshgrid(px, py)
        self.noise = self.rng.random((rows, cols)).astype(np.float32)
        self.gaze = np.array([0.0, 0.0])
        self.drips = []
        self.last_drip = 0.0

    def _veins_at(self, px, py):
        best = None
        for off in (-self.ch / 3, 0.0, self.ch / 3):
            xi = np.clip(px.astype(int), 0, W - 1)
            yi = np.clip((py + off).astype(int), 0, EYE_H - 1)
            v = self.veins[yi, xi]
            best = v if best is None else np.maximum(best, v)
        return best

    def render(self, t, dt, cursor, blink, click, zoom, opening):
        rng = self.rng
        target = np.array([(cursor[0] - CX) / HALF_W, (cursor[1] - CY) / 200.0])
        target = np.clip(target, [-1, -1], [1, 1])
        self.gaze += (target - self.gaze) * (1 - math.exp(-dt * 9))
        gx, gy = self.gaze + rng.normal(0, 0.006, 2)

        openness = opening * (1 - 0.97 * blink) * (1 - 0.18 * click)
        heart = 0.5 + 0.5 * math.sin(t * 7.0)

        icx, icy = CX + gx * 150, CY + gy * 55
        PX = icx + (self.PX - icx) / zoom
        PY = icy + (self.PY - icy) / zoom

        xn = (PX - CX) / HALF_W
        yn = PY - CY
        ax = np.clip(np.abs(xn), 0, 1)
        shape = np.clip(1 - ax ** 1.7, 0, 1)
        top = 235 * openness * shape
        bot = 150 * openness * shape
        d_top, d_bot = yn + top, bot - yn
        mask = smooth(np.minimum(d_top, d_bot), 0, 7) * (np.abs(xn) < 1)
        mask = mask + (1 - mask) * smooth(zoom, 2.0, 4.0)

        edge = np.clip(np.minimum(d_top, d_bot) / 55.0, 0, 1)
        shade = 0.35 + 0.65 * edge ** 0.6

        # sklera
        lum = 0.95 * shade + 0.08 * (self.noise - 0.5)
        col = np.stack([lum, lum * 0.93, lum * 0.93], -1)
        vein = self._veins_at(PX, PY) * (0.65 + 0.35 * heart) * (0.4 + 0.6 * ax)
        col = col * (1 - vein[..., None] * 0.85) + vein[..., None] * np.array([0.85, 0.05, 0.05]) * 0.9

        # iris
        ix, iy = PX - icx, PY - icy
        r = np.sqrt(ix ** 2 + iy ** 2) / (135.0 + 4 * math.sin(t * 2))
        ang = np.arctan2(iy, ix)
        fibers = 0.55 + 0.45 * np.cos(ang * 38 + 3 * np.sin(ang * 7 + t * 0.5) + r * 6)
        iris = np.stack([0.95 * fibers, 0.06 * fibers, 0.04 * fibers], -1)
        iris *= (0.55 + 0.75 * (1 - r ** 2))[..., None]
        iris *= np.clip(1.35 - r, 0.15, 1)[..., None] * (1.0 + 0.15 * heart)
        iris = iris * (1 - 0.85 * smooth(r, 0.78, 1.0)[..., None])
        in_iris = smooth(1.0 - r, 0.0, 0.06)[..., None]
        col = col * (1 - in_iris) + iris * in_iris

        # vertikal qorachiq
        pw = (12 + 7 * heart + 3 * math.sin(t * 1.3)) * (1 - 0.7 * click) + 3
        ph = 125 * (1 - 0.15 * click)
        pr = np.sqrt((ix / pw) ** 2 + (iy / ph) ** 2)
        in_pupil = smooth(1.0 - pr, 0.0, 0.25)[..., None]
        col = col * (1 - in_pupil)
        col = col + (np.exp(-np.clip(pr - 1, 0, None) * 2.2)[..., None] * 0.35
                     * np.array([0.9, 0.0, 0.0]) * (1 - in_pupil))
        hl = np.exp(-(((ix + 38) ** 2 + (iy + 42) ** 2) / (2 * 6.0 ** 2)))[..., None]
        col = col + hl * 0.9 * in_iris

        # fon
        flick = (rng.random((self.rows, self.cols)) < 0.04).astype(np.float32)
        bg = 0.07 + 0.08 * self.noise + 0.35 * flick
        bg_rgb = np.stack([bg * 1.1, bg * 0.45, bg * 0.45], -1)
        halo = np.exp(-np.clip(-np.minimum(d_top, d_bot), 0, None) / 40.0) * (openness > 0.02)
        bg_rgb = bg_rgb + halo[..., None] * np.array([0.22, 0.0, 0.0])
        m = mask[..., None]
        out = col * m + bg_rgb * (1 - m)

        # qon tomchilari
        self._update_drips(t, openness)
        blood = np.zeros((self.rows, self.cols), np.float32)
        for dx, t0, sp, ln in self.drips:
            c = int(np.clip(dx / self.cw, 0, self.cols - 1))
            y_lid = CY + 150 * openness * max(0.0, 1 - (abs(dx - CX) / HALF_W) ** 1.7) + 8
            head = y_lid + (t - t0) * sp
            r0 = int(y_lid // self.ch)
            r1 = int(min(head // self.ch, self.rows - 1))
            for rr in range(max(r0, 0), r1 + 1):
                fade = 1 - (head - rr * self.ch) / ln
                blood[rr, c] = max(blood[rr, c], float(np.clip(fade, 0.25, 1.0)))
        out = out + blood[..., None] * np.array([0.9, 0.02, 0.02])
        return np.clip(out, 0, 1)

    def _update_drips(self, t, openness):
        if openness > 0.5 and t - self.last_drip > 0.45 and self.rng.random() < 0.5 and t > 2.0:
            self.drips.append([CX + self.rng.uniform(-170, 170), t,
                               self.rng.uniform(40, 110), self.rng.uniform(80, 200)])
            self.last_drip = t
        self.drips = [d for d in self.drips if (t - d[1]) * d[2] < 330]


# -------------------------------------------------------- "rejissyor" (hodisalar)
class Director:
    """Miltillash, glitch, bosish va zoom holatlarini boshqaradi."""

    def __init__(self, rng):
        self.rng = rng
        self.next_blink = 1.2
        self.blink_t = -9.0
        self.next_glitch = 3.0
        self.glitch_t = 0.0
        self.click = 0.0
        self.zoom_p = 0.0
        self.auto_press_until = -1.0
        self.next_auto_press = 6.0
        self.next_auto_zoom = 14.0
        self.auto_zoom_until = -1.0

    @staticmethod
    def wander(t):
        x = CX + 250 * math.sin(t * 0.7) + 80 * math.sin(t * 1.9)
        y = CY + 110 * math.sin(t * 0.5 + 1) + 40 * math.sin(t * 2.3)
        return x, y

    def update(self, t, dt, pressed, held_for, auto):
        if t >= self.next_blink:
            self.blink_t = t
            self.next_blink = t + self.rng.uniform(2.5, 6.0)
            self.glitch_t = max(self.glitch_t, t - 0.4) if self.rng.random() < 0.3 else self.glitch_t
        db = t - self.blink_t
        blink = math.sin(db / 0.28 * math.pi) if 0 <= db < 0.28 else 0.0
        if t >= self.next_glitch:
            self.glitch_t = t
            self.next_glitch = t + self.rng.uniform(4.0, 9.0)
        glitch = max(0.0, 1 - (t - self.glitch_t) / 0.6) if t - self.glitch_t >= 0 else 0.0
        zoom_target = 1.0 if held_for > 0.6 else 0.0
        if auto:
            if t >= self.next_auto_press:
                self.auto_press_until = t + 0.25
                self.next_auto_press = t + self.rng.uniform(5.0, 10.0)
            if t >= self.next_auto_zoom:
                self.auto_zoom_until = t + 4.0
                self.next_auto_zoom = t + self.rng.uniform(18.0, 28.0)
            pressed = pressed or t < self.auto_press_until
            if t < self.auto_zoom_until:
                zoom_target = 1.0
        self.click += ((1.0 if pressed else 0.0) - self.click) * (1 - math.exp(-dt * 14))
        self.zoom_p += (zoom_target - self.zoom_p) * (1 - math.exp(-dt * 2.2))
        zoom = 1 + 5.5 * self.zoom_p ** 1.4
        if zoom_target and zoom > 2.5:
            glitch = max(glitch, 0.25)
        return blink, self.click, zoom, glitch


# ------------------------------------------------------- belgilarni rasmga aylantirish
def build_atlas(cw, ch):
    from PIL import Image, ImageDraw, ImageFont
    size = max(6, round(cw / 0.602))
    font = None
    for p in FONT_PATHS:
        if os.path.exists(p):
            try:
                font = ImageFont.truetype(p, size)
                break
            except Exception:
                pass
    if font is None:
        try:
            font = ImageFont.load_default(size)
        except TypeError:
            font = ImageFont.load_default()
    atlas = np.zeros((len(RAMP), ch, cw), np.float32)
    yoff = int(round((ch - size * 1.17) / 2))
    for i, c in enumerate(RAMP):
        if c == " ":
            continue
        im = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(im).text((0, yoff), c, fill=255, font=font)
        atlas[i] = np.asarray(im, np.float32) / 255.0
    return atlas


def grid_to_image(atlas, rgb, cw, ch):
    """Belgilar to'rini (rows x cols x 3) piksellar rasmiga aylantiradi. Tez variant (uint8)."""
    rows, cols, _ = rgb.shape
    lum = rgb.max(-1)
    idx = np.clip((lum ** 0.85 * (len(RAMP) - 1) + 0.5).astype(np.int32), 0, len(RAMP) - 1)
    norm = rgb / np.maximum(lum, 1e-3)[..., None]
    color = np.clip(norm * (0.55 + 0.65 * lum[..., None]) * 1.2, 0, 1)
    color = (color * 255.0 + 0.5).astype(np.uint16)                 # rows, cols, 3
    a8 = (atlas * 255.0 + 0.5).astype(np.uint16)                    # len(RAMP), ch, cw
    glyph = a8[idx]                                                # rows, cols, ch, cw
    out = np.empty((rows, ch, cols, cw, 3), np.uint8)
    g = glyph.transpose(0, 2, 1, 3)                                # rows, ch, cols, cw
    for k in range(3):
        out[..., k] = (g * color[:, None, :, None, k]) // 255
    return out.reshape(rows * ch, cols * cw, 3)


def window_fx(img, g, rng):
    out = img.copy()
    shift = int(2 + 12 * g)
    out[..., 0] = np.roll(img[..., 0], shift, axis=1)
    out[..., 2] = np.roll(img[..., 2], -shift, axis=1)
    if g > 0.02:
        h = img.shape[0]
        for _ in range(int(2 + 8 * g)):
            y0 = int(rng.integers(0, h - 30))
            hh = int(rng.integers(6, 60))
            sh = int(rng.integers(-90, 90) * g)
            out[y0:y0 + hh] = np.roll(out[y0:y0 + hh], sh, axis=1)
        if rng.random() < 0.4 * g:
            y0 = int(rng.integers(0, h - 8))
            out[y0:y0 + 4] = 0
    return out
