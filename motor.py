# -*- coding: utf-8 -*-
"""Tek prompt -> konuya uyarlanmis, bitmis video motoru.

plan.py (NVIDIA NIM: metin + tema + sahne duzeni + ikon)
  -> Pillow ile kare kare cizim (konuya ozel motif + renk temasi)
  -> ffmpeg image2pipe/libx264
  -> edge-tts Turkce seslendirme -> AAC mux
Butun ciktilar tek klasore yazilir. Hicbir elle ayar gerektirmez.
"""
import asyncio
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import plan as plan_mod

ROOT = Path(__file__).resolve().parent
CIKTILAR = ROOT / "ciktilar"
FONT_DIR = os.environ.get(
    "VF_FONT_DIR",
    str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts") + "/")


def _tool(name):
    """ffmpeg/ffprobe PATH'te olmasa bile WinGet kurulumunu bul."""
    p = shutil.which(name)
    if p:
        return p
    try:
        base = (Path.home() / "AppData" / "Local" / "Microsoft" /
                "WinGet" / "Packages")
        for q in base.glob("Gyan.FFmpeg_*/ffmpeg-*/bin/*"):
            if q.name.lower() == name.lower() + ".exe":
                return str(q)
    except Exception:
        pass
    return name


FFMPEG = _tool("ffmpeg")
FFPROBE = _tool("ffprobe")

W, H = 1280, 720
FPS = 12
SCENE_DUR = 6
DUR = 60
N = FPS * DUR

BG = (250, 247, 240)
INK = (28, 43, 51)
MUTED = (95, 94, 90)
WHITE = (255, 255, 255)
LINE = (211, 209, 199)

# Varsayilan tema; apply_theme() bunlari konuya gore degistirir.
TEAL = (15, 110, 86)
TEAL_L = (225, 245, 238)
CORAL = (216, 90, 48)
CORAL_L = (250, 236, 231)
AMBER = (186, 117, 23)
AMBER_L = (250, 238, 218)
NAVY = (31, 42, 68)

THEMES = {
    "teal":   ((15, 110, 86), (225, 245, 238), (216, 90, 48), (250, 236, 231), (186, 117, 23), (250, 238, 218)),
    "ocean":  ((24, 88, 158), (225, 238, 252), (222, 108, 52), (252, 237, 227), (30, 110, 140), (224, 242, 248)),
    "violet": ((94, 62, 158), (238, 230, 250), (206, 84, 106), (250, 230, 238), (150, 104, 30), (250, 240, 220)),
    "amber":  ((164, 98, 22), (252, 238, 213), (56, 104, 132), (228, 239, 246), (176, 70, 46), (250, 231, 225)),
    "forest": ((28, 100, 62), (226, 244, 231), (190, 112, 38), (250, 238, 222), (64, 96, 130), (230, 238, 248)),
}


def apply_theme(name):
    global TEAL, TEAL_L, CORAL, CORAL_L, AMBER, AMBER_L
    TEAL, TEAL_L, CORAL, CORAL_L, AMBER, AMBER_L = THEMES.get(
        name, THEMES["teal"])


@lru_cache(maxsize=96)
def F(name, size):
    p = Path(FONT_DIR) / name
    if p.exists():
        return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size)


f_kick = F("seguisb.ttf", 20)
f_title = F("segoeuib.ttf", 54)
f_h = F("seguisb.ttf", 34)
f_body = F("segoeui.ttf", 23)
f_small = F("segoeui.ttf", 19)

PLAN = None
CUR = 0


def clamp(u):
    return max(0.0, min(1.0, u))


def ease(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def mix(a, b, u):
    u = clamp(u)
    return tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))


def rr(d, box, r, fill, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def big_font(d, text, max_w, sizes=(86, 74, 62, 52, 44)):
    for s in sizes:
        f = F("segoeuib.ttf", s)
        if d.textlength(text, font=f) <= max_w:
            return f
    return F("segoeuib.ttf", sizes[-1])


def trim(d, s, font, max_w):
    s = str(s or "")
    if d.textlength(s, font=font) <= max_w:
        return s
    while s and d.textlength(s + "…", font=font) > max_w:
        s = s[:-1]
    return s.rstrip() + "…"


def appear(d, xy, s, fnt, ink, u, anchor=None):
    d.text(xy, s, font=fnt, fill=mix(BG, ink, ease(u)),
           **({"anchor": anchor} if anchor else {}))


def S(i=None):
    return PLAN["s"][CUR if i is None else i]


def head(d):
    d.text((60, 128), trim(d, S()["t"], f_title, 1150),
           font=f_title, fill=INK)


def body(d):
    for k, key in enumerate(["b1", "b2"]):
        d.text((60, 592 + k * 32), trim(d, S()[key], f_body, 900),
               font=f_body, fill=INK if k == 0 else MUTED)


def chip(d, y=592, x=1000):
    s = trim(d, S()["c"], f_small, 230)
    tw = d.textlength(s, font=f_small)
    rr(d, (x, y, x + tw + 34, y + 42), 21, TEAL_L)
    d.text((x + 17, y + 21), s, font=f_small, fill=TEAL, anchor="lm")


def chrome(d, t, idx):
    total = len(PLAN["s"])
    d.rectangle((0, 0, W, H), fill=BG)
    d.rectangle((0, 0, 12, 90), fill=TEAL)
    d.text((60, 36), trim(d, PLAN["k"], f_kick, 520), font=f_kick, fill=TEAL)
    d.text((W - 60, 36), "%02d / %02d" % (idx + 1, total),
           font=f_kick, fill=MUTED, anchor="ra")
    d.line((60, 90, W - 60, 90), fill=LINE, width=2)
    # Kucuk, konuya ozgu rozet: videonun her karesinde konuyu hatirlatir
    draw_motif(d, PLAN.get("tm", "spark"), t, idx,
               cx=1050, cy=54, s=21, alpha=0.95)
    for k in range(4):
        x = 170 + k * 310 + 18 * math.sin(t * 0.9 + k)
        y = 663 + 11 * math.cos(t * 1.1 + k * 1.7)
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=TEAL_L)
    rr(d, (60, H - 25, W - 60, H - 19), 3, LINE)
    p = 60 + (W - 120) * t / DUR
    if p > 63:
        rr(d, (60, H - 25, p, H - 19), 3, TEAL)


def draw_motif(d, name, t, idx, cx=None, cy=None, s=None, alpha=None):
    """Konuya ozel, hafif ve hareketli arka plan ikonu (filigran)."""
    if cx is None:
        cx = 930 + 16 * math.sin(t * 0.7 + idx)
    if cy is None:
        cy = 355 + 12 * math.sin(t * 0.9 + idx * 0.5)
    if s is None:
        s = 152 + 10 * math.sin(t * 1.3 + idx)
    a = 0.17 if alpha is None else alpha
    c = mix(BG, TEAL, a)
    c2 = mix(BG, CORAL, a * 0.78)
    n = name if name in plan_mod.MOTIFS else "chart"

    if n == "chart":
        for i in range(5):
            h = s * (0.34 + 0.14 * i)
            x = cx - s + i * (2 * s / 5)
            rr(d, (x, cy + s - h, x + 2 * s / 5 - 16, cy + s), 8, c)
    elif n == "code":
        d.line([(cx - s * 0.45, cy - s * 0.75), (cx - s * 0.9, cy),
                (cx - s * 0.45, cy + s * 0.75)], fill=c, width=24, joint="curve")
        d.line([(cx + s * 0.45, cy - s * 0.75), (cx + s * 0.9, cy),
                (cx + s * 0.45, cy + s * 0.75)], fill=c, width=24, joint="curve")
        d.line([(cx - s * 0.1, cy - s), (cx + s * 0.1, cy + s)],
               fill=c2, width=16)
    elif n == "car":
        rr(d, (cx - s, cy - s * 0.15, cx + s, cy + s * 0.75), 26, c)
        rr(d, (cx - s * 0.55, cy - s * 0.8, cx + s * 0.55, cy + s * 0.1), 22, c)
        for x in (cx - s * 0.62, cx + s * 0.62):
            d.ellipse((x - s * 0.22, cy + s * 0.5, x + s * 0.22, cy + s * 0.94),
                      fill=BG, outline=c2, width=10)
    elif n == "leaf":
        d.ellipse((cx - s, cy - s, cx + s * 0.3, cy + s * 0.8), fill=c)
        d.line([(cx - s * 0.85, cy + s * 0.7), (cx + s * 0.9, cy - s * 0.9)],
               fill=c2, width=14)
    elif n == "gear":
        d.ellipse((cx - s * 0.85, cy - s * 0.85, cx + s * 0.85, cy + s * 0.85),
                  fill=c)
        for k in range(8):
            a = 2 * math.pi * k / 8 + t * 0.5
            x, y = cx + s * 0.92 * math.cos(a), cy + s * 0.92 * math.sin(a)
            d.ellipse((x - s * 0.2, y - s * 0.2, x + s * 0.2, y + s * 0.2), fill=c)
        d.ellipse((cx - s * 0.32, cy - s * 0.32, cx + s * 0.32, cy + s * 0.32),
                  fill=BG)
    elif n == "clock":
        d.ellipse((cx - s, cy - s, cx + s, cy + s), outline=c, width=22)
        a = -math.pi / 2 + t * 1.6
        d.line((cx, cy, cx + s * 0.62 * math.cos(a), cy + s * 0.62 * math.sin(a)),
               fill=c2, width=16)
    elif n == "book":
        d.polygon([(cx - s, cy - s * 0.6), (cx, cy - s * 0.3),
                   (cx, cy + s), (cx - s, cy + s * 0.7)], fill=c)
        d.polygon([(cx + s, cy - s * 0.6), (cx, cy - s * 0.3),
                   (cx, cy + s), (cx + s, cy + s * 0.7)], fill=c2)
    elif n == "shield":
        d.polygon([(cx - s * 0.8, cy - s), (cx + s * 0.8, cy - s),
                   (cx + s * 0.7, cy + s * 0.35), (cx, cy + s),
                   (cx - s * 0.7, cy + s * 0.35)], fill=c)
        d.line([(cx - s * 0.35, cy), (cx - s * 0.05, cy + s * 0.35),
                (cx + s * 0.45, cy - s * 0.35)], fill=BG, width=14, joint="curve")
    elif n == "bolt":
        d.polygon([(cx + s * 0.15, cy - s), (cx - s * 0.7, cy + s * 0.1),
                   (cx - s * 0.05, cy + s * 0.1), (cx - s * 0.35, cy + s),
                   (cx + s * 0.75, cy - s * 0.2), (cx + s * 0.05, cy - s * 0.2)],
                  fill=c)
    elif n == "people":
        for x, sc in ((cx - s * 0.65, 0.75), (cx, 1.0), (cx + s * 0.65, 0.75)):
            r = s * 0.3 * sc
            d.ellipse((x - r, cy - s * 0.8, x + r, cy - s * 0.8 + 2 * r), fill=c)
            rr(d, (x - r * 1.35, cy + s * 0.05 - r * 0.3,
                   x + r * 1.35, cy + s), 20, c)
    elif n == "globe":
        d.ellipse((cx - s, cy - s, cx + s, cy + s), outline=c, width=20)
        d.ellipse((cx - s * 0.4, cy - s, cx + s * 0.4, cy + s), outline=c2, width=14)
        d.line((cx - s, cy, cx + s, cy), fill=c, width=14)
    elif n == "coin":
        d.ellipse((cx - s, cy - s, cx + s, cy + s), fill=c)
        d.ellipse((cx - s * 0.72, cy - s * 0.72, cx + s * 0.72, cy + s * 0.72),
                  outline=BG, width=12)
        d.text((cx, cy), "₺", font=F("segoeuib.ttf", int(s)), fill=BG, anchor="mm")
    elif n == "camera":
        rr(d, (cx - s, cy - s * 0.62, cx + s, cy + s * 0.75), 24, c)
        d.ellipse((cx - s * 0.38, cy - s * 0.38, cx + s * 0.38, cy + s * 0.38),
                  fill=BG, outline=c2, width=12)
        rr(d, (cx - s * 0.4, cy - s * 0.88, cx - s * 0.05, cy - s * 0.55), 8, c)
    elif n == "cup":
        d.polygon([(cx - s * 0.7, cy - s * 0.6), (cx + s * 0.7, cy - s * 0.6),
                   (cx + s * 0.5, cy + s), (cx - s * 0.5, cy + s)], fill=c)
        d.arc((cx + s * 0.45, cy - s * 0.3, cx + s * 1.05, cy + s * 0.35),
              270, 90, fill=c2, width=14)
    elif n == "steps":
        for i in range(4):
            x = cx - s + i * (2 * s / 4)
            y = cy + s - i * (2 * s / 4)
            rr(d, (x, y - 2 * s / 4, x + 2 * s / 4, cy + s), 8, c)
    elif n == "heart":
        d.ellipse((cx - s, cy - s * 0.85, cx, cy + s * 0.2), fill=c)
        d.ellipse((cx, cy - s * 0.85, cx + s, cy + s * 0.2), fill=c)
        d.polygon([(cx - s, cy), (cx + s, cy), (cx, cy + s)], fill=c)
    else:  # spark
        d.polygon([(cx, cy - s), (cx + s * 0.24, cy - s * 0.24),
                   (cx + s, cy), (cx + s * 0.24, cy + s * 0.24),
                   (cx, cy + s), (cx - s * 0.24, cy + s * 0.24),
                   (cx - s, cy), (cx - s * 0.24, cy - s * 0.24)], fill=c)


# ---------------------------------------------------------------- sahneler
def s01(d, u, t):
    e = ease(u)
    cx, cy = W // 2, 300
    for k in range(3):
        r = 62 + 145 * ease(u * 1.35 - k * 0.18) + k * 52
        d.ellipse((cx - r, cy - r, cx + r, cy + r),
                  outline=mix(BG, TEAL, 0.22), width=3)
    ft = big_font(d, PLAN["i1"], 900)
    appear(d, (cx, 262 - 26 * (1 - e)), PLAN["i1"], ft, INK, u, "mm")
    appear(d, (cx, 342), trim(d, PLAN["i2"], f_h, 900),
           f_h, MUTED, (u - 0.15) * 1.6, "mm")
    for i in range(7):
        x = cx - 132 + i * 44
        d.ellipse((x - 9, 446, x + 9, 464), fill=TEAL if u * 7 > i else LINE)
    appear(d, (cx, 520), "Kısa, net ve uygulanabilir.",
           f_body, INK, (u - 0.38) * 2.2, "mm")


def s02(d, u, t):
    e = ease(u)
    head(d)
    rr(d, (70, 220, 610, 415), 18, WHITE, LINE, 2)
    rr(d, (670, 220, 1210, 415), 18, WHITE, LINE, 2)
    d.text((100, 245), "MEVCUT DURUM", font=f_h, fill=MUTED)
    d.text((700, 245), "HEDEF DURUM", font=f_h, fill=TEAL)
    rr(d, (100, 310, 100 + 460 * e, 352), 12, CORAL)
    rr(d, (700, 310, 700 + 460 * e, 352), 12, TEAL)
    d.text((100, 365), S()["g"], font=f_small, fill=MUTED)
    d.text((700, 365), trim(d, S()["h"], f_small, 460),
           font=f_small, fill=MUTED)
    appear(d, (W // 2, 470), trim(d, S()["h"], f_h, 900),
           f_h, INK, (u - 0.22) * 2.1, "mm")
    body(d)
    chip(d)


def s03(d, u, t):
    e = ease(u)
    head(d)
    cx, cy, r = 300, 385, 148
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=WHITE, outline=LINE, width=3)
    box = (cx - r + 20, cy - r + 20, cx + r - 20, cy + r - 20)
    for k, (start, col) in enumerate([(-90, TEAL_L), (30, CORAL_L), (150, AMBER_L)]):
        end = start + 120 * clamp(u * 1.6 - k * 0.22)
        if end > start + 1:
            d.pieslice(box, start, end, fill=col)
    d.ellipse(box, outline=WHITE, width=5)
    fh = big_font(d, S()["h"], 560)
    d.text((620, 218), trim(d, S()["h"], fh, 540), font=fh, fill=TEAL)
    d.text((625, 330), trim(d, S()["b1"], f_body, 530), font=f_body, fill=INK)
    d.text((625, 366), trim(d, S()["b2"], f_body, 530), font=f_body, fill=MUTED)
    d.text((625, 470), "ETKİ GÖSTERGESİ", font=f_small, fill=MUTED)
    rr(d, (625, 505, 1160, 537), 16, LINE)
    if e > 0:
        rr(d, (625, 505, 625 + 535 * e, 537), 16, TEAL)
    body(d)
    chip(d)


def s04(d, u, t):
    e = ease(u)
    head(d)
    cup = [(170, 215), (410, 215), (385, 570), (195, 570)]
    d.polygon(cup, fill=WHITE)
    lvl = 568 - 340 * e

    def edge(y):
        return 170 + 25 * (y - 215) / 355, 410 - 25 * (y - 215) / 355

    xl, xr = edge(lvl)
    d.polygon([(xl, lvl), (xr, lvl), (385, 568), (195, 568)], fill=CORAL_L)
    d.line([(170, 215), (195, 570), (385, 570), (410, 215)], fill=INK, width=3)
    d.line([(170, 215), (410, 215)], fill=INK, width=4)
    for i in range(9):
        if u * 9 > i:
            col, row = i % 3, i // 3
            x, y = 620 + col * 68, 245 + row * 68
            rr(d, (x, y, x + 54, y + 54), 8, AMBER_L, AMBER, 2)
    fh = big_font(d, S()["h"], 520)
    appear(d, (620, 470), trim(d, S()["h"], fh, 520), fh,
           CORAL, (u - 0.2) * 2, "la")
    body(d)
    chip(d)


def s05(d, u, t):
    e = ease(u)
    head(d)
    rr(d, (70, 210, 560, 570), 20, WHITE, LINE, 2)
    d.text((100, 235), "SÜREÇ · 7 ADIM", font=f_small, fill=MUTED)
    pts = [(115 + i * 68, 355 - 26 * math.sin(i * 0.9 + 0.4)) for i in range(7)]
    for i in range(1, 7):
        d.line((pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1]),
               fill=LINE, width=3)
    for i, (x, y) in enumerate(pts):
        lit = u * 7 > i
        d.ellipse((x - 11, y - 11, x + 11, y + 11),
                  fill=TEAL if lit else WHITE,
                  outline=TEAL if lit else LINE, width=2)
    rr(d, (115, 470, 515, 492), 12, LINE)
    if e > 0:
        rr(d, (115, 470, 115 + 400 * e, 492), 12, TEAL)
    d.text((115, 515), "ZAMANA YAYILAN İLERLEME", font=f_small, fill=MUTED)
    cx, cy, r = 900, 330, 100
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=WHITE, outline=LINE, width=3)
    for k in range(12):
        a = 2 * math.pi * k / 12
        x1, y1 = cx + (r - 14) * math.sin(a), cy - (r - 14) * math.cos(a)
        x2, y2 = cx + (r - 5) * math.sin(a), cy - (r - 5) * math.cos(a)
        d.line((x1, y1, x2, y2), fill=MUTED, width=2)
    ang = -math.pi / 2 + 4 * math.pi * e
    d.line((cx, cy, cx + 62 * math.cos(ang), cy + 62 * math.sin(ang)),
           fill=TEAL, width=6)
    d.line((cx, cy, cx + 40 * math.cos(ang * 0.5), cy + 40 * math.sin(ang * 0.5)),
           fill=INK, width=4)
    fg = big_font(d, S()["g"], 420)
    appear(d, (900, 478), S()["g"], fg, TEAL, (u - 0.15) * 2, "mm")
    d.text((640, 520), "İLERLEME", font=f_small, fill=MUTED)
    rr(d, (800, 522, 1160, 542), 10, LINE)
    rr(d, (800, 522, 800 + 360 * (1 - 0.55 * e), 542), 10, CORAL)
    body(d)
    chip(d)


def s06(d, u, t):
    e = ease(u)
    head(d)
    nums = re.findall(r"[\d.,]+", S()["g"])
    try:
        target = int(float(nums[0].replace(".", "").replace(",", "."))) if nums else 100
    except ValueError:
        target = 100
    target = min(max(target, 1), 99999)
    d.text((85, 225), str(int(target * e)), font=F("segoeuib.ttf", 82), fill=TEAL)
    d.text((95, 330), trim(d, S()["g"], f_h, 520), font=f_h, fill=MUTED)
    for i in range(11):
        if u * 11 > i:
            x = 90 + i * 48
            y = 440 + (18 if i % 2 else -18) + 6 * math.sin(t * 3 + i)
            d.ellipse((x, y, x + 26, y + 15), fill=TEAL_L, outline=TEAL, width=2)
    for i in range(7):
        x = 820 + i * 52
        bh = 60 + 150 * (i / 6) * (0.35 + 0.65 * e)
        rr(d, (x, 470 - bh, x + 34, 470), 6,
           TEAL_L if i % 2 else CORAL_L, TEAL if i % 2 else CORAL, 2)
    d.text((820, 500), trim(d, S()["h"], f_h, 400), font=f_h, fill=INK)
    body(d)
    chip(d)


def chart_axes(d, y0=230, y1=555):
    d.line((90, y1, 1200, y1), fill=LINE, width=2)
    d.line((90, y0, 90, y1), fill=LINE, width=2)
    for k in range(4):
        y = y0 + (y1 - y0) * k / 3
        d.line((90, y, 1200, y), fill=mix(BG, LINE, 0.75), width=1)


def s07(d, u, t):
    e = ease(u)
    head(d)
    chart_axes(d)
    pts = []
    for i in range(14):
        x = 110 + i * 79
        y = 390 - 62 * math.sin(i * 2.1) - 26 * math.cos(i * 1.3)
        pts.append((x, y))
    show = int(14 * e)
    for i in range(1, show):
        d.line((pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1]),
               fill=CORAL, width=3)
    for i in range(show):
        d.ellipse((pts[i][0] - 5, pts[i][1] - 5, pts[i][0] + 5, pts[i][1] + 5),
                  fill=CORAL)
    avg = [(110 + i * 79, 400 - 12 * i) for i in range(14)]
    for i in range(1, show):
        d.line((avg[i - 1][0], avg[i - 1][1], avg[i][0], avg[i][1]),
               fill=TEAL, width=6)
    d.text((920, 245), "ANLIK ÖLÇÜM", font=f_small, fill=CORAL)
    d.text((920, 275), "EĞİLİM", font=f_small, fill=TEAL)
    body(d)
    chip(d)


def s08(d, u, t):
    e = ease(u)
    head(d)
    chart_axes(d)
    crash, steady = [], []
    for i in range(15):
        x = 110 + i * 74
        q = i / 14
        crash.append((x, 250 + 300 * (1 - math.exp(-4 * q)) + 90 * max(0, q - 0.55)))
        steady.append((x, 250 + 210 * q))
    show = int(15 * e)
    for i in range(1, show):
        d.line((crash[i - 1][0], crash[i - 1][1], crash[i][0], crash[i][1]),
               fill=CORAL, width=5)
        d.line((steady[i - 1][0], steady[i - 1][1], steady[i][0], steady[i][1]),
               fill=TEAL, width=5)
    d.text((920, 245), "HIZLI → GERİ DÖNER", font=f_small, fill=CORAL)
    d.text((920, 275), "YAVAŞ → KALIR", font=f_small, fill=TEAL)
    fh = big_font(d, S()["h"], 560)
    appear(d, (300, 300), trim(d, S()["h"], fh, 560), fh,
           CORAL, (u - 0.35) * 2.5, "la")
    body(d)
    chip(d)


def s09(d, u, t):
    head(d)
    fg = big_font(d, S()["g"], 540)
    d.text((85, 235), S()["g"], font=fg, fill=TEAL)
    d.text((95, 350), trim(d, S()["h"], f_h, 520), font=f_h, fill=MUTED)
    for i in range(14):
        x = 95 + i * 58
        lit = u * 14 > i
        rr(d, (x, 450, x + 44, 494), 8,
           TEAL_L if lit else WHITE, TEAL if lit else LINE, 2)
    d.text((720, 250), "Ölçülü ilerlemek", font=f_h, fill=INK)
    d.text((720, 305), trim(d, S()["b1"], f_body, 430),
           font=f_body, fill=CORAL)
    rr(d, (720, 370, 1160, 414), 14, AMBER_L)
    d.text((738, 380), trim(d, S()["c"], f_body, 400),
           font=f_body, fill=AMBER)
    body(d)
    chip(d)


def s10(d, u, t):
    head(d)
    for i, rule in enumerate(PLAN["r"][:7]):
        col, row = (0, i) if i < 4 else (1, i - 4)
        x = 70 + col * 610
        y = 210 + row * 84
        slide = 60 * (1 - ease(clamp(u * 2.2 - i * 0.16)))
        rr(d, (x - slide, y, x + 560 - slide, y + 66), 14,
           TEAL_L if i % 2 == 0 else WHITE, LINE, 2)
        d.text((x + 22 - slide, y + 18), trim(d, rule, f_h, 510), font=f_h,
               fill=INK if slide < 40 else mix(BG, INK, 0.4))
    if u > 0.45:
        a = ease((u - 0.45) * 2.2)
        rr(d, (70, 590, 1210, 652), 12, mix(BG, AMBER_L, a))
        d.text((92, 602), trim(d, PLAN["d"], f_small, 1100),
               font=f_small, fill=mix(BG, AMBER, a))
        d.text((92, 626), "Gerektiğinde bir uzmana danışın.",
               font=f_small, fill=mix(BG, AMBER, a))


LAYOUT = {
    "intro": s01, "compare": s02, "segments": s03, "stack": s04,
    "clock": s05, "count": s06, "wave": s07, "curves": s08,
    "percent": s09, "recap": s10,
}


def render_frame(t):
    global CUR
    total = len(PLAN["s"])
    idx = min(total - 1, int(t // SCENE_DUR))
    CUR = idx
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    chrome(d, t, idx)
    draw_motif(d, PLAN["s"][idx]["m"], t, idx)
    u = (t - idx * SCENE_DUR) / SCENE_DUR
    LAYOUT.get(PLAN["s"][idx]["v"], s02)(d, clamp(u), t)
    return img


def srt_time(sec):
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return "%02d:%02d:%02d,%03d" % (h, m, int(s), int((s - int(s)) * 1000))


def write_srt(path):
    out = []
    for i, sc in enumerate(PLAN["s"]):
        out += [str(i + 1),
                "%s --> %s" % (srt_time(i * SCENE_DUR),
                               srt_time((i + 1) * SCENE_DUR)),
                sc["su"], ""]
    path.write_text("\n".join(out), encoding="utf-8")


def write_storyboard(path):
    cw, ch, lab = 400, 225, 28
    total = len(PLAN["s"])
    picks = [min(total - 1, int(round(i * (total - 1) / 9))) for i in range(10)]
    sheet = Image.new("RGB", (cw * 5, (ch + lab) * 2), BG)
    sd = ImageDraw.Draw(sheet)
    for j, i in enumerate(picks):
        frame = render_frame(i * SCENE_DUR + 3).resize((cw, ch))
        col, row = j % 5, j // 5
        x, y = col * cw, row * (ch + lab)
        sheet.paste(frame, (x, y + lab))
        sd.text((x + 10, y + 5), "%02d · %02d sn" % (i + 1, i * SCENE_DUR),
                font=f_small, fill=INK)
    sheet.save(path)


def render_video(mp4, log):
    cmd = [FFMPEG, "-y", "-loglevel", "error",
           "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
           "-vf", "scale=out_range=tv", "-c:v", "libx264", "-preset", "medium",
           "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-color_range", "tv", "-movflags", "+faststart", str(mp4)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    buf = io.BytesIO()
    for i in range(N):
        img = render_frame(i / FPS)
        buf.seek(0)
        buf.truncate(0)
        img.save(buf, format="JPEG", quality=88, subsampling=0)
        p.stdin.write(buf.getvalue())
        if i % max(180, N // 8) == 0:
            log("Kareler çiziliyor: %d / %d" % (i, N))
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg encode başarısız")
    log("%d kare → MP4 hazır." % N)


def probe(path):
    out = subprocess.check_output([
        FFPROBE, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)], text=True)
    return float(out.strip())


def add_voice(mp4, tmp, log):
    L = len(PLAN["s"])
    try:
        import edge_tts
    except ImportError:
        log("edge-tts yok → video sessiz kalıyor.")
        return False
    tmp.mkdir(exist_ok=True)
    narrations = [sc["n"] for sc in PLAN["s"]]

    async def gen():
        for i, text in enumerate(narrations):
            await edge_tts.Communicate(text, "tr-TR-EmelNeural", rate="-6%").save(
                str(tmp / ("n%03d.mp3" % i)))

    try:
        asyncio.run(asyncio.wait_for(gen(), timeout=max(180, L * 8)))
        for i in range(L):
            src = tmp / ("n%03d.mp3" % i)
            dur = probe(src)
            speed = min(1.8, max(1.0, dur / (SCENE_DUR - 0.45)))
            subprocess.run([
                FFMPEG, "-y", "-loglevel", "error", "-i", str(src),
                "-af", "adelay=180,atempo=%.4f,apad=whole_dur=%d,atrim=duration=%d"
                % (speed, SCENE_DUR, SCENE_DUR),
                "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le",
                str(tmp / ("w%03d.wav" % i))], check=True)
        cmd = [FFMPEG, "-y", "-loglevel", "error"]
        for i in range(L):
            cmd += ["-i", str(tmp / ("w%03d.wav" % i))]
        cmd += ["-filter_complex",
                "".join("[%d:a]" % i for i in range(L)) +
                "concat=n=%d:v=0:a=1[a]" % L,
                "-map", "[a]", "-c:a", "pcm_s16le", str(tmp / "voice.wav")]
        subprocess.run(cmd, check=True)
        silent = mp4.with_name(mp4.stem + "-sessiz.mp4")
        shutil.copy2(mp4, silent)
        subprocess.run([
            FFMPEG, "-y", "-loglevel", "error", "-i", str(silent),
            "-i", str(tmp / "voice.wav"), "-c:v", "copy", "-c:a", "aac",
            "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(mp4)],
            check=True)
        log("Türkçe seslendirme eklendi (%d sahne)." % L)
        for q in list(tmp.glob("*.mp3")) + list(tmp.glob("w*.wav")):
            q.unlink()
        return True
    except Exception as e:
        log("Seslendirme atlandı (%s: %s); sessiz MP4 geçerli."
            % (type(e).__name__, str(e)[:90]))
        return False


def slugify(s):
    s = re.sub(r"[^a-z0-9çğıöşü]+", "-", s.lower(), flags=re.I)
    return re.sub(r"-+", "-", s).strip("-")[:34] or "video"


def ureti(topic, log=print, outdir=None, sure=60):
    global PLAN, DUR, N
    started = time.time()
    PLAN, source = plan_mod.build_plan(topic, log, sure=sure)
    DUR = PLAN["sure"]
    N = FPS * DUR
    apply_theme(PLAN["th"])
    if outdir:
        out = Path(outdir)
    else:
        out = CIKTILAR / ("%s-%s" % (slugify(topic), time.strftime("%Y%m%d-%H%M%S")))
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(
        json.dumps(PLAN, ensure_ascii=False, indent=2), encoding="utf-8")
    log("Çıktı klasörü: %s" % out)
    log("Tema: %s · Sahne: %d · Süre: %d sn" % (PLAN["th"], len(PLAN["s"]), DUR))

    mp4 = out / "video.mp4"
    render_video(mp4, log)
    write_srt(out / "altyazi.srt")
    write_storyboard(out / "storyboard.png")
    voiced = add_voice(mp4, out / "_ses", log)
    (out / "bilgi.json").write_text(json.dumps({
        "konu": topic, "plan_kaynagi": source, "tema": PLAN["th"],
        "seslendirme": voiced, "sure_saniye": DUR, "fps": FPS, "kare": N,
        "sahne": len(PLAN["s"]), "cozunurluk": "1280x720",
        "uretim_saniye": round(time.time() - started, 1),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    log("BİTTİ → %s  (%.1f sn)" % (mp4, time.time() - started))
    return {"klasor": str(out), "video": str(mp4), "plan": source,
            "tema": PLAN["th"], "sure": DUR, "ses": voiced,
            "gecen": round(time.time() - started, 1)}


def onizle(topic, sure=60):
    global PLAN, DUR, N
    PLAN, source = plan_mod.build_plan(topic, sure=sure)
    DUR, N = PLAN["sure"], FPS * PLAN["sure"]
    apply_theme(PLAN["th"])
    total = len(PLAN["s"])
    picks = [min(total - 1, int(round(i * (total - 1) / 9))) for i in range(10)]
    cw, ch, lab = 400, 225, 28
    sheet = Image.new("RGB", (cw * 5, (ch + lab) * 2), BG)
    sd = ImageDraw.Draw(sheet)
    for j, i in enumerate(picks):
        frame = render_frame(i * SCENE_DUR + 3).resize((cw, ch))
        col, row = j % 5, j // 5
        x, y = col * cw, row * (ch + lab)
        sheet.paste(frame, (x, y + lab))
        sd.text((x + 10, y + 5), "%02d · %s" % (i + 1, PLAN["s"][i]["v"]),
                font=f_small, fill=INK)
    path = ROOT / "onizle.png"
    sheet.save(path)
    print("onizle:", path, "| tema:", PLAN["th"], "| sahne:", total,
          "| kaynak:", source)
    return path


if __name__ == "__main__":
    args = sys.argv[1:]
    sure, preview, rest = 60, False, []
    for a in args:
        if a.startswith("--sure="):
            sure = int(a.split("=", 1)[1])
        elif a == "--onizle":
            preview = True
        else:
            rest.append(a)
    topic = " ".join(rest) or "hızlı kilo vermenin yolları"
    if preview:
        onizle(topic, sure)
    else:
        print(json.dumps(ureti(topic, sure=sure), ensure_ascii=False, indent=2))
