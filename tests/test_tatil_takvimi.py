""""2027 tatil takvimi" (ağ yok). Çalıştır: python3 tests/test_tatil_takvimi.py"""
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tatil_takvimi as t  # noqa: E402
import tema  # noqa: E402

assert t.due({}, datetime(2027, 1, 1, 12))
assert not t.due({}, datetime(2027, 1, 1, 3))
assert not t.due({}, datetime(2027, 1, 9, 12))
data = {}
t.mark_done(data, datetime(2027, 1, 1, 12))
assert not t.due(data, datetime(2027, 1, 2, 12))

# gün adları takvimle, bayram günleri tema.py (Diyanet) ile uyumlu
for (m, d), w in {(3, 9): 1, (4, 23): 4, (5, 1): 5, (5, 19): 2, (7, 15): 3, (8, 30): 0, (10, 29): 4}.items():
    assert date(2027, m, d).weekday() == w
src = Path(tema.__file__).read_text(encoding="utf-8")
assert "date(2027, 3, 9), dt.date(2027, 3, 11)" in src and "date(2027, 5, 16), dt.date(2027, 5, 19)" in src
assert t.CAPTION.count("#") <= 5
print("tatil takvimi testleri geçti")
