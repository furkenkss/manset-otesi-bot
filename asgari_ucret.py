"""Asgari ücret özel Reels'i: toplantı öncesi bilgi ve karar çıkınca SON DAKİKA sonucu (kullanıcı isteği 22.12.2026).

Yalnız elle çalışır (`mode=asgari_ucret`). `asgari_net` girdisi boşsa toplantı Reels'i, doluysa sonuç Reels'i üretilir.
Net rakam resmi açıklamadan elle girilir; zam oranı ondan hesaplanır, tahmin ya da iddia yazılmaz.
Brüt yazılmaz: karar gecesi kaynaklar farklı brüt verdi, netten hesap da kuruş yuvarlaması yüzünden tutmayabilir.
"""
from __future__ import annotations

import re
from datetime import datetime

from PIL import ImageDraw

import data_reels as dr

STATE_KEY = "asgari_ucret"
SCENE_SEC = 4.5
NET_2026, BRUT_2026 = 28075.50, 33030.00   # 2026 boyunca geçerli tutarlar
NET_RATIO = 0.85                           # brütten yalnız %14 SGK + %1 işsizlik kesilir (gelir/damga vergisi istisnası)

# TÜRK-İŞ, dört kişilik aile, en güncel ay (kullanıcı isteği 22.12.2026). Yeni ay açıklanınca üçünü birlikte güncelle.
LIMIT_MONTH, HUNGER, POVERTY = "Kasım 2026", 39507.96, 128690.42

# Üçüncü toplantı (22.12.2026): AA, Ekonomim ve Bigpara'dan doğrulandı
MEETING_AT = (2026, 12, 22, 16, 30)
MEETING = {
    "title": "Asgari ücrette üçüncü toplantı bugün saat 16.30'da",
    "summary": "Asgari Ücret Tespit Komisyonu, 2027 asgari ücreti için 22 Aralık'ta üçüncü kez toplanıyor.",
    "outro": "Karar açıklanınca rakam burada",
    "scenes": [
        {"kicker": "ASGARİ ÜCRET", "big": "16.30", "head": "Üçüncü toplantı bugün saat 16.30'da başlıyor",
         "rows": [("Yer", "Çalışma Bakanlığı"), ("Konu", "2027 asgari ücreti")]},
        {"kicker": "ŞU ANKİ ASGARİ ÜCRET", "big": "28.075,50 TL", "head": "2026'da net asgari ücret",
         "rows": [("Brüt", "33.030 TL"), ("Geçen yılki zam", "%27")]},
        {"kicker": "İŞÇİNİN TALEBİ", "big": "46.000 TL", "head": "TÜRK-İŞ net 46 bin TL istiyor",
         "rows": [("Ek talep", "Temmuzda ara zam"), ("Bu rakam", "Talep, karar değil")]},
        {"kicker": "TAKVİM", "big": "31 ARALIK", "head": "Karar en geç 31 Aralık'a kadar bekleniyor",
         "rows": [("1. toplantı", "9 Aralık"), ("2. toplantı", "15 Aralık"),
                  ("Yeni ücret", "1 Ocak 2027")]},
    ],
    "caption": (
        "Asgari ücrette üçüncü toplantı bugün saat 16.30'da.\n\n"
        "Asgari Ücret Tespit Komisyonu, 2027'de geçerli olacak asgari ücret için Çalışma ve Sosyal Güvenlik Bakanlığı'nda "
        "üçüncü kez toplanıyor.\n\n"
        "• Şu anki asgari ücret: net 28.075,50 TL, brüt 33.030 TL\n"
        "• TÜRK-İŞ'in talebi: net 46 bin TL ve temmuzda ara zam\n"
        "• İlk iki toplantı 9 ve 15 Aralık'ta yapıldı\n"
        "• Karar en geç 31 Aralık'a kadar bekleniyor, bugün açıklanmayabilir\n"
        "• Yeni ücret 1 Ocak 2027'de geçerli olacak\n\n"
        "@manset.otesi\n#asgariücret #asgariücret2027 #ekonomi #gündem"),
}


def parse_amount(text: str) -> float:
    """'33.500,50', '33500,50' ya da '33500' -> sayı. Belirsiz ya da mantıksız değer ValueError verir."""
    s = re.sub(r"\s|TL|₺", "", str(text or ""), flags=re.I)
    if not re.fullmatch(r"(?:\d{5}|\d{2}\.\d{3})(?:,\d{1,2})?", s):
        raise ValueError(f"Geçersiz net tutar: {text!r} (örnek: 33.500,50)")
    v = float(s.replace(".", "").replace(",", "."))
    if not NET_2026 < v < NET_2026 * 2:
        raise ValueError(f"Net tutar beklenen aralık dışında: {text!r}")
    return v


def money(v: float) -> str:
    whole = abs(v - round(v)) < 0.005
    return dr._fmt_tr(v, 0 if whole else 2) + " TL"


def result_content(net_text: str) -> dict:
    net = parse_amount(net_text)
    pct = (net - NET_2026) / NET_2026 * 100
    if abs(pct - round(pct)) < 0.1:  # resmi oran tam sayı açıklanıyor (22.12.2026: %30), kuruş yuvarlaması %30,08 göstermesin
        pct = round(pct)
    pct_s = "%" + re.sub(r",?0+$", "", dr._fmt_tr(pct, 2)) if "," in dr._fmt_tr(pct, 2) else "%" + dr._fmt_tr(pct, 2)
    n, diff = money(net), money(round(net - NET_2026, 2))
    hunger, poverty = money(HUNGER), money(POVERTY)
    gap = round(net - HUNGER, 2)
    gap_label = "Açlık sınırından fark"
    gap_text = f"{money(abs(gap))} " + ("üstünde" if gap >= 0 else "altında")
    return {
        "title": f"2027 asgari ücreti net {n} oldu",
        "summary": f"2027'de geçerli olacak asgari ücret net {n} olarak açıklandı. Zam oranı {pct_s}.",
        "outro": "Günün önemli haberleri her gün burada",
        "scenes": [
            {"kicker": "SON DAKİKA", "big": n, "head": "2027 asgari ücreti belli oldu",
             "rows": [("Zam oranı", pct_s), ("2026 net", money(NET_2026))]},
            {"kicker": "NE KADAR ARTTI?", "big": f"+{diff}", "head": "Net asgari ücretteki aylık artış",
             "rows": [("2026 net", money(NET_2026)), ("2027 net", n), ("Zam oranı", pct_s)]},
            {"kicker": "AÇLIK SINIRI", "big": hunger, "head": f"TÜRK-İŞ, {LIMIT_MONTH}: dört kişilik aile",
             "rows": [("Yoksulluk sınırı", poverty), ("Yeni net ücret", n), (gap_label, f"{'+' if gap >= 0 else '-'}{money(abs(gap))}")]},
            {"kicker": "NE ZAMAN GEÇERLİ?", "big": "1 OCAK 2027", "head": "Yeni ücret 1 Ocak'ta yürürlüğe giriyor",
             "rows": [("Net", n), ("Zam oranı", pct_s)]},
        ],
        "caption": (
            f"SON DAKİKA: 2027 asgari ücreti net {n} oldu.\n\n"
            f"• Net: {n}\n• Zam oranı: {pct_s}\n"
            f"• Net ücrete aylık artış: {diff}\n• 2026'daki net ücret: {money(NET_2026)}\n"
            f"• Açlık sınırı: {hunger}\n• Yoksulluk sınırı: {poverty}\n"
            f"• Yeni net ücret açlık sınırının {gap_text}\n"
            "• Yeni ücret 1 Ocak 2027'de geçerli olacak\n\n"
            f"Açlık ve yoksulluk sınırı: TÜRK-İŞ, {LIMIT_MONTH}, dört kişilik aile.\n\n"
            "@manset.otesi\n#asgariücret #asgariücret2027 #sondakika #ekonomi"),
    }


def meeting_open(now_tr: datetime) -> bool:
    """Toplantı Reels'i yalnız toplantı günü ve başlamadan önce çıkar."""
    y, mo, d, h, mi = MEETING_AT
    return (now_tr.year, now_tr.month, now_tr.day) == (y, mo, d) and (now_tr.hour, now_tr.minute) < (h, mi)


def duration_of(content: dict) -> float:
    return len(content["scenes"]) * SCENE_SEC


def render_reel(out_path, content, brand, duration, audio_path=None):
    """Her sahne: üst etiket, büyük veri, başlık, bilgi satırları. Sığmayan metin ValueError (kesik kart yayınlanmaz)."""
    brand = dr._check_brand(brand)
    accent = brand["accent"]
    bright = dr._lighten(accent, 0.42)
    base = dr._make_base(brand, "", [(0.88, 0.17, 340, 0.55), (0.05, 0.85, 280, 0.25)])

    def fit(text, w, size, mn, bold, lines):
        f, ls, s = dr._fit_text(text, w, size, mn, bold, lines)
        if ls and ls[-1].endswith("…"):
            raise ValueError(f"Metin karta sığmadı: {text[:60]}")
        return f, ls, s

    scenes = [{"kicker": fit(s["kicker"], dr.CONTENT_W, 52, 36, True, 1),
               "big": fit(s["big"], dr.CONTENT_W, 180, 90, True, 1),
               "head": fit(s["head"], dr.CONTENT_W, 78, 52, True, 3),
               "rows": [(fit(a, 380, 42, 30, False, 1), fit(b, 440, 50, 32, True, 1)) for a, b in s["rows"]]}
              for s in content["scenes"]]
    count = len(scenes)
    ROW_H, ROW_GAP = 116, 18

    def progress(im, idx, frac):
        gap = 14
        w = (dr.CONTENT_W - gap * (count - 1)) / count
        for i in range(count):
            x = dr.SAFE_X + i * (w + gap)
            dr._rr(im, x, 322, x + w, 332, 5, (51, 65, 85))
            f = 1.0 if i < idx else frac if i == idx else 0.0
            if f > 0.02:
                dr._rr(im, x, 322, x + w * f, 332, 5, bright)

    def scene(im, d, idx, t):
        s = scenes[idx]
        progress(im, idx, min(1.0, t / SCENE_SEC))
        kf, kl, ks = s["kicker"]
        bf, bl, bs = s["big"]
        hf, hl, hs = s["head"]
        rows_h = len(s["rows"]) * (ROW_H + ROW_GAP) - ROW_GAP
        total = ks * 1.9 + 34 + bs * 1.2 + 24 + len(hl) * hs * 1.2 + 56 + rows_h
        if total > dr.CONTENT_BOTTOM - 380:
            raise ValueError(f"Sahne {idx + 1} karta sığmadı")
        y = 380 + (dr.CONTENT_BOTTOM - 380 - total) * 0.42
        kw = dr._tw(kf, kl[0]) + 56
        dr._rr(im, dr.SAFE_X, y, dr.SAFE_X + kw, y + ks * 1.9, 18, accent)
        d.text((dr.SAFE_X + 28, y + ks * 0.95), kl[0], font=kf, fill=dr.WHITE if accent[1] < 90 else dr._on_color(accent), anchor="lm")
        y += ks * 1.9 + 34
        a = dr._ease(dr._seg(t, 0.0, 0.3))
        dr._text(d, (dr.SAFE_X, y + (1 - a) * 50), bl[0], bf, bright, a)
        y += bs * 1.2 + 24
        a = dr._ease(dr._seg(t, 0.08, 0.3))
        for ln in hl:
            dr._text(d, (dr.SAFE_X, y + (1 - a) * 40), ln, hf, dr.WHITE, a)
            y += hs * 1.2
        y += 56
        for i, (lab, val) in enumerate(s["rows"]):
            a = dr._ease(dr._seg(t, 0.15 + i * 0.08, 0.3))
            if a > 0.01:
                x0, y0 = dr.SAFE_X + (1 - a) * 80, y + i * (ROW_H + ROW_GAP)
                dr._rr(im, x0, y0, x0 + dr.CONTENT_W, y0 + ROW_H, 24, dr.CARD, a)
                dr._rr(im, x0, y0, x0 + 12, y0 + ROW_H, 6, accent, a)
                d.text((x0 + 46, y0 + ROW_H / 2), lab[1][0], font=lab[0], fill=dr._mix(dr.CARD, dr.GREY, a), anchor="lm")
                d.text((x0 + dr.CONTENT_W - 40, y0 + ROW_H / 2), val[1][0], font=val[0], fill=dr._mix(dr.CARD, dr.WHITE, a), anchor="rm")

    settled = {}

    def frame(t):
        idx = min(count - 1, int(t / SCENE_SEC))
        local = t - idx * SCENE_SEC
        if local > 1.0:  # hareket bitti: sahne bir kez çizilir, yalnız ilerleme çubuğu akar
            if idx not in settled:
                im = base.copy()
                scene(im, ImageDraw.Draw(im), idx, 1.0)
                settled[idx] = im
            im = settled[idx].copy()
            progress(im, idx, min(1.0, local / SCENE_SEC))
            return im
        im = base.copy()
        scene(im, ImageDraw.Draw(im), idx, local)
        return im

    n = int(round(duration * dr.FPS))
    return dr._encode((frame(i / dr.FPS) for i in range(n)), out_path, dr.FPS, duration, audio_path)
