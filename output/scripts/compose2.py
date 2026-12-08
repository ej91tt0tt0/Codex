"""Face-swap the reference short (screen recording) and redraw clean map UI.
Usage: python3 compose2.py WORKERS [--preview i ...]
"""
import sys, os
sys.path.insert(0, '/tmp/claude-0/s/288369063229')
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool

S = '/tmp/claude-0/s/288369063229/scratchpad/'
OUTDIR = S + 'out2/'
os.makedirs(OUTDIR, exist_ok=True)
W, H = 1080, 1920
FIRST, LAST = 18, 380
MAP_START = 147
CITIES = [  # (start frame, name, sub)
    (147, 'Shanghai', '上海市 · 中国'),
    (208, 'London', 'イギリス · UK'),
    (268, 'New York', 'アメリカ · USA'),
    (326, 'Tokyo', '東京都 · 日本'),
]
F_INTER = '/usr/share/fonts/opentype/inter/'
F_JA = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'
TEAL = (11, 120, 120); LIGHT_TEAL = (215, 238, 238); DARK = (32, 33, 36); GREY = (95, 99, 104)
def font(n, s): return ImageFont.truetype(F_INTER + n, s)

# ---- overlay masks (YouTube UI baked into the recording) ----
ref_white = cv2.imread(S + 'rec/0030.png', 0)
icon = np.zeros((H, W), np.uint8)
strip = (slice(960, 1820), slice(930, W))
icon[strip] = (ref_white[strip] < 242).astype(np.uint8) * 255
icon = cv2.dilate(icon, np.ones((9, 9), np.uint8))
icon[0:16, :] = 255
white_mask = icon.copy()
white_mask[0:92, :] = 255
white_mask[1792:, :] = 255

def rr(d, b, r, **k): d.rounded_rectangle(b, radius=r, **k)

def make_ui(name, sub):
    ui = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    def shapes(d):
        rr(d, (16, 10, 1064, 120), 55, fill=255)
        d.ellipse((938, 1212, 1058, 1332), fill=255)
        rr(d, (934, 1376, 1064, 1546), 36, fill=255)
        rr(d, (0, 1586, W, H + 80), 52, fill=255)
    sm = Image.new('L', (W, H), 0); shapes(ImageDraw.Draw(sm))
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sh.putalpha(sm.point(lambda v: v * 70 // 255).filter(ImageFilter.GaussianBlur(14)))
    ui.alpha_composite(sh, dest=(0, 6))
    d = ImageDraw.Draw(ui)
    rr(d, (16, 10, 1064, 120), 55, fill=(255, 255, 255))
    d.text((70, 66), name, font=font('Inter-Regular.otf', 42), fill=DARK, anchor='lm')
    x, y = 1000, 66
    d.line((x - 15, y - 15, x + 15, y + 15), fill=DARK, width=5)
    d.line((x - 15, y + 15, x + 15, y - 15), fill=DARK, width=5)
    # navigate
    d.ellipse((938, 1212, 1058, 1332), fill=(255, 255, 255))
    cx, cy = 998, 1272
    d.polygon([(cx + 22, cy - 22), (cx - 4, cy + 26), (cx - 6, cy + 4), (cx - 26, cy - 2)], outline=DARK, width=5)
    # directions
    rr(d, (934, 1376, 1064, 1546), 36, fill=TEAL)
    cx, cy = 999, 1461
    d.polygon([(cx, cy - 30), (cx + 30, cy), (cx, cy + 30), (cx - 30, cy)], fill=(255, 255, 255))
    d.polygon([(cx - 10, cy + 10), (cx - 10, cy - 2), (cx + 4, cy - 2), (cx + 4, cy - 10), (cx + 16, cy + 1),
               (cx + 4, cy + 12), (cx + 4, cy + 4), (cx - 4, cy + 4), (cx - 4, cy + 10)], fill=TEAL)
    # sheet
    rr(d, (0, 1586, W, H + 80), 52, fill=(255, 255, 255))
    rr(d, (500, 1604, 580, 1613), 5, fill=(218, 220, 224))
    d.text((50, 1668), name, font=font('Inter-Regular.otf', 56), fill=DARK, anchor='lm')
    d.text((52, 1726), sub, font=ImageFont.truetype(F_JA, 32), fill=GREY, anchor='lm')
    cy = 1668
    for cx in (820, 905, 990):
        d.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), fill=(241, 243, 244))
    cx = 820
    d.polygon([(cx - 12, cy - 16), (cx + 12, cy - 16), (cx + 12, cy + 16), (cx, cy + 6), (cx - 12, cy + 16)], outline=DARK, width=3)
    cx = 905
    rr(d, (cx - 13, cy - 4, cx + 13, cy + 16), 3, outline=DARK, width=3)
    d.line((cx, cy - 18, cx, cy + 4), fill=DARK, width=3)
    d.line((cx - 8, cy - 10, cx, cy - 18, cx + 8, cy - 10), fill=DARK, width=3)
    cx = 990
    d.line((cx - 11, cy - 11, cx + 11, cy + 11), fill=DARK, width=3)
    d.line((cx - 11, cy + 11, cx + 11, cy - 11), fill=DARK, width=3)
    fb = font('Inter-SemiBold.otf', 32)
    Y0, Y1 = 1784, 1866; YM = (Y0 + Y1) // 2
    for label, x, w, primary in [('Directions', 40, 316, True), ('Share', 376, 210, False), ('Add label', 606, 260, False)]:
        rr(d, (x, Y0, x + w, Y1), 41, fill=TEAL if primary else LIGHT_TEAL)
        col = (255, 255, 255) if primary else (0, 77, 77)
        ix = x + 40
        if primary:
            d.polygon([(ix, YM - 15), (ix + 15, YM), (ix, YM + 15), (ix - 15, YM)], fill=col)
        elif label == 'Share':
            rr(d, (ix - 12, YM - 5, ix + 12, YM + 15), 3, outline=col, width=3)
            d.line((ix, YM - 21, ix, YM + 1), fill=col, width=3)
            d.line((ix - 7, YM - 14, ix, YM - 21, ix + 7, YM - 14), fill=col, width=3)
        else:
            d.line((ix - 10, YM - 19, ix - 10, YM + 21), fill=col, width=4)
            d.polygon([(ix - 10, YM - 19), (ix + 14, YM - 19), (ix + 8, YM - 9), (ix + 14, YM + 1), (ix - 10, YM + 1)], fill=col)
        d.text((ix + 28, YM), label, font=fb, fill=col, anchor='lm')
    a = np.asarray(ui).astype(np.float32) / 255
    return a[:, :, 2::-1].copy(), a[:, :, 3:4].copy()  # BGR, alpha

UIS = None
SRC = None

def init():
    global UIS, SRC
    import faceswap as fs
    globals()['fs'] = fs
    SRC = fs.source_face([S + f'src/{i:04d}.png' for i in (5, 15, 30, 40, 130, 140)])[0]
    UIS = [make_ui(n, s) for _, n, s in CITIES]

def city_idx(i):
    k = 0
    for j, (st, _, _) in enumerate(CITIES):
        if i >= st: k = j
    return k

def process(i):
    img = cv2.imread(S + f'rec/{i:04d}.png')
    is_map = MAP_START <= i <= LAST
    img = cv2.inpaint(img, icon if is_map else white_mask, 5, cv2.INPAINT_TELEA)
    img = fs.swap(img, SRC, enhance=False)[0]
    img, n = fs.swap(img, SRC)
    if is_map:
        rgb, a = UIS[city_idx(i)]
        if i < MAP_START + 6:
            a = a * ((i - MAP_START + 1) / 6)
        img = (img.astype(np.float32) * (1 - a) + rgb * 255 * a).clip(0, 255).astype(np.uint8)
    cv2.imwrite(OUTDIR + f'{i - FIRST + 1:04d}.png', img)
    return i, n

if __name__ == '__main__':
    nw = int(sys.argv[1])
    frames = [int(x) for x in sys.argv[3:]] if len(sys.argv) > 2 and sys.argv[2] == '--preview' else [i for i in range(FIRST, LAST + 1) if not os.path.exists(OUTDIR + f'{i - FIRST + 1:04d}.png')]
    os.environ['OMP_NUM_THREADS'] = '1'
    with Pool(nw, initializer=init) as p:
        miss = [i for i, n in p.imap_unordered(process, frames, chunksize=2) if n == 0]
    print('frames', len(frames), 'no-face', len(miss), sorted(miss)[:40])
