""""Yarın ne var?" Reels'i, haber sayfası (kullanıcı isteği 24.12.2026). Akşam bir Reels turunun yerine geçer.

Yalnız kesin takvim: emekli/memur maaş günleri, TÜİK enflasyonu, Merkez Bankası/Fed kararı, resmî tatil, vergi son günü.
Haber akışından tahmin yapılmaz. Gösterilecek en az 2 satır yoksa (ve büyük olay yoksa) video çıkmaz.
"""
from __future__ import annotations

import os
import json
from datetime import date, datetime, timedelta
from pathlib import Path

STATE_KEY = "yarin"
ROOT = Path(__file__).resolve().parent
HOURS = (20, 21, 22, 23)
MIN_ROWS = 2
MAX_TRIES = 2
MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
DAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
# SGK ödeme günleri, tahsis numarasının son rakamına göre (4A: ayın 17-26'sı, 4B: 25-28'i)
SSK = {17: "9", 18: "7", 19: "5", 20: "3", 21: "1", 22: "8", 23: "6", 24: "4", 25: "2", 26: "0"}
BAGKUR = {25: "9, 7, 5", 26: "3, 1", 27: "8, 6, 4", 28: "2, 0"}


def due(data: dict, now_tr: datetime) -> bool:
    # 1.01.2027: ilk 3 sn'de geçen %88-91, en çok 120 izlenme; sıra habere kalır
    if os.environ.get("YARIN_REELS") != "1":
        return False
    st = data.get(STATE_KEY) or {}
    day = now_tr.strftime("%Y-%m-%d")
    return now_tr.hour in HOURS and st.get("last") != day and int((st.get("tries") or {}).get(day, 0)) < MAX_TRIES


def note_try(data: dict, now_tr: datetime) -> None:
    st = data.setdefault(STATE_KEY, {})
    day = now_tr.strftime("%Y-%m-%d")
    st["tries"] = {day: int((st.get("tries") or {}).get(day, 0)) + 1}


def mark_done(data: dict, now_tr: datetime) -> None:
    data.setdefault(STATE_KEY, {})["last"] = now_tr.strftime("%Y-%m-%d")


def _calendar() -> dict:
    return json.loads((ROOT / "assets" / "yarin_takvimi.json").read_text(encoding="utf-8"))


def _econ_events() -> list:
    out = []
    for p in sorted((ROOT / "assets").glob("ekonomi_takvimi_*.json")):
        out += json.loads(p.read_text(encoding="utf-8")).get("events", [])
    return out


def _tufe_day(d: date, holidays: dict) -> bool:
    """TÜİK tüketici enflasyonunu ayın 3'ünde, tatile denk gelirse ilk iş gününde açıklar."""
    x = date(d.year, d.month, 3)
    while x.weekday() >= 5 or x.isoformat() in holidays:
        x += timedelta(days=1)
    return x == d


def events(day: date, cal: dict | None = None, econ: list | None = None) -> list:
    """O günün kesin olayları: [(etiket, değer, büyük_mü)]."""
    cal = cal or _calendar()
    econ = _econ_events() if econ is None else econ
    key, holidays = day.isoformat(), cal.get("tatiller", {})
    out = []
    if key in holidays:
        out.append(("Resmî tatil", holidays[key], True))
    if _tufe_day(day, holidays):
        out.append(("Enflasyon (TÜİK)", "Saat 10.00", True))
    for ev in econ:
        if ev.get("date") == key and ev.get("type") in ("ppk", "fomc"):
            label = "Merkez Bankası faiz kararı" if ev["type"] == "ppk" else "Fed faiz kararı (ABD)"
            out.append((label, f"Saat {ev['time_tsi']}", True))
    if key in cal.get("son_gunler", {}):
        label, val = cal["son_gunler"][key]
        out.append((label, val, True))
    # Hafta sonu ve resmî tatilde ödeme günü öne ya da sonraya kayabilir: emin olunmayan güne yazılmaz
    if day.weekday() < 5 and key not in holidays:
        if day.day == 15:
            out.append(("Memur maaşı", "Hesaplarda", True))
        if day.day in SSK:
            out.append(("SSK emeklisi (4A)", f"Son rakam {SSK[day.day]}", False))
        if day.day in BAGKUR:
            out.append(("Bağ-Kur emeklisi (4B)", f"Son rakam {BAGKUR[day.day]}", False))
    return out


def content(now_tr: datetime, cal: dict | None = None, econ: list | None = None) -> dict | None:
    day = (now_tr + timedelta(days=1)).date()
    found = events(day, cal, econ)
    if len(found) < MIN_ROWS and not any(big for _a, _b, big in found):
        return None
    if not found:
        return None
    date_s = f"{day.day} {MONTHS[day.month - 1]}"
    rows = [(a, b) for a, b, _big in found][:6]
    pay = all(a.startswith(("SSK", "Bağ-Kur", "Memur")) for a, _b in rows)
    memur = any(a.startswith("Memur") for a, _b in rows)
    head = ("Yarın memur maaşı günü" if memur and len(rows) == 1 else "Yarın maaş günü" if memur else "Yarın emekli maaşı günü") \
        if pay else "Yarının takvimi"
    scenes = [{"kicker": "YARIN NE VAR?", "big": date_s.replace("i", "İ").upper(), "head": f"{DAYS[day.weekday()]}: {head}",
               "rows": rows}]
    caption = (f"Yarın ne var? {date_s} {DAYS[day.weekday()]}\n\n" + "\n".join(f"• {a}: {b}" for a, b in rows) +
               ("\n\nSon rakam: tahsis numaranızın son hanesi." if any("Son rakam" in b for _a, b in rows) else "") +
               f"\n\n@manset.otesi\n#yarın {'#emekli' if pay else '#gündem'} #ekonomi")
    return {"scenes": scenes, "caption": caption, "outro": "Yarın ne olacak, her akşam burada"}
