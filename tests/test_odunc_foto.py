"""Kişi haberinde başka kaynağın fotoğrafı (ağ yok). Çalıştır: python tests/test_odunc_foto.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import serbest_foto  # noqa: E402

baska = [{"image_url": "https://x.com/537jpg-jaAT0ym.jpg"}, {"image_url": "https://x.com/akin-gurlek.jpg?w=1"}]
kisili = {"title": "Adalet Bakanı Akın Gürlek açıklama yaptı", "summary": ""}
assert serbest_foto.borrowable(kisili, baska) == baska[1:]
kisisiz = {"title": "İstanbul'da sağanak bekleniyor", "summary": "Meteoroloji uyardı."}
assert serbest_foto.borrowable(kisisiz, baska) == baska
print("test_odunc_foto: tamam")
