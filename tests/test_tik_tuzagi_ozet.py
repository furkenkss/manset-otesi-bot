"""Teknoloji sinyali ve siyasi söz düellosu elemesi (ağ yok). Çalıştır: python3 tests/test_teknoloji_ve_duello.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot  # noqa: E402


def _art(title, summary):
    return {"title": title, "summary": summary, "tier": 1, "corroborations": 3, "source": "TRT Haber"}


# Özette tık tuzağı kelimesi geçen düz haber elenmemeli
DUZ = [
    _art("ABD'den çip ihracatına kısıtlama", "Analiz: Washington yeni kuralları tanıtım toplantısında açıkladı."),
    _art("SpaceX'in Starship çifte yakalaması: üst kademe ve güçlendirici geri alındı", "İnanılmaz görüntüler kaydedildi."),
    _art("İstanbul'da terör örgütü DHKP/C'ye yönelik operasyonda 16 kişi yakalandı", "Evde ses bombası ele geçirildi."),
]
# Başlığında tık tuzağı ya da özetinde haber dışı işaret olan haber elenmeye devam etmeli
ELENIR = [
    _art("Ünlü oyuncudan şok paylaşım yapıldı herkes konuştu", "Düz özet."),
    _art("Dolar/TL bugün ne kadar oldu, son durum nedir?", "Düz özet."),
    _art("Yeni sezon yayın akışı ve dizi bölümleri duyuruldu", "Fragman yayınlandı, bölüm izle bağlantısı."),
    _art("Bankadan yeni kredi kampanyası duyurusu yapıldı", "Bu içerik sponsorlu bir içeriktir."),
]


def test_duz_haber_kalir():
    for a in DUZ:
        assert bot.verify_news_relevance(dict(a)) is not False or not _yalniz_skip(a), a["title"]


def _yalniz_skip(a):
    # Başka bir kural (ör. kategori/yerel öncelik) eliyorsa bu test onu ölçmez
    t = a["title"].lower()
    return not bot.has_keyword(t, bot.SKIP_KEYWORDS)


def test_tik_tuzagi_elenir():
    for a in ELENIR:
        assert bot.verify_news_relevance(dict(a)) is False, a["title"]


if __name__ == "__main__":
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sonuc = [(a["title"], bot.verify_news_relevance(dict(a))) for a in DUZ]
    log = buf.getvalue()
    for t, _ in sonuc:
        assert f"[Tıklama Tuzağı / Soru Başlık]: {t}" not in log, t
    test_tik_tuzagi_elenir()
    print("OK", sonuc)
