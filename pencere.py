# -*- coding: utf-8 -*-
"""Acilan Video Fabrikasi penceresini bulur ve ekran goruntusunu kaydeder."""
import ctypes
import ctypes.wintypes
import time
from pathlib import Path

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent
NEEDLE = "Video Fabrikas"
u = ctypes.windll.user32
found = []

CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


@CB
def cb(hwnd, lparam):
    n = u.GetWindowTextLengthW(hwnd)
    if n:
        buf = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(hwnd, buf, n + 1)
        if NEEDLE in buf.value:
            found.append((hwnd, buf.value))
    return True


for _ in range(60):
    found.clear()
    u.EnumWindows(cb, 0)
    if found:
        break
    time.sleep(0.25)

print("bulunan pencereler:", [(h, t) for h, t in found])
if found:
    hwnd = found[0][0]
    u.ShowWindow(hwnd, 9)
    try:
        u.SetForegroundWindow(hwnd)
    except Exception:
        pass
    time.sleep(0.8)
    r = ctypes.wintypes.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    box = (max(0, r.left), max(0, r.top),
           min(ImageGrab.grab().width, r.right),
           min(ImageGrab.grab().height, r.bottom))
    img = ImageGrab.grab(bbox=box)
    img.save(ROOT / "pencere.png")
    print("kaydedildi:", ROOT / "pencere.png", img.size)
else:
    img = ImageGrab.grab()
    img.save(ROOT / "pencere.png")
    print("pencere bulunamadi; tam ekran kaydedildi")
