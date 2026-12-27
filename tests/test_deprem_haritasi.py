"""Deprem haritası yalnız depremin kendisini bildiren haberde (ağ yok). Çalıştır: python3 tests/test_deprem_haritasi.py"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import quake_map as q  # noqa: E402

for title, want in (
    ("Van'da 5.4 büyüklüğünde deprem", True),
    ("Van beşik gibi sallandı", True),
    ("AFAD duyurdu: Van'da 5,4'lük sarsıntı", True),
    ("Van Muradiye'de okullara deprem tatili: Eğitime 4 gün ara verildi", False),
    ("Van depremi sonrası bölgeye yardım gönderildi", False),
    ("Bakan depremden etkilenen ilçeyi ziyaret etti", False),
    ("Van'da hasar tespit çalışmaları sürüyor: Deprem 40 evi etkiledi", False),
    ("Muradiye'de okullar 4 gün kapalı", False),
):
    assert q.reports_quake_itself(title) is want, title

os.chdir(tempfile.mkdtemp())
q.find_quake_event = lambda *a, **k: {"lat": 38.99, "lon": 43.76, "mag": 5.4, "depth": 7, "place": "Muradiye (Van)",
                                      "ts": None, "src": "AFAD"}
summary = "Van'da 5.4 büyüklüğünde deprem meydana geldi."
assert not q.quake_map_for_article({"title": "Van'da okullara deprem tatili", "summary": summary}, Path("a.jpg"))
assert q.quake_map_for_article({"title": "Van'da 5.4 büyüklüğünde deprem", "summary": summary}, Path("a.jpg"))
print("OK")
