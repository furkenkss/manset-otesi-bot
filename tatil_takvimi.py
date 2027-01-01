""""2027 tatil takvimi" Reels'i (furkan 01.01.2027). Bir Reels turunun yerine, yalnız bir kez.

Tarihler: 2429 sayılı Kanun (ulusal bayram ve tatiller) + Diyanet 2027 dini günler (tema.py ile aynı).
Sonradan açıklanacak idari izinler bilinmediği için yazılmaz. 8 Ocak'tan sonra hiç çıkmaz.
"""
from __future__ import annotations

from datetime import datetime

STATE_KEY = "tatil_takvimi"
FIRST, LAST = datetime(2027, 1, 1, 9), datetime(2027, 1, 8, 23)
MAX_TRIES = 3

SCENES = [
    {"kicker": "2027", "big": "TATİL TAKVİMİ", "head": "İzin planı yapmadan önce kaydet",
     "rows": [("Ramazan Bayramı", "9-11 Mart"), ("Kurban Bayramı", "16-19 Mayıs"),
              ("23 Nisan", "Cuma"), ("29 Ekim", "Cuma")]},
    {"kicker": "RAMAZAN BAYRAMI", "big": "9-11 MART", "head": "Salı, Çarşamba, Perşembe",
     "rows": [("Arife (yarım gün)", "8 Mart Pzt"), ("İzin al", "8 ve 12 Mart"), ("Toplam tatil", "9 gün")]},
    {"kicker": "KURBAN BAYRAMI", "big": "16-19 MAYIS", "head": "Pazar gününden Çarşambaya",
     "rows": [("Arife", "15 Mayıs Cmt"), ("İzin al", "20-21 Mayıs"), ("Toplam tatil", "9 gün")]},
    {"kicker": "UZUN HAFTA SONU", "big": "3 GÜN", "head": "Hafta sonuyla birleşen tatiller",
     "rows": [("23 Nisan", "23-25 Nisan"), ("30 Ağustos", "28-30 Ağustos"), ("29 Ekim", "29-31 Ekim")]},
    {"kicker": "1 GÜN İZİNLE", "big": "4 GÜN", "head": "15 Temmuz Perşembeye geliyor",
     "rows": [("İzin al", "16 Temmuz"), ("Tatil", "15-18 Temmuz")]},
]

CAPTION = (
    "2027 resmi tatil takvimi. İzin planı için kaydet.\n\n"
    "• Ramazan Bayramı: 9-11 Mart (arife 8 Mart yarım gün)\n"
    "• 23 Nisan: Cuma\n"
    "• 1 Mayıs: Cumartesi\n"
    "• Kurban Bayramı: 16-19 Mayıs (arife 15 Mayıs Cumartesi)\n"
    "• 19 Mayıs: Çarşamba (bayramın 4. günü)\n"
    "• 15 Temmuz: Perşembe\n"
    "• 30 Ağustos: Pazartesi\n"
    "• 29 Ekim: Cuma (28 Ekim öğleden sonra tatil)\n\n"
    "9 günlük tatil için: 8 ve 12 Mart ya da 20 ve 21 Mayıs izni.\n"
    "Hesap, hafta sonu tatili olanlara göredir.\n\n"
    "@manset.otesi\n#2027 #resmitatil #bayramtatili #tatiltakvimi #gündem"
)


def due(data: dict, now_tr: datetime) -> bool:
    st = data.get(STATE_KEY) or {}
    now = now_tr.replace(tzinfo=None)
    return (FIRST <= now <= LAST and 9 <= now.hour <= 23 and not st.get("done")
            and int(st.get("tries", 0)) < MAX_TRIES)


def content() -> dict:
    return {"scenes": SCENES, "caption": CAPTION, "outro": "Tatil ve izin haberleri burada"}


def note_try(data: dict) -> None:
    st = data.setdefault(STATE_KEY, {})
    st["tries"] = int(st.get("tries", 0)) + 1


def mark_done(data: dict, now_tr: datetime) -> None:
    data.setdefault(STATE_KEY, {})["done"] = now_tr.isoformat()
