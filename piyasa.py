"""Piyasalar açılış/kapanış kartının verisi (finans.truncgil.com, anahtarsız, dakikalık güncellenir).

furkan 25.12.2026 "aç": kart hiç çıkmamıştı, eski veri işlevi kartın aradığı anahtarları döndürmüyordu.
"""
import time
from datetime import datetime

URL = "https://finans.truncgil.com/v4/today.json"
# (kaynak anahtarı, karttaki ad, ondalık, birim)
ITEMS = (("USD", "Dolar", 2, "TL"), ("EUR", "Euro", 2, "TL"), ("GRA", "Gram altın", 0, "TL"), ("XU100", "BIST 100", 0, "puan"))


def fetch(requests_mod=None) -> dict:
    # 28.12.2026: yanıt yarım geldi; 30.12: beklemesiz 3 deneme de aynı anlık kesintiye denk geldi
    for wait in (0, 20, 60):
        time.sleep(wait)
        try:
            if requests_mod is None:
                import requests as requests_mod  # noqa: PLC0415
            r = requests_mod.get(URL, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200:
                return r.json()
        except Exception as exc:
            print(f"Piyasa verisi alınamadı: {str(exc)[:80]}")
    return {}


def _tr(value: float, digits: int) -> str:
    return f"{value:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def rows(data: dict, now_tr: datetime) -> list[str]:
    """Kart satırları. Hafta sonu / 1 Ocak (piyasa kapalı), bayat ya da eksik veride boş: tur normal habere kalır."""
    if now_tr.weekday() >= 5 or (now_tr.month, now_tr.day) == (1, 1):
        return []
    if not str(data.get("Update_Date", "")).startswith(now_tr.strftime("%Y-%m-%d")):
        return []
    out = []
    for key, label, digits, unit in ITEMS:
        try:
            value = float(data[key]["Selling"])
            change = float(data[key]["Change"])
        except (KeyError, TypeError, ValueError):
            continue
        if value <= 0:
            continue
        if key == "XU100" and now_tr.hour < 10:  # borsa henüz açılmadı: pazartesi "dün" pazar olurdu
            label = "BIST 100 (son kapanış)"
        arrow = "▲" if change > 0 else ("▼" if change < 0 else "•")
        out.append(f"{arrow} {label}: {_tr(value, digits)} {unit} (%{_tr(abs(change), 2)})")
    return out if len(out) >= 3 else []
