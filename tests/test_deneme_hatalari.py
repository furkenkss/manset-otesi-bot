"""23.12.2026 deneme turunda bulunan hatalar (ağ yok). Çalıştır: python3 tests/test_deneme_hatalari.py"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot  # noqa: E402
import serbest_foto  # noqa: E402
import site_artigi  # noqa: E402

assert bot.is_commentary_title("Resmi Gazete'de yayımlandı: Hazine ve Maliye Bakanlığı'nda 5 üst düzey atama")
assert bot.is_commentary_title("Bakan Kacır CNN TÜRK'te anlattı! Türkiye'nin yerli çipleri")
assert not bot.is_commentary_title("Konya'da 5 katlı bina çöktü")
assert bot.QUESTION_CLICKBAIT_RE.search("3. toplantı başladı: Milyonlarca çalışanın gözü çıkacak rakamda")
art = {"title": "Zelenskiy'den ateşkes açıklaması", "summary": "Rusya Devlet Başkanı Vladimir Putin ile görüşme."}
assert not serbest_foto.subjects(art), serbest_foto.subjects(art)
body = "Antrenman dar alanda oyun çalışmasıyla sona erdi. www.sozcu.com.tr internet sitesinde yayınlanan yazı ve haberler izinsiz kullanılamaz."
assert site_artigi.strip_site_header(body) == "Antrenman dar alanda oyun çalışmasıyla sona erdi."
print("OK")
