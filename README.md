# Video Fabrikası

**Tek prompt → bitmiş Türkçe video.** Sadece bir konu yazarsın; sahne planı,
animasyonlar, Türkçe seslendirme ve altyazı otomatik üretilir.

## Türkçe

Masaüstü (tkinter) uygulaması. Akış:

1. `plan.py` — NVIDIA NIM'e tek istek atar, konuna özel sahne planı (başlık,
görsel düzen, ikon, seslendirme metni, renk teması) döndürür. API veya model
erişilemezse temiz bir yerel şablona düşer; üretim asla yarım kalmaz.
2. `motor.py` — Pillow ile kare kare çizer, ffmpeg `image2pipe`/libx264 ile
MP4'e kodlar, `edge-tts` ile Türkçe seslendirir ve SRT altyazı yazar.

### Kurulum

Gereksinimler: Python 3.10+, ffmpeg (PATH'te veya WinGet kurulumu),
Pillow ve edge-tts (`pip install -r requirements.txt`).

İsteğe bağlı: NVIDIA NIM API anahtarı ile daha zengin planlar için
`NVIDIA_API_KEY=nvapi-...` ortam değişkeni ya da proje kökünde `.env` dosyası.
Anahtar yoksa uygulama yerel şablonla çalışmaya devam eder.

Çalıştırma: `Video Fabrikasi.cmd` (Windows) veya
`python VideoFabrikasi.py`. Süre seçilebilir: 60 sn / 2 / 5 / 10 dk.

Çıktılar `ciktilar/` altında: `video.mp4`, `altyazi.srt`, `plan.json`,
`storyboard.png`, `bilgi.json`.

---

# Video Fabrikasi (English)

**One prompt → a finished Turkish narrated video.** Type a topic; the app
writes the scene plan, animates every frame, adds Turkish voice-over and
subtitles automatically.

### How it works

1. `plan.py` asks an NVIDIA NIM chat model for a topic-specific scene plan
   (titles, layout, icon, narration, color theme). If the API is unreachable
   it falls back to a clean local template, so generation never stalls.
2. `motor.py` draws frames with Pillow, encodes to MP4 via ffmpeg, adds
   Turkish narration with edge-tts and writes an SRT subtitle file.

### Setup

Requires Python 3.10+, ffmpeg on PATH, and `pip install -r requirements.txt`.

Optional: set `NVIDIA_API_KEY=nvapi-...` (env var or a `.env` file in the
project root) for richer AI-written plans. Without a key the local template
is used.

Run `Video Fabrikasi.cmd` (Windows) or `python VideoFabrikasi.py`.
Durations: 60 s / 2 / 5 / 10 min. Outputs land in `ciktilar/`.

### Development

`plan.py`'s pure functions are covered by tests that need no API key:

```bash
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

MIT
