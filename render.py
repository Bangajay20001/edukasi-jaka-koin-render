#!/usr/bin/env python3
"""Original 2D renderer: Koin tenggelam, kapal ngapung. 1080x1920, 30fps, 2400 frames.
Usage: render.py START END OUTDIR   |   render.py stills f1,f2,... OUTDIR"""
import math, os, random, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, DUR = 1080, 1920, 30, 80.0
PW = 3600  # panorama width: 3 sets + ship tail
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def font(sz, bold=True):
    try: return ImageFont.truetype(FONT_B if bold else FONT_R, sz)
    except Exception: return ImageFont.load_default()

def lerp(a, b, u): return a + (b - a) * u
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def smooth(u): u = clamp(u); return u * u * u * (u * (u * 6 - 15) + 10)
def seg(t, a, b): return smooth((t - a) / (b - a)) if b > a else (1.0 if t >= b else 0.0)
def mixc(c1, c2, u): return tuple(int(lerp(c1[i], c2[i], u)) for i in range(3))
def keys(t, ks):
    if t <= ks[0][0]: return ks[0][1]
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if t <= t1: return lerp(v0, v1, smooth((t - t0) / (t1 - t0)))
    return ks[-1][1]

# ---------- background panorama (static, painted once) ----------
def build_bg():
    img = Image.new("RGB", (PW, H)); d = ImageDraw.Draw(img, "RGBA")
    # sky: pagi (kiri) -> siang (tengah) -> sore emas (kanan), vertical gradient
    stops = [(0, (86, 170, 220), (255, 214, 150)), (1620, (70, 165, 225), (190, 235, 245)),
             (2700, (250, 150, 90), (255, 205, 130)), (3600, (240, 120, 95), (255, 190, 120))]
    for x in range(0, PW, 4):
        for (x0, top0, bot0), (x1, top1, bot1) in zip(stops, stops[1:]):
            if x0 <= x <= x1:
                u = (x - x0) / (x1 - x0); top, bot = mixc(top0, top1, u), mixc(bot0, bot1, u); break
        for y in range(0, 1330, 8):
            d.rectangle([x, y, x + 4, y + 8], fill=mixc(top, bot, (y / 1330) ** 1.4))
    rnd = random.Random(7)
    # sun pagi + sore
    for sx, sy, r in [(240, 300, 95), (3180, 430, 120)]:
        for rr, a in [(r * 2.1, 40), (r * 1.5, 60)]:
            d.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=(255, 220, 140, a))
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 232, 160), outline=(30, 30, 40), width=5)
    # clouds
    for cx, cy, s in [(420, 210, 1), (980, 150, .8), (1500, 240, 1.1), (2050, 160, .9), (2550, 210, 1), (3300, 180, .85)]:
        for dx, dy, r in [(-90, 10, 55), (0, -25, 75), (95, 12, 58), (0, 22, 70)]:
            d.ellipse([cx + (dx - r) * s, cy + (dy - r * .62) * s, cx + (dx + r) * s, cy + (dy + r * .62) * s],
                      fill=(255, 255, 255, 225))
    # distant hills + cranes + containers
    for hx, hw, hh, col in [(100, 900, 260, (90, 140, 160)), (1300, 1000, 210, (80, 135, 155)), (2500, 1100, 240, (150, 110, 120))]:
        d.polygon([(hx, 1330), (hx + hw * .5, 1330 - hh), (hx + hw, 1330)], fill=col + (140,))
    def crane(x, col):
        d.line([x, 1330, x, 520], fill=col, width=22); d.line([x, 520, x + 430, 600], fill=col, width=16)
        d.line([x + 360, 588, x + 360, 820], fill=col, width=6)
        d.rectangle([x + 300, 820, x + 420, 900], fill=(200, 90, 60), outline=(25, 25, 35), width=5)
        d.line([x - 120, 1330, x, 760], fill=col, width=12); d.line([x + 130, 1330, x, 760], fill=col, width=12)
    crane(1080, (45, 70, 95)); crane(2280, (90, 60, 70))
    for i, (cx, col) in enumerate([(60, (210, 90, 60)), (60, (60, 130, 170)), (1180, (70, 160, 110)),
                                    (1180, (220, 160, 60)), (2380, (180, 80, 90)), (3380, (70, 120, 160))]):
        cy = 1330 - 95 - (i % 2) * 100
        d.rectangle([cx, cy, cx + 300, cy + 95], fill=col, outline=(25, 25, 35), width=5)
        for k in range(1, 6): d.line([cx + k * 50, cy + 6, cx + k * 50, cy + 89], fill=(0, 0, 0, 70), width=5)
    # ---- kapal baja raksasa set 1 (hook, kanan atas) ----
    def ship(x, y, s, hull, name):
        # hull
        d.polygon([(x, y), (x + 980 * s, y), (x + 880 * s, y + 300 * s), (x + 130 * s, y + 300 * s)],
                  fill=hull, outline=(20, 22, 32))
        d.line([(x, y), (x + 980 * s, y), (x + 880 * s, y + 300 * s), (x + 130 * s, y + 300 * s), (x, y)],
               fill=(20, 22, 32), width=int(8 * s) + 2)
        d.rectangle([x + 60 * s, y + 210 * s, x + 920 * s, y + 245 * s], fill=(190, 60, 50))
        for i in range(7):
            px = x + (150 + i * 115) * s
            d.ellipse([px, y + 95 * s, px + 52 * s, y + 147 * s], fill=(255, 230, 150), outline=(20, 22, 32), width=4)
        # superstructure + funnel + mast
        d.rectangle([x + 620 * s, y - 300 * s, x + 900 * s, y], fill=(240, 242, 245), outline=(20, 22, 32), width=6)
        for r in range(3):
            for c in range(3):
                d.rectangle([x + (655 + c * 82) * s, y + (-265 + r * 82) * s, x + (712 + c * 82) * s, y + (-222 + r * 82) * s],
                            fill=(90, 160, 200), outline=(20, 22, 32), width=3)
        d.rectangle([x + 700 * s, y - 470 * s, x + 810 * s, y - 300 * s], fill=(200, 60, 50), outline=(20, 22, 32), width=6)
        d.rectangle([x + 700 * s, y - 470 * s, x + 810 * s, y - 415 * s], fill=(35, 38, 48))
        d.line([x + 220 * s, y, x + 220 * s, y - 430 * s], fill=(35, 38, 48), width=int(10 * s) + 2)
        d.polygon([(x + 220 * s, y - 430 * s), (x + 330 * s, y - 395 * s), (x + 220 * s, y - 360 * s)], fill=(240, 190, 50))
        d.text((x + 300 * s, y + 20 * s), name, font=font(int(64 * s)), fill=(255, 255, 255),
               stroke_width=3, stroke_fill=(20, 22, 32))
    ship(250, 700, 0.95, (52, 78, 105), "BAJA")
    # perahu kecil set 2 latar
    d.polygon([(1980, 1240), (2380, 1240), (2300, 1330), (2050, 1330)], fill=(150, 85, 50), outline=(25, 25, 35))
    d.line([(1980, 1240), (2380, 1240), (2300, 1330), (2050, 1330), (1980, 1240)], fill=(25, 25, 35), width=6)
    d.line([2180, 1240, 2180, 900], fill=(90, 60, 40), width=10)
    d.polygon([(2180, 910), (2180, 1220), (2340, 1220)], fill=(250, 245, 230), outline=(25, 25, 35))
    # kapal set 3 (sore, kanan) — lambung besar buat mekanisme
    ship(2580, 690, 1.0, (70, 62, 95), "BAJA")
    # ---- dapur perahu set 2 (kiri) ----
    x = 1360
    d.rectangle([x, 980, x + 430, 1330], fill=(245, 225, 190), outline=(25, 25, 35), width=6)
    for i in range(6): d.line([x + 12, 1030 + i * 52, x + 418, 1030 + i * 52], fill=(210, 180, 140), width=4)
    d.polygon([(x - 40, 990), (x + 215, 830), (x + 470, 990)], fill=(185, 70, 55), outline=(25, 25, 35))
    for i in range(7):
        d.line([x - 10 + i * 72, 985, x + 60 + i * 55, 862], fill=(150, 50, 42), width=6)
    d.rectangle([x + 30, 855, x + 400, 945], fill=(120, 70, 45), outline=(25, 25, 35), width=5)
    d.text((x + 48, 878), "DAPUR PERAHU", font=font(44), fill=(255, 240, 200))
    for i, col in enumerate([(200, 200, 210), (170, 175, 190), (215, 215, 225)]):  # panci gantung
        px = x + 80 + i * 125
        d.line([px + 35, 1165, px + 35, 1210], fill=(40, 40, 50), width=5)
        d.rectangle([px, 1210, px + 72, 1270], fill=col, outline=(25, 25, 35), width=4)
    # papan Archimedes set 3 kiri
    x = 2220
    d.rectangle([x + 95, 1150, x + 125, 1330], fill=(110, 75, 45))
    d.rectangle([x, 1010, x + 230, 1160], fill=(140, 95, 55), outline=(25, 25, 35), width=6)
    d.text((x + 18, 1040), "AIR", font=font(52), fill=(255, 240, 200))
    d.text((x + 18, 1100), "MENDORONG", font=font(30), fill=(255, 240, 200))
    # dermaga
    d.rectangle([0, 1330, PW, 1510], fill=(150, 105, 70))
    for i in range(0, PW, 90):
        d.line([i, 1330, i - 40, 1510], fill=(115, 78, 50), width=6)
    for y in (1385, 1445): d.line([0, y, PW, y], fill=(120, 82, 52), width=5)
    d.rectangle([0, 1330, PW, 1352], fill=(175, 128, 84))
    # tiang lampu, peti, ban, tali
    for lx in (1010, 2090, 3170):
        d.line([lx, 1330, lx, 880], fill=(40, 48, 60), width=14)
        d.ellipse([lx - 42, 800, lx + 42, 884], fill=(255, 235, 170), outline=(25, 25, 35), width=5)
    for cx, cy, s in [(880, 1180, 150), (880, 1040, 130), (1960, 1190, 140), (3040, 1180, 150)]:
        d.rectangle([cx, cy, cx + s, cy + s], fill=(190, 145, 95), outline=(90, 60, 35), width=6)
        d.line([cx, cy, cx + s, cy + s], fill=(150, 110, 70), width=6)
        d.line([cx + s, cy, cx, cy + s], fill=(150, 110, 70), width=6)
    # air
    for y in range(1510, H, 6):
        d.rectangle([0, y, PW, y + 6], fill=mixc((38, 140, 180), (14, 62, 105), (y - 1510) / 410))
    d.rectangle([0, 1504, PW, 1522], fill=(190, 235, 250))
    for _ in range(130):  # tekstur air statis
        wx, wy = rnd.uniform(0, PW), rnd.uniform(1540, 1900); wl = rnd.uniform(30, 110)
        d.line([wx, wy, wx + wl, wy], fill=(255, 255, 255, rnd.randint(18, 48)), width=4)
    for _ in range(90):  # gelembung bawah air
        bx, by, br = rnd.uniform(0, PW), rnd.uniform(1560, 1890), rnd.uniform(4, 13)
        d.ellipse([bx - br, by - br, bx + br, by + br], outline=(200, 240, 255, 90), width=3)
    # vignette lembut
    vig = Image.new("L", (PW, H), 0); vd = ImageDraw.Draw(vig)
    vd.ellipse([-PW * .25, -H * .3, PW * 1.25, H * 1.35], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new("RGB", (PW, H), (10, 14, 30))
    img = Image.composite(img, dark, vig.point(lambda v: 90 + int(v * 0.65)))
    return img

BG = build_bg()

# ---------- karakter ----------
def draw_char(d, cx, feet, h, kind, pose, t, seed=0, tilt=0.0):
    """kind: jaka|teman. pose: dict armL/armR=(dx,dy) rel bahu dlm unit h, mouth, eyes, legswing"""
    u = h / 640.0
    bob = math.sin(t * 2.2 + seed) * 5 * u + pose.get("bob", 0)
    feet_y = feet + bob * 0.3
    # contact shadow (di tanah, tidak ikut bob)
    d.ellipse([cx - 120 * u, feet - 16 * u, cx + 120 * u, feet + 20 * u], fill=(0, 0, 0, 80))
    hip_y = feet_y - 150 * u
    swing = pose.get("legswing", 0) * u
    leg_col = (38, 48, 88) if kind == "jaka" else (60, 60, 70)
    for sgn, sw in [(-1, swing), (1, -swing)]:
        fx, fy = cx + sgn * 52 * u + sw, feet_y - abs(sw) * 0.35
        d.line([cx + sgn * 34 * u, hip_y, fx, fy - 8 * u], fill=(255, 255, 255), width=int(34 * u))
        d.line([cx + sgn * 34 * u, hip_y, fx, fy - 8 * u], fill=leg_col, width=int(19 * u))
        d.ellipse([fx - 30 * u, fy - 20 * u, fx + 34 * u, fy + 4 * u], fill=(30, 30, 40),
                  outline=(255, 255, 255), width=int(5 * u))
    # badan bean
    body_col = (168, 58, 46) if kind == "jaka" else (35, 140, 150)
    bw, btop, bbot = 106 * u, hip_y - 235 * u, hip_y + 28 * u
    for grow, col in [(15 * u, (255, 255, 255)), (0, body_col)]:
        d.rounded_rectangle([cx - bw - grow, btop - grow, cx + bw + grow, bbot + grow],
                            radius=95 * u + grow, fill=col)
    d.rounded_rectangle([cx - bw, btop, cx + bw, bbot], radius=95 * u, outline=(20, 20, 28), width=int(5 * u))
    if kind == "jaka":  # tali silang kuning + kancing emas
        d.line([cx - 78 * u, btop + 26 * u, cx + 78 * u, bbot - 40 * u], fill=(232, 210, 122), width=int(19 * u))
        d.line([cx + 78 * u, btop + 26 * u, cx - 78 * u, bbot - 40 * u], fill=(232, 210, 122), width=int(19 * u))
        d.ellipse([cx - 13 * u, (btop + bbot) / 2 - 30 * u, cx + 13 * u, (btop + bbot) / 2 - 4 * u],
                  fill=(240, 200, 80), outline=(20, 20, 28), width=3)
    else:
        d.rectangle([cx - bw + 8 * u, btop + 92 * u, cx + bw - 8 * u, btop + 128 * u], fill=(245, 200, 70))
    # lengan stik (di atas badan, tangan jelas)
    arm_col = (110, 35, 35) if kind == "jaka" else (25, 95, 105)
    hands = {}
    for side, key in [(-1, "armL"), (1, "armR")]:
        dx, dy = pose.get(key, (side * 120, 90))
        sx, sy = cx + side * 88 * u, btop + 62 * u
        hx, hy = sx + dx * u, sy + dy * u
        mx, my = (sx + hx) / 2 + side * 14 * u, (sy + hy) / 2 + 26 * u
        d.line([sx, sy, mx, my, hx, hy], fill=(255, 255, 255), width=int(32 * u), joint="curve")
        d.line([sx, sy, mx, my, hx, hy], fill=arm_col, width=int(17 * u), joint="curve")
        d.ellipse([hx - 21 * u, hy - 21 * u, hx + 21 * u, hy + 21 * u], fill=(243, 217, 184),
                  outline=(255, 255, 255), width=int(6 * u))
        hands[key] = (hx, hy)
    # kepala bulat besar
    hrx, hry = 136 * u, 140 * u
    hcx, hcy = cx + tilt * u, btop - 108 * u + bob
    skin = (243, 217, 184) if kind == "jaka" else (232, 190, 150)
    d.ellipse([hcx - hrx - 15 * u, hcy - hry - 15 * u, hcx + hrx + 15 * u, hcy + hry + 15 * u], fill=(255, 255, 255))
    d.ellipse([hcx - hrx, hcy - hry, hcx + hrx, hcy + hry], fill=skin, outline=(20, 20, 28), width=int(5 * u))
    # topi dome + garis hitam dahi
    cap = (138, 47, 29) if kind == "jaka" else (240, 150, 45)
    # dome mengikuti lengkung kepala, tepi bawah = garis dahi
    import math as _m
    _a = _m.degrees(_m.asin(34 / 140))
    d.pieslice([hcx - hrx, hcy - hry, hcx + hrx, hcy + hry], 180 + _a, 360 - _a, fill=cap)
    d.line([hcx - hrx + 6 * u, hcy - 34 * u, hcx + hrx - 6 * u, hcy - 34 * u], fill=(15, 15, 20), width=int(13 * u))
    d.arc([hcx - hrx, hcy - hry, hcx + hrx, hcy + hry], 180, 360, fill=(20, 20, 28), width=int(5 * u))
    # mata bulat besar berdekatan
    blink = 1.0 if (t * 0.45 + seed + 0.5) % 1.0 > 0.03 else 0.12
    look = pose.get("look", 0) * u
    for sgn in (-1, 1):
        ex, ey, er = hcx + sgn * 46 * u, hcy + 22 * u, 47 * u
        d.ellipse([ex - er, ey - er * blink, ex + er, ey + er * blink], fill=(255, 255, 255),
                  outline=(20, 20, 28), width=int(5 * u))
        if blink > 0.5:
            pr = 18 * u
            d.ellipse([ex + look - pr, ey - pr, ex + look + pr, ey + pr], fill=(15, 15, 20))
    # mulut O merah besar / varian
    mx, my = hcx, hcy + 96 * u
    mouth = pose.get("mouth", "o")
    if mouth == "o":
        d.ellipse([mx - 29 * u, my - 39 * u, mx + 29 * u, my + 39 * u], fill=(150, 30, 35),
                  outline=(20, 20, 28), width=int(4 * u))
    elif mouth == "wow":
        d.ellipse([mx - 36 * u, my - 46 * u, mx + 36 * u, my + 46 * u], fill=(150, 30, 35),
                  outline=(20, 20, 28), width=int(4 * u))
    elif mouth == "laugh":
        d.pieslice([mx - 52 * u, my - 46 * u, mx + 52 * u, my + 58 * u], 0, 180, fill=(150, 30, 35),
                   outline=(20, 20, 28), width=int(4 * u))
        d.rectangle([mx - 52 * u, my - 8 * u, mx + 52 * u, my + 6 * u], fill=(255, 255, 255))
    elif mouth == "smile":
        d.arc([mx - 48 * u, my - 42 * u, mx + 48 * u, my + 34 * u], 15, 165, fill=(120, 30, 35), width=int(9 * u))
    elif mouth == "flat":
        d.line([mx - 34 * u, my + 8 * u, mx + 34 * u, my + 8 * u], fill=(120, 30, 35), width=int(9 * u))
    return hands

# ---------- prop ----------
def draw_coin(d, cx, cy, r, alpha=255, spin=0.0):
    sq = abs(math.cos(spin)) * 0.75 + 0.25
    rx = r * sq
    d.ellipse([cx - rx - 10, cy - r - 10, cx + rx + 10, cy + r + 10], fill=(255, 255, 255, alpha))
    d.ellipse([cx - rx, cy - r, cx + rx, cy + r], fill=(245, 195, 60, alpha), outline=(90, 60, 10, alpha), width=6)
    d.ellipse([cx - rx * .78, cy - r * .78, cx + rx * .78, cy + r * .78], outline=(190, 140, 30, alpha), width=5)
    if sq > 0.55:
        d.text((cx, cy), "500", font=font(int(r * 0.62)), fill=(140, 95, 15, alpha), anchor="mm")
    # kilau
    d.line([cx - rx * .55, cy - r * .6, cx - rx * .15, cy - r * .85], fill=(255, 255, 230, alpha), width=9)

def draw_panci(d, cx, cy, w=300, hgt=190, alpha=255):
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - hgt / 2, cy + hgt / 2
    d.rounded_rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], radius=34, fill=(255, 255, 255, alpha))
    d.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=(175, 185, 200, alpha), outline=(25, 28, 38, alpha), width=6)
    d.ellipse([x0 + 14, y0 - 26, x1 - 14, y0 + 40], fill=(215, 225, 238, alpha), outline=(25, 28, 38, alpha), width=5)
    d.ellipse([x0 + 44, y0 - 12, x1 - 44, y0 + 28], fill=(120, 140, 165, alpha))
    for sgn in (-1, 1):
        hx = cx + sgn * (w / 2 + 34)
        d.arc([hx - 42, cy - 46, hx + 42, cy + 46], 90 if sgn < 0 else 270, 270 if sgn < 0 else 90,
              fill=(25, 28, 38, alpha), width=13)
    d.line([x0 + 42, y0 + 52, x0 + 42, y1 - 36], fill=(240, 248, 255, alpha), width=12)

def draw_bowl(d, cx, cy, w=520, alpha=255):
    # mangkuk baja lebar: setengah elips + bibir
    hh = w * 0.34
    d.pieslice([cx - w / 2 - 12, cy - hh - 12, cx + w / 2 + 12, cy + hh + 12], 0, 180, fill=(255, 255, 255, alpha))
    d.pieslice([cx - w / 2, cy - hh, cx + w / 2, cy + hh], 0, 180, fill=(175, 185, 200, alpha),
               outline=(25, 28, 38, alpha), width=6)
    d.ellipse([cx - w / 2, cy - 42, cx + w / 2, cy + 42], fill=(220, 230, 242, alpha),
              outline=(25, 28, 38, alpha), width=6)
    d.ellipse([cx - w / 2 + 52, cy - 26, cx + w / 2 - 52, cy + 26], fill=(130, 155, 185, alpha))
    d.arc([cx - w / 2 + 60, cy - hh + 40, cx + w / 2 - 60, cy + hh - 18], 25, 155,
          fill=(240, 248, 255, alpha), width=10)

def draw_raft(d, cx, cy, t):
    bob = math.sin(t * 2.4) * 7
    for i in range(4):
        x = cx - 270 + i * 138
        d.rounded_rectangle([x, cy + bob, x + 128, cy + 74 + bob], radius=20,
                            fill=(238, 205, 150), outline=(120, 85, 45), width=5)
        for k in range(3):
            d.line([x + 18 + k * 42, cy + 10 + bob, x + 18 + k * 42, cy + 64 + bob], fill=(205, 168, 110), width=4)
    return bob

def splash(d, cx, cy, u, big=1.0):
    if u <= 0 or u >= 1: return
    for i in range(16):
        ang = math.pi * (0.12 + 0.76 * i / 15)
        dist = (60 + (i % 5) * 34) * big * u
        px, py = cx + math.cos(ang) * dist * 1.5, cy - math.sin(ang) * dist * (1 - u * 0.55)
        r = (13 - u * 7) * big
        d.ellipse([px - r, py - r, px + r, py + r], fill=(220, 245, 255, int(235 * (1 - u))))
    for k in range(3):
        rr = (50 + k * 62) * big * u + 20
        d.ellipse([cx - rr * 1.7, cy - rr * 0.30, cx + rr * 1.7, cy + rr * 0.30],
                  outline=(230, 250, 255, int(220 * (1 - u))), width=6)

def arrow(d, x, y0, y1, col, wdt=17):
    d.line([x, y0, x, y1], fill=(255, 255, 255), width=wdt + 12)
    d.line([x, y0, x, y1], fill=col, width=wdt)
    s = 1 if y1 > y0 else -1
    d.polygon([(x - 30, y1 - s * 44), (x + 30, y1 - s * 44), (x, y1)], fill=col, outline=(255, 255, 255))

# ---------- timeline ----------
CAMX = [(0, 540), (17.5, 540), (21.5, 1620), (37.5, 1620), (42.5, 2700), (66, 2700), (70, 2920), (74.5, 2920), (77.5, 2700), (80, 2700)]
ZOOM = [(0, 1.0), (3.4, 1.06), (10, 1.0), (21.5, 1.0), (32, 1.05), (42.5, 1.0), (53, 1.08), (62, 1.05), (70, 1.13), (77.5, 1.0), (80, 1.0)]

def render_frame(f):
    t = f / FPS
    camx = keys(t, CAMX) + math.sin(t * 0.35) * 14
    zoom = keys(t, ZOOM)
    cw = W / zoom; ch = H / zoom
    x0 = clamp(camx - cw / 2, 0, PW - cw); y0 = clamp(960 - ch / 2, 0, H - ch)
    img = BG.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.LANCZOS).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    pan_speed = abs(keys(min(t + .1, 80), CAMX) - keys(t, CAMX)) * 10
    walking = clamp(pan_speed / 260)
    # gelombang bergerak + kilau air
    rnd = random.Random(99)
    for i in range(46):
        wx = (rnd.uniform(0, 1300) + t * (26 + i % 5 * 9)) % 1300 - 110
        wy = 1560 + (i * 73) % 330 + math.sin(t * 2 + i) * 5
        wl = 42 + (i % 4) * 26
        d.line([wx, wy, wx + wl, wy], fill=(255, 255, 255, 46), width=5)
    # posisi karakter (screen space, kaki di dermaga y=1462)
    jaka_x = keys(t, [(0, 300), (17.5, 300), (21.5, 350), (37.5, 320), (42.5, 300), (80, 300)])
    teman_x = keys(t, [(0, 800), (17.5, 800), (21.5, 760), (80, 790)])
    feet = 1462
    ch_h = 660 * (0.96 + zoom * 0.04)
    # pose Jaka
    jp = {"mouth": "o", "look": 6}
    if t < 3.4: jp.update(armR=(150, -300), armL=(-110, 80))            # pegang koin tinggi
    elif t < 7.2: jp.update(armR=(190, -190), armL=(-120, 60), mouth="wow", look=12)  # lempar
    elif t < 17.5: jp.update(armR=(120, 40), armL=(-110, 90), mouth="flat", look=10)
    elif t < 24.8: jp.update(armR=(150, -120), armL=(60, -60), mouth="o")  # ambil panci
    elif t < 32.4: jp.update(armR=(130, 70), armL=(-110, 90), mouth="flat", look=10)
    elif t < 37.6: jp.update(armR=(170, 10), armL=(-110, 90), mouth="smile")
    elif t < 43.3: jp.update(armR=(150, -40), armL=(40, 30), mouth="o")   # pipihkan/tempa mangkuk
    elif t < 49.9: jp.update(armR=(180, 60), armL=(-120, 70), mouth="wow", look=12)
    elif t < 67.9: jp.update(armR=(185, -60), armL=(-120, 80), mouth="smile", look=12)  # tunjuk mekanisme
    elif t < 75.2: jp.update(armR=(190, -260), armL=(-110, 80), mouth="wow", look=12)   # tunjuk kapal
    else: jp.update(armR=(175, -120), armL=(-175, -120), mouth="laugh")   # punchline tangan lebar
    if 33.8 < t < 37.6: jp["look"] = math.sin(t * 7) * 12  # menggeleng (mata/tilt)
    jaka_tilt = math.sin(t * 7) * 14 if 33.8 < t < 37.6 else 0
    if walking > 0.1:
        jp["legswing"] = math.sin(t * 9) * 52 * walking; jp["bob"] = -abs(math.sin(t * 9)) * 14 * walking
    # pose teman
    tp = {"mouth": "smile", "look": -8}
    if t < 3.4: tp.update(armL=(-110, 90), armR=(150, -320), mouth="wow")       # nunjuk kapal
    elif t < 10.3: tp.update(armL=(-150, -140), armR=(120, 60), mouth="laugh", bob=math.sin(t * 10) * 9)
    elif t < 21.9: tp.update(armL=(-110, 80), armR=(155, -320), mouth="laugh", bob=math.sin(t * 9) * 8)
    elif t < 29.5: tp.update(armL=(-130, 30), armR=(130, 30), mouth="smile")
    elif t < 32.4: tp.update(armL=(-175, -90), armR=(175, -90), mouth="flat", bob=math.sin(t * 6) * 6)  # angkat bahu
    elif t < 43.3: tp.update(armL=(-120, 70), armR=(115, 90), mouth="flat", look=-12)
    elif t < 49.9: tp.update(armL=(-95, -210), armR=(120, 80), mouth="wow", look=-12)  # bengong + tepuk pipi
    elif t < 67.9: tp.update(armL=(-150, -40), armR=(120, 80), mouth="o", look=-12)
    elif t < 75.2: tp.update(armL=(-110, 80), armR=(155, -320), mouth="wow")
    else: tp.update(armL=(-160, -160), armR=(160, -160), mouth="laugh", bob=math.sin(t * 8) * 8)
    if walking > 0.1:
        tp["legswing"] = math.sin(t * 9 + 2) * 52 * walking; tp["bob"] = tp.get("bob", 0) - abs(math.sin(t * 9 + 2)) * 14 * walking

    # karakter di atas prop tengah (x terpisah, tidak tembus)
    draw_char(d, teman_x, feet, ch_h * 0.96, "teman", tp, t, seed=2.1)
    draw_char(d, jaka_x, feet, ch_h, "jaka", jp, t, seed=0.0, tilt=jaka_tilt)
    # --- prop foreground (di depan dermaga, depth jelas, tidak tembus karakter) ---
    water_y = 1565
    # koin: dipegang -> dilempar -> tenggelam
    if t < 4.6:
        coin_pos = (jaka_x + 235, 700 + math.sin(t * 2.2) * 8); draw_coin(d, *coin_pos, 118, spin=t * 1.2)
        for k in range(3):  # kilau bintang
            sx, sy = coin_pos[0] + 120, coin_pos[1] - 105 + k * 8
            d.line([sx - 26, sy, sx + 26, sy], fill=(255, 245, 180), width=7)
            d.line([sx, sy - 26, sx, sy + 26], fill=(255, 245, 180), width=7)
    elif t < 11.5:
        u = seg(t, 4.6, 6.5)
        cx = lerp(jaka_x + 235, 600, u); cy = lerp(700, water_y, u * u) - math.sin(u * math.pi) * 190
        if t >= 6.5:
            su = seg(t, 6.5, 10.5); cy = lerp(water_y, 1845, su); cx = 600
            draw_coin(d, cx, cy, 92, alpha=int(255 - su * 150), spin=t * 3)
        else:
            draw_coin(d, cx, cy, 108, spin=t * 9)
        splash(d, 600, water_y + 8, (t - 6.5) / 1.15, 1.0)
    # panci tenggelam (set2 awal)
    if 21.0 <= t < 32.4:
        if t < 23.6:
            draw_panci(d, 560, 1235 + math.sin(t * 2.2) * 7, 330, 210)
        elif t < 24.8:
            u = seg(t, 23.6, 24.8); draw_panci(d, lerp(560, 585, u), lerp(1235, water_y, u * u), 330, 210)
        else:
            su = seg(t, 24.8, 28.6)
            draw_panci(d, 585, lerp(water_y + 40, 1860, su), 300, 190, alpha=int(255 - su * 165))
            splash(d, 585, water_y + 8, (t - 24.8) / 1.25, 1.35)
    # rakit gabus + panci ngapung
    if 32.4 <= t < 38.6:
        u = seg(t, 32.4, 33.6)
        bob = draw_raft(d, 585, lerp(1780, water_y + 26, u), t)
        draw_panci(d, 585, lerp(1680, water_y - 62, u) + bob, 310, 200)
        splash(d, 585, water_y + 30, (t - 33.2) / 1.0, 0.9)
    # mangkuk: dibentuk (panci memipih) -> ditaruh -> ngapung terus
    bowl_cx, bowl_cy = 575, water_y + 34 + math.sin(t * 2.4) * 8
    if 38.6 <= t < 43.3:
        u = seg(t, 38.6, 42.6)
        # tempa: panci melebar jadi mangkuk di depan Jaka, palu gag visual (bintang pukul)
        cx, cy = 560, 1265
        if u < 0.55:
            draw_panci(d, cx, cy, lerp(310, 470, u / .55), lerp(200, 130, u / .55))
        else:
            draw_bowl(d, cx, cy + 30, lerp(470, 540, (u - .55) / .45))
        if int(t * 2.4) % 2 == 0 and t < 42.4:
            d.line([cx + 130, cy - 250, cx + 40, cy - 95], fill=(120, 80, 45), width=26)
            d.rounded_rectangle([cx - 30, cy - 150, cx + 95, cy - 78], radius=16, fill=(90, 95, 110),
                                outline=(25, 28, 38), width=5)
            for k in range(5):
                ang = k * 1.26 + t
                d.line([cx + math.cos(ang) * 60, cy - 70 + math.sin(ang) * 34,
                        cx + math.cos(ang) * 105, cy - 70 + math.sin(ang) * 58], fill=(255, 220, 90), width=8)
    elif t >= 43.3:
        if t < 45.4:
            u = seg(t, 43.3, 45.4)
            cx = lerp(560, bowl_cx, u); cy = lerp(1295, bowl_cy, u * u)
            draw_bowl(d, cx, cy, 540)
        else:
            # air yang dipindahkan: highlight mengembang di bawah mangkuk (mekanisme)
            if t > 49.9:
                pu = 0.5 + 0.5 * math.sin(t * 2.6)
                d.ellipse([bowl_cx - 300 - pu * 26, bowl_cy + 66, bowl_cx + 300 + pu * 26, bowl_cy + 196],
                          fill=(150, 225, 255, 105), outline=(230, 250, 255, 190), width=6)
            draw_bowl(d, bowl_cx, bowl_cy, 540)
            splash(d, bowl_cx, water_y + 26, (t - 45.4) / 1.2, 1.1)
            # panah dorong ke atas
            if t > 53.0:
                for ax in (bowl_cx - 215, bowl_cx, bowl_cx + 215):
                    ph = (t * 0.9 + ax * 0.001) % 1.0
                    arrow(d, ax, bowl_cy + 250 - ph * 70, bowl_cy + 128 - ph * 70, (60, 220, 140))
    # koin mekanisme: kecil, panah ke bawah menang (56.7-61.8) — inset bawah air kiri, BESAR
    if 56.4 <= t < 62.2:
        u = seg(t, 56.4, 57.2) * (1 - seg(t, 61.5, 62.2))
        if u > 0:
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
            cy = 1710 + math.sin(t * 2) * 10 + seg(t, 57.2, 61.5) * 90
            draw_coin(ld, 168, cy, 98, spin=0.4)
            arrow(ld, 168, cy - 215, cy - 128, (240, 90, 70))
            arrow(ld, 278, cy + 128, cy + 52, (60, 220, 140), 12)
            layer.putalpha(layer.getchannel("A").point(lambda a: int(a * u)))
            img.alpha_composite(layer); d = ImageDraw.Draw(img, "RGBA")
    # panah lambung kapal (67.9-75.2)
    if 67.9 <= t < 75.4:
        for ax in (905, 985):
            ph = (t * 0.85 + ax * 0.0012) % 1.0
            arrow(d, ax, 1330 - ph * 55, 1210 - ph * 55, (60, 220, 140), 15)
    # gelembung naik di air
    for i in range(18):
        bx = (i * 167 + 60) % 1040 + 20
        by = 1900 - ((t * (34 + i % 4 * 13) + i * 211) % 330)
        br = 5 + i % 4 * 3
        d.ellipse([bx - br, by - br, bx + br, by + br], outline=(210, 245, 255, 120), width=3)
    return img.convert("RGB")

def main():
    if sys.argv[1] == "stills":
        frames = [int(x) for x in sys.argv[2].split(",")]; out = sys.argv[3]
    else:
        frames = range(int(sys.argv[1]), int(sys.argv[2]) + 1); out = sys.argv[3]
    os.makedirs(out, exist_ok=True)
    for f in frames:
        render_frame(f).save(os.path.join(out, f"f{f:04d}.jpg"), quality=92)
    print("done", len(list(frames)) if not isinstance(frames, range) else len(frames))

if __name__ == "__main__":
    main()
