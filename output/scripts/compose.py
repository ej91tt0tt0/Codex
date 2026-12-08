"""Compose "giant on the map" short: intro (white + pin drop) -> Tokyo -> London -> New York.
Usage: python3 compose.py WORKDIR OUT.mp4 [--preview FRAME ...]
"""
import sys, os, math, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

WD = sys.argv[1]
OUT = sys.argv[2]
PREVIEW = [int(x) for x in sys.argv[4:]] if len(sys.argv) > 3 and sys.argv[3] == '--preview' else None
W, H, FPS = 1080, 1920, 30
TOTAL = 360

F_INTER = '/usr/share/fonts/opentype/inter/'
F_JA = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'
def font(name, size): return ImageFont.truetype(F_INTER + name, size)
def jfont(size): return ImageFont.truetype(F_JA, size)

TEAL = (11, 120, 120)
LIGHT_TEAL = (215, 238, 238)
DARK = (32, 33, 36)
GREY = (95, 99, 104)

# ---------- assets ----------
def load_src(i):
    i = max(1, min(250, i))
    img = cv2.imread(f'{WD}/src/{i:04d}.png')[:, :, ::-1].astype(np.float32) / 255
    m = cv2.imread(f'{WD}/mask/{i:04d}.png', 0).astype(np.float32) / 255
    # fade the mask at the source frame's left/right/bottom edges so cut lines are soft
    ramp = np.ones(W, np.float32)
    e = 90
    ramp[:e] = np.linspace(0, 1, e); ramp[-e:] = np.linspace(1, 0, e)
    vr = np.ones(H, np.float32); vr[-140:] = np.linspace(1, 0, 140)
    m = m * ramp[None, :] * vr[:, None]
    return img, m

CITIES = {
    'tokyo': dict(file='t1.jpg', lx=0.32, sx=330, tint=(1.00, 1.00, 1.03), haze=(0.80, 0.86, 0.92),
                  name='Tokyo', sub1='日本', sub2='Japan', px=700,
                  pois=[('東京タワー', 'Tokyo Tower', 360, 560), ('芝公園', 'Shiba Park', 120, 1180),
                        ('六本木', 'Roppongi', 760, 1290)]),
    'london': dict(file='l2.jpg', lx=0.77, sx=770, tint=(1.06, 1.00, 0.92), haze=(0.95, 0.85, 0.70),
                   name='London', sub1='イギリス', sub2='UK', px=360,
                   pois=[('Big Ben', 'Recently viewed', 600, 640), ('Westminster Bridge', '', 560, 1270),
                         ('Portcullis House', '', 60, 1040)]),
    'newyork': dict(file='n1.jpg', lx=0.50, sx=300, tint=(1.03, 0.98, 1.02), haze=(0.95, 0.75, 0.70),
                    name='New York', sub1='アメリカ', sub2='USA', px=730,
                    pois=[('Empire State Building', '', 60, 520), ('Bryant Park', '', 620, 1160),
                          ('Koreatown', '', 70, 1230)]),
}

def load_bg(c):
    img = cv2.imread(f'{WD}/city/{c["file"]}')[:, :, ::-1]
    th = int(H * 1.12)
    s = th / img.shape[0]
    img = cv2.resize(img, (int(img.shape[1] * s), th), interpolation=cv2.INTER_LANCZOS4)
    tw = int(W * 1.12)
    x0 = int(c['lx'] * img.shape[1] - c['sx'] * 1.12)
    x0 = max(0, min(img.shape[1] - tw, x0))
    img = img[:, x0:x0 + tw]
    img = cv2.GaussianBlur(img, (0, 0), 0.6)
    sharp = cv2.addWeighted(img, 1.5, cv2.GaussianBlur(img, (0, 0), 2.5), -0.5, 0)
    return sharp.astype(np.float32) / 255

def rr(d, box, r, **kw): d.rounded_rectangle(box, radius=r, **kw)

def shadowed(layer_fn, blur=14, offset=(0, 6), alpha=70):
    """draw shapes on a layer and add soft drop shadow"""
    shape = Image.new('L', (W, H), 0)
    layer_fn(ImageDraw.Draw(shape), True)
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sh.putalpha(shape.point(lambda v: v * alpha // 255).filter(ImageFilter.GaussianBlur(blur)))
    base = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    base.alpha_composite(sh, dest=offset)
    return base

def pin_icon(d, cx, cy, r, color=(66, 133, 244)):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255))
    d.ellipse((cx - r + 4, cy - r + 4, cx + r - 4, cy + r - 4), fill=color)
    d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(255, 255, 255))

def make_ui(c):
    ui = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    # --- shapes for shadow
    def shapes(d, mono):
        f = 255 if mono else None
        rr(d, (40, 96, 1040, 200), 52, fill=f)            # search bar
        d.ellipse((948, 236, 1040, 328), fill=f)          # layers btn
        d.ellipse((930, 1130, 1050, 1250), fill=f)        # navigate btn
        rr(d, (930, 1280, 1050, 1400), 34, fill=f)        # directions btn
        rr(d, (0, 1440, W, H + 60), 56, fill=f)           # bottom sheet
    ui = Image.alpha_composite(ui, shadowed(shapes))
    d = ImageDraw.Draw(ui)
    # POI labels (on map, drawn first so panels are above)
    for t1, t2, x, y in c['pois']:
        pin_icon(d, x + 22, y + 22, 22)
        fnt = jfont(34) if any(ord(ch) > 0x3000 for ch in t1) else font('Inter-SemiBold.otf', 32)
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, 2), (-2, 2), (2, -2)]:
            d.text((x + 54 + dx, y + 2 + dy), t1, font=fnt, fill=(255, 255, 255))
        d.text((x + 54, y + 2), t1, font=fnt, fill=(25, 103, 210) if c['name'] != 'Tokyo' else (20, 20, 20))
        if t2:
            f2 = font('Inter-Medium.otf', 24)
            for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
                d.text((x + 54 + dx, y + 42 + dy), t2, font=f2, fill=(255, 255, 255))
            d.text((x + 54, y + 42), t2, font=f2, fill=GREY)
    # search bar
    rr(d, (40, 96, 1040, 200), 52, fill=(255, 255, 255))
    d.text((96, 148), c['name'], font=font('Inter-Regular.otf', 42), fill=DARK, anchor='lm')
    x, y = 985, 148
    d.line((x - 16, y - 16, x + 16, y + 16), fill=DARK, width=5)
    d.line((x - 16, y + 16, x + 16, y - 16), fill=DARK, width=5)
    # layers button
    d.ellipse((948, 236, 1040, 328), fill=(255, 255, 255))
    cx, cy = 994, 282
    d.polygon([(cx, cy - 22), (cx + 24, cy - 8), (cx, cy + 6), (cx - 24, cy - 8)], outline=DARK, width=4)
    d.line([(cx - 24, cy + 4), (cx, cy + 18), (cx + 24, cy + 4)], fill=DARK, width=4)
    # navigate button
    d.ellipse((930, 1130, 1050, 1250), fill=(255, 255, 255))
    cx, cy = 990, 1190
    d.polygon([(cx + 22, cy - 22), (cx - 4, cy + 26), (cx - 6, cy + 4), (cx - 26, cy - 2)], outline=DARK, width=5)
    # directions button
    rr(d, (930, 1280, 1050, 1400), 34, fill=TEAL)
    cx, cy = 990, 1340
    d.polygon([(cx, cy - 30), (cx + 30, cy), (cx, cy + 30), (cx - 30, cy)], fill=(255, 255, 255))
    d.polygon([(cx - 10, cy + 10), (cx - 10, cy - 2), (cx + 4, cy - 2), (cx + 4, cy - 10), (cx + 16, cy + 1),
               (cx + 4, cy + 12), (cx + 4, cy + 4), (cx - 4, cy + 4), (cx - 4, cy + 10)], fill=TEAL)
    # bottom sheet
    rr(d, (0, 1440, W, H + 60), 56, fill=(255, 255, 255))
    rr(d, (500, 1462, 580, 1472), 5, fill=(218, 220, 224))
    d.text((60, 1530), c['name'], font=font('Inter-Regular.otf', 58), fill=DARK, anchor='lm')
    d.text((60, 1600), c['sub1'], font=jfont(32), fill=GREY, anchor='lm')
    d.text((60, 1645), c['sub2'], font=font('Inter-Regular.otf', 30), fill=GREY, anchor='lm')
    # sheet icons (bookmark, share, close)
    for i, cx in enumerate((820, 905, 990)):
        d.ellipse((cx - 34, 1496, cx + 34, 1564), fill=(241, 243, 244))
    cx, cy = 820, 1530
    d.polygon([(cx - 12, cy - 16), (cx + 12, cy - 16), (cx + 12, cy + 16), (cx, cy + 6), (cx - 12, cy + 16)], outline=DARK, width=3)
    cx = 905
    rr(d, (cx - 13, cy - 4, cx + 13, cy + 16), 3, outline=DARK, width=3)
    d.line((cx, cy - 18, cx, cy + 4), fill=DARK, width=3)
    d.line((cx - 8, cy - 10, cx, cy - 18, cx + 8, cy - 10), fill=DARK, width=3)
    cx = 990
    d.line((cx - 11, cy - 11, cx + 11, cy + 11), fill=DARK, width=3)
    d.line((cx - 11, cy + 11, cx + 11, cy - 11), fill=DARK, width=3)
    # action chips
    fb = font('Inter-SemiBold.otf', 32)
    chips = [('Directions', 44, 1712, 316, True), ('Share', 340, 1712, 210, False), ('Add label', 530 + 46, 1712, 260, False)]
    chips = [('Directions', 44, 316, True), ('Share', 380, 210, False), ('Add label', 610, 260, False)]
    for label, x, w, primary in chips:
        rr(d, (x, 1700, x + w, 1786), 43, fill=TEAL if primary else LIGHT_TEAL)
        col = (255, 255, 255) if primary else (0, 77, 77)
        ix = x + 40
        if primary:
            d.polygon([(ix, 1743 - 15), (ix + 15, 1743), (ix, 1743 + 15), (ix - 15, 1743)], fill=col)
        elif label == 'Share':
            rr(d, (ix - 12, 1738, ix + 12, 1758), 3, outline=col, width=3)
            d.line((ix, 1722, ix, 1744), fill=col, width=3)
            d.line((ix - 7, 1729, ix, 1722, ix + 7, 1729), fill=col, width=3)
        else:
            d.line((ix - 10, 1724, ix - 10, 1764), fill=col, width=4)
            d.polygon([(ix - 10, 1724), (ix + 14, 1724), (ix + 8, 1734), (ix + 14, 1744), (ix - 10, 1744)], fill=col)
        d.text((ix + 28, 1743), label, font=fb, fill=col, anchor='lm')
    a = np.asarray(ui).astype(np.float32) / 255
    return a[:, :, :3], a[:, :, 3:4]

def make_pin(size=150):
    im = Image.new('RGBA', (size, int(size * 1.45)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = size // 2 - 6
    cx, cy = size // 2, r + 6
    d.polygon([(cx - r * 0.82, cy + r * 0.55), (cx + r * 0.82, cy + r * 0.55), (cx, im.height - 4)], fill=(234, 67, 53))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(234, 67, 53))
    d.ellipse((cx - r * 0.38, cy - r * 0.38, cx + r * 0.38, cy + r * 0.38), fill=(165, 14, 14))
    d.ellipse((cx - r * 0.75, cy - r * 0.8, cx - r * 0.2, cy - r * 0.35), fill=(255, 120, 110))
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    a = np.asarray(im).astype(np.float32) / 255
    return a

# ---------- helpers ----------
def over(dst, rgb, a, x, y):
    """alpha-composite rgb/a (h,w,3)/(h,w,1) onto dst at x,y with clipping"""
    h, w = a.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return
    sa = a[y0 - y:y1 - y, x0 - x:x1 - x]
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - sa) + rgb[y0 - y:y1 - y, x0 - x:x1 - x] * sa

def zoom(img, s, cx=W / 2, cy=H / 2):
    M = np.float32([[s, 0, cx - s * cx], [0, s, cy - s * cy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def ease(t): return t * t * (3 - 2 * t)
def ease_out(t): return 1 - (1 - t) ** 3

def bounce_out(t):
    n, d = 7.5625, 2.75
    if t < 1 / d: return n * t * t
    if t < 2 / d: t -= 1.5 / d; return n * t * t + 0.75
    if t < 2.5 / d: t -= 2.25 / d; return n * t * t + 0.9375
    t -= 2.625 / d; return n * t * t + 0.984375

def person_layer(src_i, scale, cx, bottom, tint=(1, 1, 1), haze=None, haze_amt=0.0):
    img, m = load_src(src_i)
    pw, ph = int(W * scale), int(H * scale)
    img = cv2.resize(img, (pw, ph), interpolation=cv2.INTER_AREA)
    m = cv2.resize(m, (pw, ph), interpolation=cv2.INTER_AREA)[:, :, None]
    img = img * np.array(tint, np.float32)
    if haze is not None:
        img = img * (1 - haze_amt) + np.array(haze, np.float32) * haze_amt
    # soft rim light from scene to blend edges
    return np.clip(img, 0, 1), m, int(cx - pw / 2), int(bottom - ph)

# ---------- scenes ----------
SCENES = [('tokyo', 96, 186, 72), ('london', 186, 276, 20), ('newyork', 276, 360, 166)]
bgs = {k: load_bg(c) for k, c in CITIES.items()}
uis = {k: make_ui(c) for k, c in CITIES.items()}
pin = make_pin()

def city_frame(key, f, start, end, src0):
    c = CITIES[key]
    t = (f - start) / (end - start)
    bg = bgs[key]
    # ken burns: crop 1.12x bg -> slow push in
    s = 1.0 + 0.06 * t
    bh, bw = bg.shape[:2]
    cw, ch = int(W * 1.12 / s), int(H * 1.12 / s)
    x0 = (bw - cw) // 2; y0 = (bh - ch) // 2
    frame = cv2.resize(bg[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
    sc = 0.64 * (1 + 0.05 * t)
    rgb, a, px, py = person_layer(src0 + (f - start), sc, c['px'], 1530, c['tint'], c['haze'], 0.06)
    # soft contact shadow / glow behind person to seat them into the scene
    over(frame, rgb, a, px, py)
    return frame

def intro_frame(f):
    frame = np.ones((H, W, 3), np.float32)
    # subtle radial grey to give depth
    rgb, a, px, py = person_layer(f // 2 + 1, 0.86, W / 2, H + 40)
    # ground shadow
    sh = np.zeros((H, W), np.float32)
    cv2.ellipse(sh, (W // 2, H - 30), (380, 50), 0, 0, 360, 0.22, -1)
    sh = cv2.GaussianBlur(sh, (0, 0), 30)[:, :, None]
    frame = frame * (1 - sh)
    over(frame, rgb, a, px, py)
    # pin drop: falls from top between f=24..48, lands above head
    land_y = 610
    if f >= 22:
        t = min(1, (f - 22) / 26)
        y = -400 + (land_y + 400) * bounce_out(t)
        ph, pw = pin.shape[:2]
        over(frame, pin[:, :, :3], pin[:, :, 3:4], W // 2 - pw // 2, int(y))
    return frame

def render(f):
    if f < 72:
        return intro_frame(f)
    if f < 96:  # transition: dive into pin -> tokyo
        t = (f - 72) / 24
        a = intro_frame(71)
        za = zoom(a, 1 + 5 * ease(t) ** 1.5, W / 2, 330)
        b = city_frame('tokyo', 96, 96, 186, 72)
        zb = zoom(b, 1.35 - 0.35 * ease_out(min(1, max(0, (t - 0.3) / 0.7))))
        mix = ease(min(1, max(0, (t - 0.25) / 0.6)))
        out = za * (1 - mix) + zb * mix
        ui_rgb, ui_a = uis['tokyo']
        ua = ui_a * ease(min(1, max(0, (t - 0.6) / 0.4)))
        return out * (1 - ua) + ui_rgb * ua
    for i, (key, s, e, src0) in enumerate(SCENES):
        if s <= f < e:
            frame = city_frame(key, f, s, e, src0)
            ui_rgb, ui_a = uis[key]
            # transition into next city during last 10 frames: zoom out + blur, next zooms in
            if i + 1 < len(SCENES) and f >= e - 10:
                nk, ns, ne, nsrc = SCENES[i + 1]
                t = (f - (e - 10)) / 10
                cur = zoom(frame, 1 - 0.25 * ease(t))
                cur = cv2.GaussianBlur(cur, (0, 0), 1 + 8 * t)
                nxt = city_frame(nk, ns, ns, ne, nsrc)
                nxt = zoom(nxt, 1.4 - 0.25 * ease(t))
                nxt = cv2.GaussianBlur(nxt, (0, 0), 8 * (1 - t) + 0.01)
                m = ease(t)
                frame = cur * (1 - m) + nxt * m
                # UI swaps at mid-point
                if t >= 0.5: ui_rgb, ui_a = uis[nk]
            elif i > 0 and f < s + 8:
                t = (f - s) / 8
                frame = zoom(frame, 1.15 - 0.15 * ease_out(t))
                frame = cv2.GaussianBlur(frame, (0, 0), 6 * (1 - t) + 0.01)
            return frame * (1 - ui_a) + ui_rgb * ui_a

def to8(fr): return (np.clip(fr, 0, 1) * 255 + 0.5).astype(np.uint8)

if PREVIEW:
    for f in PREVIEW:
        Image.fromarray(to8(render(f))).save(f'{OUT}_{f:03d}.jpg', quality=88)
    sys.exit()

p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                      '-i', '-', '-an', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p',
                      '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
for f in range(TOTAL):
    p.stdin.write(to8(render(f)).tobytes())
p.stdin.close(); p.wait()
print('done', OUT)
