# -*- coding: utf-8 -*-
"""Video Fabrikasi - TEK PROMPT -> BITMIS VIDEO.

Sifir ayar: sadece konuyu yaz, "Videoyu Uret"e bas.
NVIDIA NIM sahne planini yazar, yerel motor kareleri/animasyonu/sesi uretir.
"""
import json
import os
import queue
import sys
import threading
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import ttk, scrolledtext

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import motor  # noqa: E402

SURELER = {
    "60 saniye  ·  10 sahne": 60,
    "2 dakika  ·  20 sahne": 120,
    "5 dakika  ·  50 sahne": 300,
    "10 dakika  ·  100 sahne": 600,
}

ORNEKLER = [
    "hızlı kilo vermenin yolları",
    "Python ile programlamaya başlamak",
    "elektrikli arabaların geleceği",
    "Osmanlı'da matbaanın tarihi",
    "evde kahve nasıl demlenir",
]

BG = "#f7f6f2"
CARD = "#ffffff"
INK = "#1c2b33"
MUTED = "#6d716f"
ACCENT = "#0f6e56"
ACCENT_D = "#0b5543"


class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.result = None
        self.busy = False

        root.title("Video Fabrikası  ·  Tek prompt → video")
        root.geometry("900x640")
        root.minsize(780, 560)
        root.configure(bg=BG)

        st = ttk.Style()
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("TFrame", background=BG)
        st.configure("Card.TFrame", background=CARD)
        st.configure("TLabel", background=BG, foreground=INK,
                     font=("Segoe UI", 10))
        st.configure("Card.TLabel", background=CARD, foreground=INK,
                     font=("Segoe UI", 10))
        st.configure("Title.TLabel", background=BG, foreground=ACCENT,
                     font=("Segoe UI Semibold", 19))
        st.configure("Sub.TLabel", background=BG, foreground=MUTED,
                     font=("Segoe UI", 10))
        st.configure("Accent.TButton", font=("Segoe UI Semibold", 12),
                     foreground="#ffffff", background=ACCENT,
                     borderwidth=0, padding=(18, 10))
        st.map("Accent.TButton",
               background=[("active", ACCENT_D), ("disabled", "#a9c3ba")])
        st.configure("TButton", font=("Segoe UI", 10), padding=(10, 7))
        st.configure("TCombobox", padding=4)
        st.configure("Horizontal.TProgressbar", background=ACCENT)

        top = ttk.Frame(root, padding=(22, 16, 22, 0))
        top.pack(side="top", fill="x")
        ttk.Label(top, text="Video Fabrikası", style="Title.TLabel").pack(anchor="w")
        ttk.Label(top, style="Sub.TLabel", text=(
            "Sadece konuyu yaz. NVIDIA sahne planını, animasyonları, "
            "Türkçe seslendirmeyi ve altyazıyı otomatik hazırlar."
        )).pack(anchor="w", pady=(2, 12))

        card = ttk.Frame(root, style="Card.TFrame", padding=(18, 14))
        card.pack(side="top", fill="x", padx=22, pady=(0, 12))

        ttk.Label(card, text="KONU / TEK PROMPT", style="Card.TLabel",
                  font=("Segoe UI Semibold", 10)).grid(row=0, column=0,
                                                       columnspan=3, sticky="w")
        self.topic = tk.StringVar()
        self.entry = ttk.Entry(card, textvariable=self.topic,
                               font=("Segoe UI", 13))
        self.entry.grid(row=1, column=0, columnspan=3, sticky="ew",
                        ipady=7, pady=(5, 10))
        self.entry.bind("<Return>", lambda e: self.start())

        ttk.Label(card, text="Süre:", style="Card.TLabel").grid(
            row=2, column=0, sticky="w")
        self.sure = ttk.Combobox(card, state="readonly", width=24,
                                 values=list(SURELER))
        self.sure.set(list(SURELER)[0])
        self.sure.grid(row=2, column=1, sticky="w", padx=(8, 16))

        self.btn = ttk.Button(card, text="VİDEOYU ÜRET", style="Accent.TButton",
                              command=self.start)
        self.btn.grid(row=2, column=2, sticky="e")
        card.columnconfigure(0, weight=1)
        card.columnconfigure(1, weight=0)
        card.columnconfigure(2, weight=0)

        ttk.Label(card, text="Örnek:", style="Card.TLabel",
                  foreground=MUTED).grid(row=3, column=0, sticky="w",
                                        pady=(12, 0))
        self.ornek = ttk.Combobox(card, state="readonly", width=60,
                                  values=ORNEKLER)
        self.ornek.grid(row=3, column=1, columnspan=2, sticky="w",
                        padx=(8, 0), pady=(12, 0))
        self.ornek.bind("<<ComboboxSelected>>", self._sec_ornek)

        mid = ttk.Frame(root, padding=(22, 0))
        mid.pack(side="top", fill="both", expand=True)
        ttk.Label(mid, text="ÜRETİM GÜNLÜĞÜ", style="Sub.TLabel").pack(anchor="w")
        self.logbox = scrolledtext.ScrolledText(
            mid, height=14, font=("Consolas", 9), bg="#121a1e", fg="#dbe9e2",
            insertbackground="#dbe9e2", relief="flat", wrap="word")
        self.logbox.pack(side="top", fill="both", expand=True, pady=(5, 0))
        self.logbox.configure(state="disabled")
        self._log("Hazır. Bir konu yazıp 'VİDEOYU ÜRET'e basın.")
        self._log("Çıktılar: %s" % (ROOT / "ciktilar"))

        bottom = ttk.Frame(root, padding=(22, 10))
        bottom.pack(side="bottom", fill="x")
        self.pbar = ttk.Progressbar(bottom, mode="indeterminate", length=180)
        self.pbar.pack(side="left")
        self.status = tk.StringVar(value="Hazır")
        ttk.Label(bottom, textvariable=self.status, style="Sub.TLabel").pack(
            side="left", padx=(12, 0))
        self.btn_video = ttk.Button(bottom, text="Videoyu Aç",
                                    command=self.ac_video, state="disabled")
        self.btn_video.pack(side="right", padx=(6, 0))
        self.btn_klasor = ttk.Button(bottom, text="Klasörü Aç",
                                     command=self.ac_klasor, state="disabled")
        self.btn_klasor.pack(side="right")

        ttk.Label(root, style="Sub.TLabel", text=(
            "Kullandığı sistem: kurulu standalone Python + NVIDIA NIM + ffmpeg + edge-tts"
        )).pack(side="bottom", pady=(0, 8))

        self.root.after(120, self._poll)

    # ------------------------------------------------------------ yardimcilar
    def _sec_ornek(self, _=None):
        self.topic.set(self.ornek.get())

    def _log(self, msg):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", str(msg) + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def _sec_sure(self):
        return SURELER.get(self.sure.get(), 60)

    def _poll(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    self._log(payload)
                elif kind == "done":
                    self._finish(payload)
                elif kind == "error":
                    self._fail(payload)
        except queue.Empty:
            pass
        self.root.after(120, self._poll)

    # --------------------------------------------------------------- uretim
    def start(self):
        if self.busy:
            return
        topic = self.topic.get().strip()
        if not topic:
            self._log("Önce bir konu yazın (örnek: hızlı kilo vermenin yolları).")
            return
        sure = self._sec_sure()
        self.busy = True
        self.result = None
        self.btn.configure(state="disabled")
        self.btn_video.configure(state="disabled")
        self.btn_klasor.configure(state="disabled")
        self.pbar.start(12)
        self.status.set("Üretiliyor...")
        self._log("")
        self._log("=== %s  (%d sn) ===" % (topic, sure))
        threading.Thread(target=self._worker, args=(topic, sure),
                         daemon=True).start()

    def _worker(self, topic, sure):
        def log(m):
            self.q.put(("log", str(m)))
        try:
            res = motor.ureti(topic, log=log, sure=sure)
            self.q.put(("done", res))
        except Exception as e:
            self.q.put(("error", "%s: %s\n%s"
                        % (type(e).__name__, e, traceback.format_exc())))

    def _bitir(self):
        self.busy = False
        self.btn.configure(state="normal")
        self.pbar.stop()

    def _finish(self, res):
        self._bitir()
        self.result = res
        self.status.set("Bitti · %d sn · %s" % (res["sure"], res["tema"]))
        self.btn_video.configure(state="normal")
        self.btn_klasor.configure(state="normal")
        self._log("")
        self._log("HAZIR: %s" % res["video"])
        self._log("Plan: %s | Tema: %s | Ses: %s | Üretim: %s sn"
                  % (res["plan"], res["tema"],
                     "var" if res["ses"] else "yok", res["gecen"]))

    def _fail(self, msg):
        self._bitir()
        self.status.set("Hata oluştu")
        self._log(msg)

    def ac_video(self):
        if self.result and Path(self.result["video"]).exists():
            os.startfile(self.result["video"])

    def ac_klasor(self):
        if self.result and Path(self.result["klasor"]).exists():
            os.startfile(self.result["klasor"])


def smoke(topic="Python ile programlamaya başlamak"):
    """Pencereyi basliksiz dogrula: widget'lar + plan uretim yolu."""
    root = tk.Tk()
    root.withdraw()
    app = App(root)
    app.topic.set(topic)
    widgets = sorted(w for w in ("entry", "btn", "logbox", "sure",
                                 "ornek", "btn_video", "btn_klasor")
                     if hasattr(app, w))
    p, src = motor.plan_mod.build_plan(topic, log=lambda m: None, sure=60)
    out = {
        "python": sys.version.split()[0],
        "tk": root.tk.call("info", "patchlevel"),
        "widgets": widgets,
        "plan_kaynagi": src,
        "tema": p["th"], "sahne": len(p["s"]),
        "duzenler": [s["v"] for s in p["s"]],
        "ikonlar": [s["m"] for s in p["s"]],
        "ok": len(p["s"]) == 10 and len(widgets) == 7,
    }
    (ROOT / "selftest_result.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    root.destroy()
    return out


def main():
    if "--smoke" in sys.argv:
        smoke()
        return
    try:
        root = tk.Tk()
        App(root)
        root.mainloop()
    except Exception:
        # pythonw.exe konsol gostermez; hata olursa dosyaya yaz
        (ROOT / "hata.txt").write_text(traceback.format_exc(),
                                       encoding="utf-8")


if __name__ == "__main__":
    main()
