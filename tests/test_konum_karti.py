"""Fotoğraf yoksa kendi harita kartımız (ağ yok). Çalıştır: python3 tests/test_konum_karti.py"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot  # noqa: E402
import konum_karti as k  # noqa: E402
from PIL import Image  # noqa: E402

assert len(k.provinces()) == 81, len(k.provinces())
for title, summary, want in (
    ("Konya'da çöken binada can kaybı 3'e yükseldi", "", "Konya"),
    ("Çöken binada can kaybı arttı", "Konya'nın Karatay ilçesinde bir kısmı çöken binada arama sürüyor.", "Konya"),
    ("İstanbul’da okullar tatil edildi", "", "İstanbul"),
    ("Van'da çığ düştü", "", "Van"),
    ("Ordu sınırda alarma geçti", "Mehmet Aydın'ın açıklaması bekleniyor.", None),
    ("İstanbul ve Ankara'da okullar tatil", "", None),
    ("Asgari ücret belli oldu", "", None),
    ("Bina çöktü", "Konya'da bina çöktü. Adana'da da benzer olay yaşanmıştı.", None),
):
    assert k.find_province({"title": title, "summary": summary}) == want, title

os.chdir(tempfile.mkdtemp())
out = Path("bg.jpg")
bot.fetch_article_image = lambda a, o: False
art = {"title": "Konya'da çöken binada can kaybı 3'e yükseldi", "summary": "", "category": "GÜNDEM", "source": "NTV", "link": "l"}
assert bot.fetch_article_image_with_backup(art, out, [], allow_stock=False)
assert Image.open(out).size == (1080, 1350)
assert Image.open(k.variant_path(art, "reel")).size == (1080, 980)
assert Image.open(k.variant_path(art, "story")).size == (1080, 1920)
# İkinci denemede gerçek fotoğraf bulunursa harita onun yerine geçmez
bot.fetch_article_image = lambda a, o: True
assert bot.fetch_article_image_with_backup(art, out, [], allow_stock=False) and k.variant_path(art, "story") is None
bot.fetch_article_image = lambda a, o: False
# Dış haberde Türkiye haritası çizilmez
assert not bot.fetch_article_image_with_backup(dict(art, title="Kahire'de bina çöktü", category="DÜNYA"), out, [], allow_stock=False)
print("Harita kartı: tamam")
