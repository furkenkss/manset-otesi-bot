# -*- coding: utf-8 -*-
"""
Pazartesi ekonomi takvimi carousel'ı "BU HAFTA EKONOMİDE NE VAR?" (yalnız haber botu).

- Veri: assets/ekonomi_takvimi_*.json (elle bakılan, resmi kaynaklı: TCMB PPK, Fed FOMC; TÜİK eklenince aynı biçim).
  Uydurma veri yok; o haftada en az 2 olay yoksa carousel yapılmaz ve normal Post akışı sürer.
- Tasarım: original_content.py Pillow yardımcıları ve kırmızı haber kimliği, 1080x1350.
- Hafta kilidi: posted.json > econ_calendar[YYYY-Www], yayından ÖNCE yazılır (Meta hatasında süreç sonlansa bile
  aynı hafta tekrar paylaşılmaz; weekly_quiz / original_content ile aynı mantık). Ağ çağrısı yok.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw

import post_reels

from contrast import readable_on_dark, text_on
import kalite

from original_content import (
    DIM, H, MARGIN, MUTED, PAGES, W, WHITE,
    _backdrop, _badge, _draw_lines, _fit_block, _font, _footer, _progress, _text_w,
)

LOCK_KEY = "econ_calendar"
ASSET_DIR = Path(__file__).resolve().parent / "assets"
MIN_EVENTS = 2
MAX_EVENTS = 6
WINDOW_HOURS = (11, 15)   # TSİ: piyasalar açılış kartından sonra, öğlen/öğleden sonra Post turu

EVENT_TYPES = {
    "ppk": {
        "title": "TCMB PPK faiz kararı",
        "why": "Politika faizi kararı kredi ve mevduat faizlerini belirler.",
    },
    "fomc": {
        "title": "Fed (FOMC) faiz kararı",
        "why": "ABD merkez bankasının faiz kararı dolar, borsa ve gelişen ülke piyasalarını etkiler.",
    },
    "tuik_tufe": {
        "title": "TÜİK enflasyon (TÜFE) açıklaması",
        "why": "Aylık ve yıllık enflasyon; maaş, kira ve faiz beklentilerini şekillendirir.",
    },
}
MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


def week_key(now: datetime) -> str:
    y, w, _ = now.isocalendar()
    return f"{y}-W{w:02d}"


def is_monday(now: datetime) -> bool:
    return now.weekday() == 0


def in_window(now: datetime) -> bool:
    return is_monday(now) and WINDOW_HOURS[0] <= now.hour <= WINDOW_HOURS[1]


def load_events(asset_dir: Path | None = None) -> list[dict]:
    out = []
    for p in sorted((asset_dir or ASSET_DIR).glob("ekonomi_takvimi_*.json")):
        try:
            for ev in json.loads(p.read_text(encoding="utf-8")).get("events", []):
                if ev.get("type") in EVENT_TYPES:
                    date.fromisoformat(ev["date"])
                    out.append(ev)
        except Exception as exc:
            print(f"Ekonomi takvimi okunamadı ({p.name}): {exc}")
    return out


def events_for_week(now: datetime, events: list[dict] | None = None) -> list[dict]:
    """now'ın bulunduğu haftanın (Pzt-Paz) olayları, tarih/saat sırasıyla."""
    evs = load_events() if events is None else events
    mon = now.date() - timedelta(days=now.weekday())
    sun = mon + timedelta(days=6)
    week = [e for e in evs if mon <= date.fromisoformat(e["date"]) <= sun]
    week.sort(key=lambda e: (e["date"], e.get("time_tsi", "")))
    return week[:MAX_EVENTS]


def _week_label(now: datetime) -> str:
    mon = now.date() - timedelta(days=now.weekday())
    sun = mon + timedelta(days=6)
    if mon.month == sun.month:
        return f"{mon.day}–{sun.day} {MONTHS[sun.month - 1]}"
    return f"{mon.day} {MONTHS[mon.month - 1]} – {sun.day} {MONTHS[sun.month - 1]}"


# ----------------------------------------------------------------------------
# Slaytlar
# ----------------------------------------------------------------------------
def _cover(now, n_events, page, accent, out, total) -> Path:
    im = _backdrop(W, H, accent)
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([(0, 0), (W, 10)], fill=(*accent, 255))
    _badge(d, MARGIN, 92, "EKONOMİ TAKVİMİ", accent)
    _progress(d, W, 116, 0, total, accent)
    y = 330
    f, lines, lh = _fit_block(d, "BU HAFTA EKONOMİDE NE VAR?", W - 2 * MARGIN, 520, (104, 96, 88, 80), True, 1.16)
    y = _draw_lines(d, (MARGIN, y), lines, f, lh, WHITE)
    y += 34
    d.rectangle([(MARGIN, y), (MARGIN + 140, y + 8)], fill=(*accent, 255))
    y += 44
    f2, l2, lh2 = _fit_block(d, f"{_week_label(now)} • {n_events} önemli olay", W - 2 * MARGIN, 140, (44, 40, 36), True)
    _draw_lines(d, (MARGIN, y), l2, f2, lh2, (*readable_on_dark(accent), 255))
    py = H - 250
    pf = _font(30, True)
    label = post_reels.kaydir("KAYDIR  →", "BU HAFTA")
    pw = _text_w(d, label, pf) + 64
    d.rounded_rectangle([(W - MARGIN - pw, py), (W - MARGIN, py + 70)], radius=35, outline=(*accent, 255), width=3)
    d.text((W - MARGIN - pw // 2, py + 35), label, font=pf, fill=WHITE, anchor="mm")
    d.text((MARGIN, py + 35), "KAYDET", font=_font(26, True), fill=MUTED, anchor="lm")
    _footer(d, W, H, page, accent, "")
    im.convert("RGB").save(out, "JPEG", **kalite.JPEG)
    return out


def _event_slide(ev, idx, total, page, accent, out) -> Path:
    meta = EVENT_TYPES[ev["type"]]
    dt = date.fromisoformat(ev["date"])
    im = _backdrop(W, H, accent)
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([(0, 0), (W, 10)], fill=(*accent, 255))
    _badge(d, MARGIN, 92, "EKONOMİ TAKVİMİ", accent, 24)
    _progress(d, W, 116, idx + 1, total, accent)
    top, bottom = 200, H - 180
    f, lines, lh = _fit_block(d, meta["title"], W - 2 * MARGIN, 220, (64, 58, 52, 46), True, 1.16)
    fb, lb, lhb = _fit_block(d, meta["why"], W - 2 * MARGIN, 330, (46, 42, 38, 34), False, 1.42)
    date_h = 250
    time_txt = f"Saat {ev['time_tsi']} (TSİ)" if ev.get("time_tsi") else ""
    block_h = date_h + 70 + len(lines) * lh + 40 + (60 if time_txt else 0) + 46 + len(lb) * lhb
    y = top + max(0, (bottom - top - block_h) // 2)
    d.text((MARGIN - 6, y), f"{dt.day:02d}", font=_font(210, True), fill=(*readable_on_dark(accent), 255))
    d.text((MARGIN + 330, y + 70), MONTHS[dt.month - 1].upper(), font=_font(54, True), fill=WHITE)
    d.text((MARGIN + 330, y + 140), DAYS[dt.weekday()], font=_font(40, False), fill=MUTED)
    y += date_h + 20
    y = _draw_lines(d, (MARGIN, y), lines, f, lh, WHITE)
    y += 30
    if time_txt:
        d.text((MARGIN, y), time_txt, font=_font(38, True), fill=(*readable_on_dark(accent), 255))
        y += 60
    d.rectangle([(MARGIN, y), (MARGIN + 90, y + 6)], fill=(*accent, 255))
    y += 46
    _draw_lines(d, (MARGIN, y), lb, fb, lhb, (226, 232, 240))
    _footer(d, W, H, page, accent, f"{idx + 2}/{total}" + post_reels.kaydir("  •  KAYDIR →", ""))
    im.convert("RGB").save(out, "JPEG", **kalite.JPEG)
    return out


def _outro(page, accent, out, total) -> Path:
    im = _backdrop(W, H, accent)
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([(0, 0), (W, 10)], fill=(*accent, 255))
    _badge(d, MARGIN, 92, "HAFTA BOYUNCA", accent)
    _progress(d, W, 116, total - 1, total, accent)
    f, lines, lh = _fit_block(d, "Kaydet, hafta boyunca lazım olacak", W - 2 * MARGIN, 420, (84, 76, 68, 60), True, 1.2)
    _draw_lines(d, (MARGIN, 330), lines, f, lh, WHITE)
    cy = H - 470
    d.rounded_rectangle([(MARGIN, cy), (W - MARGIN, cy + 250)], radius=30, fill=(*accent, 255))
    d.text((W // 2, cy + 62), "TAKİP ET", font=_font(56, True), fill=text_on(accent), anchor="mm")
    d.text((W // 2, cy + 132), page["handle"], font=_font(44, True), fill=text_on(accent), anchor="mm")
    d.text((W // 2, cy + 200), "Kaydet  •  Paylaş", font=_font(30, True), fill=text_on(accent), anchor="mm")
    _footer(d, W, H, page, accent, f"{total}/{total}")
    im.convert("RGB").save(out, "JPEG", **kalite.JPEG)
    return out


def render_calendar(now: datetime, events: list[dict], out_dir: Path) -> list[Path]:
    page = PAGES["news"]
    accent = page["accent"]
    out_dir.mkdir(parents=True, exist_ok=True)
    total = len(events) + 2
    slides = [_cover(now, len(events), page, accent, out_dir / "econ_1.jpg", total)]
    for i, ev in enumerate(events):
        slides.append(_event_slide(ev, i, total, page, accent, out_dir / f"econ_{i + 2}.jpg"))
    slides.append(_outro(page, accent, out_dir / f"econ_{total}.jpg", total))
    return slides


def build_caption(now: datetime, events: list[dict]) -> str:
    lines = [f"BU HAFTA EKONOMİDE NE VAR? ({_week_label(now)})", ""]
    for ev in events:
        dt = date.fromisoformat(ev["date"])
        t = f" • {ev['time_tsi']} TSİ" if ev.get("time_tsi") else ""
        lines.append(f"{dt.day} {MONTHS[dt.month - 1]} {DAYS[dt.weekday()]}{t}: {EVENT_TYPES[ev['type']]['title']}")
    lines += ["", "Kaydet, hafta boyunca lazım olacak.", "Takvim için @manset.otesi'yi takip et.", "",
              "#ekonomi #faiz #merkezbankası #piyasalar #haftalıktakvim"]
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# Yayın akışı (bot.py > try_house_special_card çağırır)
# ----------------------------------------------------------------------------
def run_econ_calendar(
    data: dict,
    now_tr: datetime,
    upload_fn: Callable[[Path], str],
    publish_carousel_fn: Callable[..., object],
    sanitize_fn: Callable[[str], str] | None = None,
    save_fn: Callable[[dict], None] | None = None,
    out_dir: Path = Path("."),
    events: list[dict] | None = None,
    force: bool = False,
) -> bool | None:
    """None: devreye girmedi (Pazartesi/pencere dışı, kilitli ya da hafta <2 olay) -> normal Post akışı sürer.
    True: yayınlandı. False: kurul reddetti/yükleme başarısız (kilit yayından önce yazıldıysa korunur)."""
    if not force and not in_window(now_tr):
        return None
    wk = week_key(now_tr)
    if (data.get(LOCK_KEY) or {}).get(wk):
        return None
    week_events = events_for_week(now_tr, events)
    if len(week_events) < MIN_EVENTS:
        return None
    try:
        slides = render_calendar(now_tr, week_events, out_dir)
    except ValueError as exc:
        print(f"Ekonomi takvimi çizilemedi: {exc}")
        return None
    caption = build_caption(now_tr, week_events)
    if sanitize_fn:
        caption = sanitize_fn(caption)
    urls = [upload_fn(p) for p in slides]
    if not all(urls):
        print("Ekonomi takvimi görsel yüklemesi başarısız; normal Post akışına dönülüyor.")
        return None
    # Hafta kilidi yayından ÖNCE yazılır ve kaydedilir
    data.setdefault(LOCK_KEY, {})[wk] = {"ts": now_tr.isoformat(), "n": len(week_events)}
    for old in sorted(data[LOCK_KEY].keys())[:-12]:
        data[LOCK_KEY].pop(old, None)
    if save_fn:
        save_fn(data)
    if not publish_carousel_fn(urls, caption, review_image=slides[0]):
        return False
    today_key = now_tr.strftime("%Y-%m-%d")
    counts = data.setdefault("daily_counts", {}).setdefault(today_key, {"reels": 0, "posts": 0, "stories": 0, "breaking": 0})
    counts["posts"] = counts.get("posts", 0) + 1
    return True
