""""Sana ne kadar?" Reels'i: emekli/memur zammı açıklanınca yeni tutar hesabı (furkan 30.12.2026).

Oranlar elle yazılmaz: haber metinlerinde en az 2 farklı kaynak aynı oranı kesin dille yazmalı. TÜİK'in altı aylık
enflasyonu belli olmadan (ocak/temmuz başı) çalışmaz; o güne kadarki "5 aylık fark belli oldu" haberleri sayılmaz.
Sığmayan ya da çelişen veri varsa video çıkmaz.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

import econ_flash
import yarin

STATE_KEY = "zam_hesabi"
MONTHS = ("Ocak", "Temmuz")
LAST_DAY = 20
MAX_TRIES = 3
NET_2026, NET_2027 = 28075.50, 36521.10   # asgari ücret (22.12.2026 kararı; Resmî Gazete)
SAMPLES = {"emekli": (25000, 30000, 35000, 45000), "memur": (35000, 45000, 55000, 70000)}
LABELS = {"emekli": "SSK ve Bağ-Kur emeklisi", "memur": "Memur ve memur emeklisi"}
_GROUP = re.compile(r"(?P<memur>memur(?:lar)?(?:[ıi]n)?(?:\s+ve\s+memur)?(?:\s+emekli\w*)?)|(?P<emekli>\bssk\b|bağ-?kur)")
_PCT = re.compile(r"(?:yüzde|%)\s*(\d{1,2}(?:[.,]\d{1,2})?)")
_FIRM = re.compile(r"belli oldu|kesinleşti|açıklandı|\boldu\b|netleşti|olarak belirlendi")
_SOFT = re.compile(r"tahmin|beklen|olacak|olabilir|senaryo|anket|garanti|\d\s*aylık|kümülatif|şimdiden|en az|\?")
# Oranın bir bileşeni (toplu sözleşme, enflasyon farkı, refah payı) toplam zam sanılmasın
_PART = re.compile(r"toplu sözleşme|fark|refah|enflasyon|seyyanen")


def period(now_tr: datetime) -> str:
    return f"{now_tr.year}-{1 if now_tr.month < 7 else 2}"


def release_time(now_tr: datetime) -> datetime | None:
    """Ocak/temmuz enflasyonunun açıklandığı an (TÜİK: ayın 3'ü, tatilse ilk iş günü, 10.00)."""
    if now_tr.month not in (1, 7):
        return None
    holidays = yarin._calendar().get("tatiller", {})
    for d in range(3, 12):
        day = now_tr.replace(day=d, hour=10, minute=0, second=0, microsecond=0)
        if yarin._tufe_day(day.date(), holidays):
            return day
    return None


def due(data: dict, now_tr: datetime) -> bool:
    at = release_time(now_tr)
    st = data.get(STATE_KEY) or {}
    tries = (st.get("tries") or {}).get(now_tr.strftime("%Y-%m-%d"), 0)
    return (at is not None and at <= now_tr and now_tr.day <= LAST_DAY and period(now_tr) not in (st.get("done") or [])
            and tries < MAX_TRIES)


def note_try(data: dict, now_tr: datetime) -> None:
    st = data.setdefault(STATE_KEY, {})
    day = now_tr.strftime("%Y-%m-%d")
    st["tries"] = {day: (st.get("tries") or {}).get(day, 0) + 1}


def mark_done(data: dict, now_tr: datetime) -> None:
    st = data.setdefault(STATE_KEY, {})
    st["done"] = ((st.get("done") or []) + [period(now_tr)])[-6:]


def related(title: str, summary: str = "") -> bool:
    t = econ_flash.tr_lower(f"{title} {summary}")
    return bool(re.search(r"emekli|memur|bağ-?kur|\bssk\b", t)) and bool(re.search(r"zam|maaş|aylı[kğ]", t))


def rates_in(text: str) -> dict:
    """Metindeki kesin ifadeli oranlar: {"emekli": {12.19}, "memur": {...}}. Her oran kendinden önceki son gruba yazılır."""
    out: dict = {"emekli": set(), "memur": set()}
    for sent in re.split(r"(?<=[.!?])\s+|\n+", econ_flash.tr_lower(text)):
        if _SOFT.search(sent) or not _FIRM.search(sent):
            continue
        groups = [(m.start(), "memur" if m.group("memur") else "emekli") for m in _GROUP.finditer(sent)]
        for m in _PCT.finditer(sent):
            before = [g for pos, g in groups if pos < m.start()]
            if not before:
                continue
            last = max(pos for pos, _g in groups if pos < m.start())
            if _PART.search(sent[last:m.start()]) or _PART.match(sent[m.end():m.end() + 25].lstrip("'’ liklükuğ")):
                continue
            v = float(m.group(1).replace(",", "."))
            if 3 <= v <= 50:
                out[before[-1]].add(v)
    return out


def agreed(articles: list) -> dict:
    """articles: [(kaynak, metin)]. Grup başına yalnız ≥2 kaynağın yazdığı TEK oran; çelişki varsa grup yok."""
    seen: dict = {"emekli": {}, "memur": {}}
    for source, text in articles:
        for group, values in rates_in(text).items():
            for v in values:
                seen[group].setdefault(v, set()).add(source)
    out = {}
    for group, votes in seen.items():
        firm = [v for v, sources in votes.items() if len(sources) >= 2]
        if len(firm) == 1:
            out[group] = firm[0]
    return out


def _money(v: float, decimals: int = 0) -> str:
    s = f"{v:,.{decimals}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".") + " TL"


def _pct(v: float) -> str:
    return "%" + f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def content(rates: dict, now_tr: datetime) -> dict | None:
    """SSK/Bağ-Kur oranı şart; memur oranı yoksa o sahne çıkmaz."""
    if "emekli" not in rates:
        return None
    month = MONTHS[0 if now_tr.month < 7 else 1]
    when = f"{month} {now_tr.year}"
    groups = [g for g in ("emekli", "memur") if g in rates]
    scenes = [{"kicker": "SANA NE KADAR?", "big": _pct(rates["emekli"]), "head": f"{when} zammı belli oldu",
               "rows": [(LABELS[g].replace(" ve memur emeklisi", "").replace(" emeklisi", ""), _pct(rates[g])) for g in groups]}]
    lines = []
    for g in groups:
        rows = [(_money(a), _money(a * (1 + rates[g] / 100))) for a in SAMPLES[g]]
        scenes.append({"kicker": "ESKİ → YENİ MAAŞ", "big": _pct(rates[g]), "head": LABELS[g], "rows": rows})
        lines.append(f"{LABELS[g]} ({_pct(rates[g])})\n" + "\n".join(f"• {a} → {b}" for a, b in rows))
    if now_tr.month < 7:
        rows = [("2026 net", _money(NET_2026, 2)), ("2027 net", _money(NET_2027, 2)),
                ("Aylık artış", "+" + _money(NET_2027 - NET_2026, 2))]
        scenes.append({"kicker": "ASGARİ ÜCRETLİ", "big": "%30", "head": "1 Ocak'tan geçerli net asgari ücret", "rows": rows})
        lines.append("Asgari ücret (net)\n" + "\n".join(f"• {a}: {b}" for a, b in rows))
    ratio = f"{1 + rates['emekli'] / 100:.4f}".replace(".", ",")
    scenes.append({"kicker": "KENDİ MAAŞIN İÇİN", "big": f"× {ratio}", "head": "Bugünkü maaşını bu sayıyla çarp",
                   "rows": [("Geçerli olduğu grup", "SSK, Bağ-Kur")]})
    caption = (f"Sana ne kadar? {when} emekli ve memur zammı hesabı\n\n" + "\n\n".join(lines) +
               "\n\nTaban (en düşük) aylık yasayla ayrıca belirlenir; kök aylığı tabanın altında olanlarda artış farklı "
               "olabilir.\n\nKaydet, maaşını hesaplayacak olana gönder.\n\n@manset.otesi\n#emekli #memur #maaşzammı #ekonomi")
    return {"scenes": scenes, "caption": caption, "outro": "Maaşını ilgilendiren her karar burada"}
