"""Piyasalar kartı: güncel veride dört satır; bayat veri, hafta sonu ve eksik veride kart yok."""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import piyasa  # noqa: E402

data = {"Update_Date": "2026-12-25 09:44:55", "USD": {"Selling": 51.6222, "Change": -0.06},
        "EUR": {"Selling": 55.2974, "Change": 0}, "GRA": {"Selling": 6032.22, "Change": -0.05},
        "XU100": {"Selling": 11094.44, "Change": 1.32}}
rows = piyasa.rows(data, datetime(2026, 12, 25, 9, 45))
assert rows == ["▼ Dolar: 51,62 TL (%0,06)", "• Euro: 55,30 TL (%0,00)", "▼ Gram altın: 6.032 TL (%0,05)",
                "▲ BIST 100 (son kapanış): 11.094 puan (%1,32)"], rows
assert "BIST 100:" in piyasa.rows(data, datetime(2026, 12, 25, 18, 0))[-1]
assert piyasa.rows(data, datetime(2026, 12, 26, 10, 0)) == []  # cumartesi
assert piyasa.rows(data, datetime(2026, 12, 28, 10, 0)) == []  # bayat veri
assert piyasa.rows({"Update_Date": "2026-12-25", "USD": data["USD"]}, datetime(2026, 12, 25, 11, 0)) == []
assert piyasa.rows({}, datetime(2026, 12, 25, 11, 0)) == []
print("OK")
