"""İlginç haber masası (odd_news) testleri (ağ yok). Çalıştır: python3 tests/test_ilginc_haber.py"""
import os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot, local_focus as L, odd_news as O  # noqa: E402

SUM = "Uzun ve düzgün bir haber özeti metni burada yer alıyor ve okuyucuya olayın ayrıntısını veriyor."


def art(title, cat="GÜNDEM", source="NTV", tier=1, corr=2):
    return {"title": title, "summary": SUM, "category": cat, "source": source, "tier": tier, "rank": 0,
            "pub_ts": time.time() - 600, "age_minutes": 10, "corroborations": corr, "trusted_corroborations": 1,
            "link": "https://x/" + str(abs(hash(title))), "kw": bot.extract_keywords(title)}


def test_is_odd():
    yes = [
        "Japonya'da 105 yaşındaki kadın Guinness rekoru kırdı",
        "Mısır'da 3 bin yıllık firavun mezarı keşfedildi",
        "Pasifik'te 70 yıldır görülmeyen balina türü yeniden görüldü",
        "Dünyanın en küçük kedisi Konya'da ilgi odağı oldu",
        "Bilim insanları kara delikte alışılmadık bir sinyal tespit etti",
        "Antik kentte yapılan kazıda 2 bin yıllık mozaik bulundu",
    ]
    no = [
        "Merkez Bankası faiz kararını açıkladı",
        "Görenler inanamadı! Bakın ne çıktı",                        # bilgi saklayan tık tuzağı
        "Dünyanın en yaşlı adamı hayatını kaybetti",                  # ölüm
        "Ünlü oyuncu rekor kıran dizisinin finalini anlattı",         # magazin
        "Bu burç için rekor kazanç dönemi başlıyor",                  # burç
        "Rekor kıran mucize çay: yağ yakıyor",                         # sağlık mucizesi
        "Bilim insanları neyi keşfetti?",                              # soru başlık
        "Kazada 3 kişi öldü, ilginç detay ortaya çıktı",               # trajedi
    ]
    for t in yes:
        assert O.is_odd(t), t
    for t in no:
        assert not O.is_odd(t), t


def test_refine_category():
    t = "Mısır'da 3 bin yıllık firavun mezarı keşfedildi"
    assert O.refine_category("DÜNYA", t) == "İLGİNÇ"
    assert O.refine_category("GÜNDEM", t) == "İLGİNÇ"
    assert O.refine_category("EKONOMİ", t) == "EKONOMİ"
    assert O.refine_category("TEKNOLOJİ", t) == "TEKNOLOJİ"
    assert O.refine_category("GÜNDEM", "Meclis yeni yasayı kabul etti") == "GÜNDEM"


def test_local_focus_exempt():
    odd = art("Japonya'da 105 yaşındaki kadın Guinness rekoru kırdı", cat="İLGİNÇ")
    world = art("Japonya'da hükümet istifa etti", cat="DÜNYA")
    assert L.score_adjust(odd) == 0
    assert L.score_adjust(world) < 0
    local = art("İstanbul'da metro hattı açıldı")
    pool = L.prefer_local([world, odd, local], 0)
    assert odd in pool and local in pool and world not in pool
    day = "2026-12-21"
    assert L.count_world_today([dict(odd, d=day), dict(world, d=day)], day) == 1


def test_quota_and_pick():
    odd = art("Mısır'da 3 bin yıllık firavun mezarı keşfedildi", cat="İLGİNÇ", source="TRT Haber")
    gnd = art("İstanbul'da metro hattı açıldı", source="NTV")
    # Öğleden önce kota devrede değil: sıradaki haber seçilir
    assert bot.pick_next_article([gnd, odd], "", "", [], tech_today=5, hour=10, odd_today=0) is gnd
    # 13:00 sonrası bugün ilginç yoksa öne alınır
    assert bot.pick_next_article([gnd, odd], "", "", [], tech_today=5, hour=14, odd_today=0) is odd
    # Bugün zaten 1 ilginç varsa zorlanmaz
    assert bot.pick_next_article([gnd, odd], "", "", [], tech_today=5, hour=14, odd_today=1) is gnd
    # Teknoloji kotası önceliklidir
    tech = art("Yeni yerli işlemci tanıtıldı", cat="TEKNOLOJİ", source="Webrazzi")
    assert bot.pick_next_article([gnd, odd, tech], "", "", [], tech_today=0, hour=14, odd_today=0) is tech
    day = "2026-12-21"
    assert O.count_odd_today([{"category": "İLGİNÇ", "d": day}, {"category": "GÜNDEM", "d": day},
                              {"category": "İLGİNÇ", "d": "2026-12-20"}], day) == 1


def test_tier2_single_source():
    odd2 = art("Mısır'da 3 bin yıllık firavun mezarı keşfedildi", cat="İLGİNÇ", source="Milliyet", tier=2, corr=1)
    gnd2 = art("Belediye yeni otopark projesini anlattı", source="Milliyet", tier=2, corr=1)
    assert bot.verify_news_relevance(odd2)
    assert not bot.verify_news_relevance(gnd2)


def test_constants():
    for d in (bot.CATEGORY_ACCENT_COLORS, bot.CATEGORY_QUESTIONS, bot.CATEGORY_HASHTAGS, bot.CATEGORY_PIXABAY_QUERIES):
        assert "İLGİNÇ" in d
    odd_srcs = [s for s in bot.RSS_SOURCES if s.get("odd_only")]
    assert odd_srcs and all(s["category"] == "İLGİNÇ" for s in odd_srcs)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("OK", name)
