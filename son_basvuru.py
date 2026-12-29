""""Son başvuru tarihleri": pazartesi haftalık kaydetmelik liste Reels'i (furkan 30.12.2026).

Tarihler yapay zekâyla üretilmez: haber başlığında/özetinde "başvuru ... <gün ay> ... kadar / sona eriyor" diye açıkça
yazan tarih alınır, başlık aynen gösterilir. RSS her turda görüldükçe havuza yazılır (haftada bir okumak yetmez).
En az 3 geçerli madde yoksa video çıkmaz.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import econ_flash
import yarin

STATE_KEY = "son_basvuru"
HOURS = range(11, 20)
MIN_ITEMS, MAX_ITEMS = 3, 5
AHEAD_DAYS = 21
POOL_MAX = 120
MAX_TRIES = 2
TITLE_MAX = 105
_MONTH_NAMES = ("ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık")
_DATE = re.compile(r"(?<![\d.])(\d{1,2})\s+(" + "|".join(_MONTH_NAMES) + r")(?:\s+(20\d\d))?")
_DEADLINE = re.compile(r"son başvuru|son gün|sona er|kadar|bitiyor|biteceğ|dolacak|doluyor")
# Başlık madde olarak okunacak: soru, merak ya da geçmiş olay başlığı listeye girmez
_BAD_TITLE = re.compile(r"\?|ne zaman|nasıl|\bm[ıiuü]\b|sona erdi|doldu\b|son dakika|işte|açıklandı mı")
_seen: list = []


def deadline(text: str, today: date) -> date | None:
    """Başvurunun son günü: başvuru + bitiş ifadesi geçen cümledeki son tarih ("1-15 Ocak" → 15 Ocak)."""
    for sent in re.split(r"(?<=[.!?])\s+", econ_flash.tr_lower(text)):
        if "başvur" not in sent or not _DEADLINE.search(sent):
            continue
        dates = list(_DATE.finditer(sent))
        if not dates or len(dates) > 2:
            continue
        m = dates[-1]
        month = _MONTH_NAMES.index(m.group(2)) + 1
        year = int(m.group(3) or (today.year + (1 if month < today.month - 6 else 0)))
        try:
            return date(year, month, int(m.group(1)))
        except ValueError:
            continue
    return None


def see(title: str, summary: str, source: str, tier: int) -> None:
    """RSS okunurken çağrılır (yalnız bellek); harvest() dosyaya yazar."""
    if "başvur" in econ_flash.tr_lower(f"{title} {summary}"):
        _seen.append((title, summary, source, tier))


def harvest(data: dict, now_tr: datetime) -> None:
    if not _seen:
        return
    pool = data.setdefault(STATE_KEY, {}).setdefault("havuz", [])
    today = now_tr.date()
    while _seen:
        title, summary, source, tier = _seen.pop(0)
        low = econ_flash.tr_lower(title)
        if "başvur" not in low or _BAD_TITLE.search(low) or len(title) > TITLE_MAX or econ_flash._FOREIGN_RE.search(low):
            continue
        day = deadline(title, today) or deadline(summary, today)
        if not day or not today <= day <= today + timedelta(days=90):
            continue
        item = {"t": title, "d": day.isoformat(), "src": source, "tier": tier}
        if not any(_same(item, p) for p in pool):
            pool.append(item)
    data[STATE_KEY]["havuz"] = [p for p in pool if p["d"] >= today.isoformat()][-POOL_MAX:]


def _words(title: str) -> set:
    return {w[:6] for w in re.findall(r"[a-zçğıöşü]{4,}", econ_flash.tr_lower(title))} - {"başvur", "sona", "tarihi", "eriyor"}


def _same(a: dict, b: dict) -> bool:
    return len(_words(a["t"]) & _words(b["t"])) >= 2


def pick(data: dict, now_tr: datetime) -> list:
    """Önümüzdeki 3 haftada dolacak, 1. kademe kaynaklı maddeler; en yakın tarih önce."""
    today = now_tr.date()
    pool = (data.get(STATE_KEY) or {}).get("havuz") or []
    live = [p for p in pool if p.get("tier") == 1 and today.isoformat() <= p["d"] <= (today + timedelta(days=AHEAD_DAYS)).isoformat()]
    return sorted(live, key=lambda p: p["d"])[:MAX_ITEMS]


def week(now_tr: datetime) -> str:
    return "%d-W%02d" % now_tr.isocalendar()[:2]


def due(data: dict, now_tr: datetime) -> bool:
    st = data.get(STATE_KEY) or {}
    return (now_tr.weekday() == 0 and now_tr.hour in HOURS and st.get("last") != week(now_tr)
            and (st.get("tries") or {}).get(week(now_tr), 0) < MAX_TRIES)


def note_try(data: dict, now_tr: datetime) -> None:
    st = data.setdefault(STATE_KEY, {})
    st["tries"] = {week(now_tr): (st.get("tries") or {}).get(week(now_tr), 0) + 1}


def mark_done(data: dict, now_tr: datetime) -> None:
    data.setdefault(STATE_KEY, {})["last"] = week(now_tr)


def content(items: list) -> dict | None:
    if len(items) < MIN_ITEMS:
        return None
    scenes = [{"kicker": "KAYDET, KAÇIRMA", "big": f"{len(items)} TARİH", "head": "Süresi dolmak üzere olan başvurular",
               "rows": []}]
    lines = []
    for p in items:
        d = date.fromisoformat(p["d"])
        label = f"{d.day} {yarin.MONTHS[d.month - 1]}"
        scenes.append({"kicker": "SON BAŞVURU", "big": label.replace("i", "İ").upper(), "head": p["t"],
                       "rows": [("Gün", yarin.DAYS[d.weekday()])], "source": f"Kaynak: {p['src']}"})
        lines.append(f"• {label} {yarin.DAYS[d.weekday()]}: {p['t']} ({p['src']})")
    caption = ("Bu haftanın son başvuru tarihleri\n\n" + "\n".join(lines) +
               "\n\nBaşvurmadan önce kurumun resmî duyurusuna bak.\n\nKaydet, lazım olana gönder.\n\n"
               "@manset.otesi\n#başvuru #sonbaşvuru #gündem")
    return {"scenes": scenes, "caption": caption, "outro": "Her pazartesi yeni liste burada"}
