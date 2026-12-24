""""1 Ocak'ta neler değişiyor?" Reels'i (kullanıcı isteği 24.12.2026). Bir Reels turunun yerine, yalnız bir kez.

İçerik `assets/yeni_yil_2027.json`: elle doğrulanmış, resmen açıklanmış kalemler. Yeni karar çıkınca JSON güncellenir.
31.12 12:00'den önce çıkmaz (MTV/harç kararı yılın son günü yayımlanabiliyor), 01.01 15:00'ten sonra hiç çıkmaz.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

STATE_KEY = "yeni_yil"
DATA_FILE = Path(__file__).resolve().parent / "assets" / "yeni_yil_2027.json"
FIRST, LAST = datetime(2026, 12, 31, 12), datetime(2027, 1, 1, 15)
MIN_ITEMS = 3
MAX_TRIES = 3


def due(data: dict, now_tr: datetime) -> bool:
    st = data.get(STATE_KEY) or {}
    return FIRST <= now_tr.replace(tzinfo=None) <= LAST and not st.get("done") and int(st.get("tries", 0)) < MAX_TRIES


def load_items(path: Path = DATA_FILE) -> list:
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    return [it for it in items if it.get("kaynak") and it.get("big") and it.get("head")]


def content(path: Path = DATA_FILE) -> dict | None:
    items = load_items(path)
    if len(items) < MIN_ITEMS:
        return None
    scenes = [{"kicker": "1 OCAK 2027", "big": "NE DEĞİŞİYOR?", "head": "Yeni yılda cebini ilgilendiren resmî değişiklikler",
               "rows": [(it["kicker"], it["big"]) for it in items[:5]]}]
    scenes += [{"kicker": it["kicker"], "big": it["big"], "head": it["head"], "rows": [tuple(r) for r in it.get("rows", [])]}
               for it in items[:6]]
    lines = []
    for it in items:
        extra = ", ".join(f"{a}: {b}" for a, b in it.get("rows", []))
        lines.append(f"• {it['head']}: {it['big']}" + (f" ({extra})" if extra else ""))
    caption = ("1 Ocak 2027'de neler değişiyor?\n\n" + "\n".join(lines) +
               "\n\nYalnız resmen açıklanan kalemler yer alıyor.\n\n@manset.otesi\n#2027 #asgariücret #zam #ekonomi #gündem")
    return {"scenes": scenes, "caption": caption, "outro": "Yeni yılın zamları ve kararları burada"}


def note_try(data: dict) -> None:
    st = data.setdefault(STATE_KEY, {})
    st["tries"] = int(st.get("tries", 0)) + 1


def mark_done(data: dict, now_tr: datetime) -> None:
    data.setdefault(STATE_KEY, {})["done"] = now_tr.isoformat()
