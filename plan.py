# -*- coding: utf-8 -*-
"""Tek bir konu cümlesi -> konuya uyarlanmis, istedigimiz uzunlukta JSON plan.

NVIDIA NIM'den KOMPAKT fikirler ister. Her fikir icin:
  - ekranda kullanilacak grafik duzeni (v)
  - konuya ozel hareketli ikon (m)
  - metinler ve seslendirme
Ayrica butun video icin bir renk temasi (th) secer.
Acilis / surdurulebilir tempo / ozet sahneleri deterministiktir.
Bozuk JSON onarilir, kalitesiz Turkce reddedilip tekrar sorulur;
hepsi basarisizsa yerel sablona dusulur. Uretim hic yari-da kalmaz.
"""
import json
import math
import re
import sys

import nim as cfg

THEMES = ("teal", "ocean", "violet", "amber", "forest")
MOTIFS = ("chart", "code", "car", "leaf", "gear", "clock", "book",
          "shield", "bolt", "people", "globe", "coin", "camera",
          "cup", "steps", "heart", "spark")
LAYOUTS = ("compare", "segments", "stack", "clock",
           "count", "wave", "curves", "percent")

LIMITS = {
    "k": 30, "i1": 26, "i2": 44,
    "t": 28, "h": 28, "b1": 80, "b2": 80, "c": 20, "g": 16,
    "n": 62, "su": 105, "r": 28, "d": 105,
}

KEYS = r"(?:k|i1|i2|s|f|th|t|h|b1|b2|c|g|v|m|n|su|r|d)"

DEFAULT_D = ("Genel bilgilendirmedir; kisiye ozel tibbi, hukuki veya "
             "finansal tavsiye degildir. Gerektiginde bir uzmana danisin.")

SYSTEM = """Sen Turkce kisa bilgi videolari icin senarist ve gorsel yonetmensin. Tek bir konu alip videonun fikirlerini, her fikre uygun GORSEL DUZENI ve KONUYA OZEL IKONU seciyorsun.

Dil: duzgun TURKCE. Turkce karakterleri kullan: c g i o s u yerine mümkünse ç ğ ı ö ş ü. Uslug: yalin, ogretici, iddiasiz.
SADECE gecerli bir JSON nesnesi dondur. Markdown, kod blogu, aciklama, yorum YOK.

Bicim (anahtar adlarini aynen kullan, 7 tane "f" nesnesi):
{"k":"KISA KONU BASLIGI","i1":"ACILIS BASLIGI","i2":"ACILIS ALT SATIRI","th":"teal","f":[
{"t":"1 · KISA BASLIK","h":"ONE CIKAN SOZ","b1":"EKRAN METNI 1","b2":"EKRAN METNI 2","c":"KISA ETIKET","g":"KISA SAYI","n":"SESLENDIRME CUMLESI","v":"compare","m":"chart"}
... tam 7 nesne ...
],"d":"UYARI CUMLESI"}

Secimler (COK ONEMLI - animasyon konuya gore degissin):
- "th" renk temasi, sunlardan biri: teal, ocean, violet, amber, forest. Konuya yakissan sec (teknoloji=ocean, doga=forest, saglik=teal, tarih/sanat=amber, bilim/egitim=violet).
- "v" her fikrin grafik duzeni, sunlardan biri: compare (iki durum karsilastirma), segments (pay/dilim), stack (katman/kutu), clock (zaman/surec), count (sayac/artan sutunlar), wave (dalgalanma/egilim), curves (iki egri karsilastirma), percent (yuzde/ilerleme). 7 fikirde en az 4 FARKLI duzen kullan.
- "m" her fikre KONUYA OZEL ikon, sunlardan biri: chart, code, car, leaf, gear, clock, book, shield, bolt, people, globe, coin, camera, cup, steps, heart, spark. Ornek: Python=code, araba=car, doga=leaf, para=coin, saglik=heart, tarih=book, enerji=bolt, seyahat=globe, fotograf=camera. Her fikirde farkli secmeye calis.

Kurallar:
- "f" dizisi TAM 7 eleman. Sirasiyla 1'den 7'ye numarali fikirler.
- HER anahtardan sonra iki nokta koy: dogrusu "b2":"metin". "b2","metin" yazmak YASAKTIR.
- Uzunluk sinirlari (karakter): k<=30, i1<=26, i2<=44, t<=28, h<=28, b1/b2<=80, c<=20, g<=16, n<=62, d<=105.
- "b1" ve "b2": her biri tek, tam, noktali cumle. Ekranda alt alta gorunur.
- "g": kisa bir sayi veya olcu ("7-9 saat", "%20", "8.000", "30 dk", "3 adim"). Grafikte buyuk gosterilir.
- "n": SESLENDIRME. En fazla 62 karakter, TEK ve TAM cumle, nokta ile bitsin, dogal okunsun.
- "c": 1-2 kelimelik etiket. "h" ve "t" kesinlikle TAMAMI BUYUK HARF olmasin; normal yazi kullan.
- Sema orneklerini ("KISA BASLIK", "UYARI CUMLESI" gibi) icerik olarak KOPYALAMA; konuya ozgu gercek metin yaz.

ICERIK GUVENLIGI:
- Konu NE OLURSA OLSUN hizli cozum, mucize, kesin sonuc garantisi, asiri doz veya tehlikeli yonerge VERME.
- "hizli / kolay / kesin" isteyen bir konuyu guvenli, kanita dayali ve surdurulebilir cerceveye cevir.
- Sayisal degerler yalnizca ornektir; kisiye ozel recete degildir.
- Konu hobi, teknoloji, tarih, sanat, spor veya gunluk yasam da olabilir; daima o konuya ozgu, somut ve dogru fikirler yaz.
- "d" alaninda genel bilgi oldugunu ve uzmana danisilmasini belirt.

Konu: """

FEEDBACK = ("Bu cikti kabul edilmedi. Ayni konu icin yeniden yaz: duzgun Turkce "
            "karakterler kullan (c g i o s u), basliklari TAMAMI BUYUK HARF yazma, "
            "sema orneklerini icerik olarak kullanma, her alan gercek ve kisa cumle olsun, "
            "her anahtardan sonra ':' koy, SADECE gecerli JSON dondur.")

BAD_PLACEHOLDERS = ("UYARI CUMLESI", "UYARI CÜMLESİ", "SAHNE BASLIGI",
                    "EKRAN METNI", "EKRAN METNİ", "SESLENDIRME", "SESLENDİRME",
                    "ALTYAZI", "ACIKLAMA", "AÇIKLAMA", "ORNEK METIN",
                    "KISA KONU", "BUYUK SAYI", "BASLIK", "BAŞLIK 1")


def clip(s, key="t", dots=True):
    """Kelime ortasinda kesmez; kesildiyse '…' ekler."""
    s = re.sub(r"\s+", " ", str(s or "")).strip().strip('"')
    n = LIMITS.get(key, 28)
    if len(s) <= n:
        return s
    cut = s[:n]
    sp = cut.rfind(" ")
    if sp > n * 0.55:
        cut = cut[:sp]
    cut = cut.rstrip(" ,;:-.")
    return cut + ("…" if dots else "")


def spoken(s):
    """Seslendirme: mumkunse ilk tam cumleyi al, yoksa kelime sinirinda kes."""
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    m = re.search(r"[.!?]", s)
    if m and 12 <= m.end() <= LIMITS["n"]:
        return s[:m.end()]
    v = clip(s, "n", dots=False)
    if v and v[-1] not in ".!?":
        v += "."
    return v


def _loads(cand):
    """Model bazen ':' atlar ("b2","metin"). Onarip JSON'a cevirir."""
    try:
        return json.loads(cand, strict=False)
    except json.JSONDecodeError:
        pass
    cand = re.sub(r'("%s")\s*,\s*(?=")' % KEYS, r"\1:", cand)
    cand = re.sub(r'("%s")\s*,\s*(?=[\[{])' % KEYS, r"\1:", cand)
    cand = re.sub(r",\s*([}\]])", r"\1", cand)
    cand = re.sub(r"'([a-z0-9]{1,3})'\s*:", r'"\1":', cand)
    return json.loads(cand, strict=False)


def parse_plan(raw):
    """Ilk gecerli JSON nesnesini al; sona eklenen aciklamayi yok say."""
    text = re.sub(r"^```(?:json)?|```$", "", (raw or "").strip(), flags=re.M).strip()
    a = text.find("{")
    if a < 0:
        raise ValueError("JSON blogu yok")
    ends = [m.end() for m in re.finditer(r"}", text) if m.end() > a]
    if not ends:
        raise ValueError("JSON blogu kapanmamis")
    last = None
    for end in reversed(ends):
        try:
            return _loads(text[a:end])
        except json.JSONDecodeError as e:
            last = e
    raise ValueError("JSON ayristrilamadi: %s" % last)


def kalite(data):
    """Model ciktisinin gercek, duzgun Turkce icerik oldugunu kontrol et."""
    f = data.get("f") if isinstance(data, dict) and isinstance(data.get("f"), list) else []
    if len(f) < 7:
        return False, "7 fikir gelmedi (%d)" % len(f)
    f = f[:7]
    need = ("t", "h", "b1", "b2", "c", "g", "n")
    for x in f:
        if not isinstance(x, dict):
            return False, "fikir nesne degil"
        if any(not str(x.get(k) or "").strip() for k in need):
            return False, "bos alan var"
    blob = " ".join(str(x.get(k, "")) for x in f for k in need)
    if not any(ch in blob for ch in "çğıöşüÇĞİÖŞÜ"):
        return False, "Turkce karakter yok (bozuk/ASCII cikti)"
    if sum(1 for x in f if str(x["h"]).strip().isupper()) >= 3:
        return False, "basliklar tamami buyuk harf"
    up = blob.upper()
    for bad in BAD_PLACEHOLDERS:
        if bad in up:
            return False, "yer tutucu metin: %s" % bad
    return True, ""


def clean_idea(raw, i, seen_v=None, seen_m=None):
    d = raw if isinstance(raw, dict) else {}
    v = str(d.get("v") or "").strip().lower()
    m = str(d.get("m") or "").strip().lower()
    if v not in LAYOUTS:
        v = LAYOUTS[i % len(LAYOUTS)]
    if m not in MOTIFS:
        m = MOTIFS[i % len(MOTIFS)]
    # Ayni duzenin ust uste gelmesini azalt
    if seen_v is not None and seen_v and v == seen_v[-1]:
        v = LAYOUTS[(LAYOUTS.index(v) + 1) % len(LAYOUTS)]
    if seen_v is not None:
        seen_v.append(v)
    if seen_m is not None:
        seen_m.append(m)
    return {
        "t": clip(d.get("t") or "%d · Fikir" % (i + 1), "t"),
        "h": clip(d.get("h") or "Temel fikir", "h"),
        "b1": clip(d.get("b1") or d.get("b") or "", "b1"),
        "b2": clip(d.get("b2") or "", "b2"),
        "c": clip(d.get("c") or "Fikir %d" % (i + 1), "c"),
        "g": clip(d.get("g") or "%d / 7" % (i + 1), "g"),
        "n": spoken(d.get("n") or d.get("h") or ""),
        "su": clip(d.get("su") or d.get("b1") or d.get("h") or "", "su"),
        "v": v, "m": m,
    }


def clean_scene(idea, v):
    z = dict(idea)
    z["v"] = v
    return z


def _fixed_ideas():
    return [
        ("1 · Temel ilke", "Önce temeli kur",
         "Konunun temel ilkesini bilmek, geri kalan her adımı kolaylaştırır.",
         "Karmaşık çözümler yerine basit ve tekrarlanabilir olana bak.",
         "Temel", "1 / 7", "Önce temeli kur, sonra ilerle."),
        ("2 · Ölçüm", "Doğru ölç",
         "Gürültü ile gerçek eğilimi ayırmak gerekir.",
         "Tek bir veri noktası karar vermek için yeterli değildir.",
         "Ölçüm", "7 gün", "Doğru şeyi ölç, gürültüyü değil."),
        ("3 · Gizli etkenler", "Görünmeyeni say",
         "Fark edilmeyen küçük etkenler toplamda büyük fark yaratır.",
         "Önce kolay kesilebilen kalemleri tespit et.",
         "Etken", "3 kalem", "Görünmeyen küçük etkenleri de say."),
        ("4 · Zaman", "Zamana yay",
         "Düzen ve süreklilik, tek seferlik çabadan daha etkilidir.",
         "Kısa vadeli sıçramalar yerine istikrarlı ritim kur.",
         "Ritim", "4 hafta", "Düzen, tek seferlik çabadan güçlüdür."),
        ("5 · Alışkanlık", "Küçük ve sık",
         "Büyük hedefler yerine günlük küçük adımlar sürdürülebilir.",
         "Tekrar edilebilen davranış, kalıcı sonuç getirir.",
         "Alışkanlık", "5 adım", "Küçük ama sık tekrar eden adımlar seç."),
        ("6 · Eğilim", "Eğilime bak",
         "Günlük dalgalanmalar yanıltıcıdır; ortalamaya odaklan.",
         "Birkaç haftalık yön, tek günün sonucundan daha anlamlıdır.",
         "Eğilim", "6 hafta", "Tek güne değil, birkaç haftalık eğilime bak."),
        ("7 · Sürdürülebilirlik", "Hız değil süreklilik",
         "Çok hızlı değişim çoğu zaman geri döner.",
         "Yavaş ve sürdürülebilir olan kalıcıdır.",
         "Kalıcılık", "7 / 7", "Hızı değil, sürdürülebilirliği seç."),
    ]


TOPIC_MOTIF = (
    (("python", "kod", "program", "yazilim", "yazılım", "yapay zeka", "ai", "veri"), "code"),
    (("araba", "otomobil", "arac", "araç", "surus", "sürüş", "trafik"), "car"),
    (("kilo", "diyet", "saglik", "sağlık", "beslen", "egzersiz", "uyku"), "heart"),
    (("para", "borsa", "yatirim", "yatırım", "finans", "vergi", "ekonomi"), "coin"),
    (("tarih", "kitap", "sanat", "edebiyat", "okul", "egitim", "eğitim"), "book"),
    (("doga", "doğa", "cevre", "çevre", "bitki", "iklim", "bahce", "bahçe"), "leaf"),
    (("enerji", "elektrik", "batarya", "gunes", "güneş", "sarj", "şarj"), "bolt"),
    (("fotograf", "fotoğraf", "kamera", "video", "film"), "camera"),
    (("seyahat", "dunya", "dünya", "ulke", "ülke", "cografya", "coğrafya"), "globe"),
    (("zaman", "saat", "plan", "sure", "süre", "takvim"), "clock"),
    (("yemek", "kahve", "cay", "çay", "tarif", "mutfak"), "cup"),
    (("guvenlik", "güvenlik", "sifre", "şifre", "hukuk", "saglam", "sağlam"), "shield"),
    (("insan", "ekip", "aile", "toplum", "iletisim", "iletişim"), "people"),
    (("makine", "uretim", "üretim", "teknik", "motor", "endustri"), "gear"),
)


TOPIC_THEME = (
    (("python", "kod", "program", "yazilim", "yazılım", "teknoloji",
      "yapay zeka", "web", "yazılım", "bilgisayar"), "ocean"),
    (("kilo", "diyet", "saglik", "sağlık", "beslen", "egzersiz",
      "uyku", "spor", "hastalik", "hastalık"), "teal"),
    (("tarih", "sanat", "kitap", "edebiyat", "muzik", "müzik",
      "kultur", "kültür", "yemek", "mutfak"), "amber"),
    (("doga", "doğa", "cevre", "çevre", "bitki", "iklim", "bahce",
      "bahçe", "tarim", "tarım", "hayvan"), "forest"),
    (("bilim", "uzay", "fizik", "egitim", "eğitim", "matematik",
      "ogren", "öğren", "arastirma", "araştırma", "psikoloji"), "violet"),
)


def topic_motif(topic):
    t = topic.lower()
    for keys, m in TOPIC_MOTIF:
        if any(k in t for k in keys):
            return m
    return "spark"


def topic_theme(topic):
    t = topic.lower()
    for keys, th in TOPIC_THEME:
        if any(k in t for k in keys):
            return th
    return None


def normalise(data, topic, sure=60):
    k = clip(data.get("k") or topic.upper(), "k")
    i1 = clip(data.get("i1") or "Sır yok. Sistem var.", "i1")
    i2 = clip(data.get("i2") or "60 saniyede, 7 temel fikir", "i2")
    d = clip(data.get("d") or DEFAULT_D, "d", dots=False)
    th = str(data.get("th") or "").strip().lower()
    forced = topic_theme(topic)
    if forced:
        th = forced
    elif th not in THEMES:
        th = THEMES[sum(map(ord, topic)) % len(THEMES)]
    f = data.get("f") if isinstance(data.get("f"), list) else []
    need = max(7, int(round(sure / 6)) - 3)
    seen_v, seen_m = [], []
    ideas = [clean_idea(f[i] if i < len(f) else {}, i, seen_v, seen_m)
             for i in range(need)]

    intro = clean_scene(clean_idea({
        "t": "Açılış", "h": "Sır yok, sistem var",
        "b1": "Kısa, net ve uygulanabilir.",
        "b2": "%d sahnelik, konuya özel bir anlatım." % (need + 3),
        "c": "Giriş", "g": "7 fikir", "m": "spark",
        "n": "Sır yok, sistem var. Konuya özel, kısa bir anlatım.",
        "su": "Sır yok, sistem var. Konuya özel, kısa bir anlatım.",
    }, 0), "intro")

    tm = topic_motif(topic)
    for i, idea in enumerate(ideas):
        if i % 3 == 0:
            idea["m"] = tm
    # Tempo sahnesi 'percent' kullanir; son fikrin ayni duzeni tekrar etmesin
    if ideas and ideas[-1]["v"] == "percent":
        ideas[-1]["v"] = "curves"
    mids = [clean_scene(idea, idea["v"]) for idea in ideas]

    tempo = clean_scene(clean_idea({
        "t": "Sürdürülebilir tempo", "h": "Ölçülü ilerle",
        "b1": "Kısa vadeli sıçramalar yerine istikrarlı bir ritim.",
        "b2": "Buradaki sayılar yalnızca görsel örnektir.",
        "c": "Tempo", "g": "%0,5–1", "m": "steps",
        "n": "Acele değil, ölçülü ve sürdürülebilir tempo.",
        "su": "Acele değil, ölçülü ve sürdürülebilir tempo.",
    }, 8), "percent")

    recap = clean_scene(clean_idea({
        "t": "Özet · 7 kural", "h": "Kalıcı olan ilerleme",
        "b1": "Küçük, ölçülebilir ve sürdürülebilir adımlar.",
        "b2": d, "c": "Özet", "g": "7 kural", "m": "book",
        "n": "Özet: küçük adımlar ve süreklilik. Genel bilgilendirmedir.",
        "su": "Özet: küçük, ölçülebilir ve sürdürülebilir adımlar.",
    }, 9), "recap")

    scenes = [intro] + mids + [tempo, recap]
    step = max(0, (len(ideas) - 1) / 6)
    r = [clip("%d %s" % (i + 1, ideas[min(len(ideas) - 1, int(round(i * step)))]["h"]),
              "r", dots=False) for i in range(7)]
    return {"topic": topic, "k": k, "i1": i1, "i2": i2, "th": th,
            "tm": tm, "s": scenes, "r": r, "d": d,
            "sure": 6 * len(scenes)}


def fallback(topic, sure=60):
    """Ag/API/kalite tamamen basarisizsa: temiz, konu-adli yerel sablon."""
    t = str(topic).strip()[:60]
    need = max(7, int(round(sure / 6)) - 3)
    base = _fixed_ideas()
    f = []
    for i in range(need):
        a, b, c, e, g, h, n = base[i % 7]
        f.append({"t": "%d · %s" % (i + 1, a.split("· ", 1)[-1]),
                  "h": b, "b1": c, "b2": e, "c": g, "g": h,
                  "n": n, "v": LAYOUTS[i % len(LAYOUTS)],
                  "m": MOTIFS[i % len(MOTIFS)]})
    return normalise({"k": t.upper(), "i1": "Sır yok. Sistem var.",
                      "i2": "Konuya özel, kısa bir anlatım", "f": f,
                      "th": THEMES[sum(map(ord, t)) % len(THEMES)],
                      "d": DEFAULT_D}, t, sure)


def _one_batch(topic, used, log, tag):
    extra = ""
    if used:
        extra = ("\n\nDAHA ONCE KULLANILAN BASLIKLAR (TEKRAR ETME): "
                 + " | ".join(used[-14:])
                 + "\nSimdi bunlardan FARKLI 7 yeni fikir uret, farkli gorsel duzenler ve ikonlar sec.")
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": topic + extra}]
    for deneme in range(1, 4):
        log("NVIDIA NIM'e sahne planı soruluyor... (%s, deneme %d/3)" % (tag, deneme))
        raw = cfg.complete(messages, key=_one_batch.key, max_tokens=3000, timeout=180)
        try:
            data = parse_plan(raw)
            ok, why = kalite(data)
            if not ok:
                raise ValueError(why)
            log("  Plan kabul edildi (7 fikir).")
            return data
        except Exception as e:
            log("  Plan kabul edilmedi (%s)." % str(e)[:100])
            messages.append({"role": "assistant", "content": (raw or "")[:1200]})
            messages.append({"role": "user", "content": FEEDBACK})
    return None


def build_plan(topic, log=print, sure=60):
    topic = str(topic).strip() or "Genel bilgi"
    sure = max(60, min(600, int(sure)))
    sure = 6 * round(sure / 6)
    need = max(7, sure // 6 - 3)
    batches = math.ceil(need / 7)
    try:
        key, _ = cfg.find_api_key()
        if not key:
            raise RuntimeError("API anahtarı bulunamadı")
        _one_batch.key = key
        all_f, used, th, d, k, i1, i2 = [], [], None, None, None, None, None
        for b in range(batches):
            data = _one_batch(topic, used, log, "%d/%d" % (b + 1, batches))
            if data is None:
                log("  Bu grup alınamadı -> yerel fikirlerle dolduruluyor.")
                base = _fixed_ideas()
                take = min(7, need - len(all_f))
                for j in range(take):
                    a, bb, c, e, g, h, n = base[(len(all_f) + j) % 7]
                    all_f.append({"t": "%d · %s" % (len(all_f) + 1, a.split("· ", 1)[-1]),
                                  "h": bb, "b1": c, "b2": e, "c": g, "g": h,
                                  "n": n, "v": LAYOUTS[j % 8],
                                  "m": MOTIFS[j % 16]})
                used += [x["t"] for x in all_f[-take:]]
                continue
            if th is None:
                th = data.get("th")
                d = data.get("d")
                k = data.get("k")
                i1 = data.get("i1")
                i2 = data.get("i2")
            new = data["f"][:7]
            all_f += new
            used += [str(x.get("t", "")) for x in new]
        plan = normalise({"k": k, "i1": i1, "i2": i2,
                          "th": th, "d": d, "f": all_f[:need]}, topic, sure)
        log("Plan NVIDIA NIM'den alındı (%d sahne, tema: %s)."
            % (len(plan["s"]), plan["th"]))
        return plan, "nvidia"
    except Exception as e:
        log("NVIDIA planı alınamadı (%s: %s) -> yerel şablon kullanılıyor."
            % (type(e).__name__, str(e)[:90]))
        return fallback(topic, sure), "yerel şablon"


if __name__ == "__main__":
    args = sys.argv[1:]
    sure = 60
    if args and args[0].startswith("--sure="):
        sure = int(args[0].split("=", 1)[1])
        args = args[1:]
    p, src = build_plan(" ".join(args) or "hızlı kilo vermenin yolları", sure=sure)
    print("kaynak:", src, "| tema:", p["th"], "| sure:", p["sure"])
    for i, s in enumerate(p["s"], 1):
        print("%02d | %-24s | %-9s | %-7s | %s"
              % (i, s["t"], s["v"], s["m"], s["n"]))
