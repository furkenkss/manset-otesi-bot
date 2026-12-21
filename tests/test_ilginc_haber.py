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
        "2 bin 400 yıllık antik kentte tarihi mezarlar çöple doldu",
        "Bodrum'da asırlık zeytin ağacı koruma altına alındı",
        "Jüpiter'in uydusu Europa'da gizemli buz yapıları keşfedildi",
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
        # 21.12.2026 deneme turunda yaşam akışından yanlışlıkla İLGİNÇ gelenler
        "Meteorolojiden altı şehir için sarı kodlu uyarı: Yarın sabah",
        "Meteoroloji'den o il için 'kuvvetli yağış' uyarısı",
        "Evinde günde 30 ekmek üreterek başladı. İşleri büyüttü şimdi",
        "Kalitesi ve lezzetiyle ilgi görüyor. Ata tohumunda ürettiler",
        # ekonomi/siyaset rekoru, isim, enerji
        "Dolar rekor kırdı, piyasalar tedirgin",
        "İhracatta tarihte ilk kez 300 milyar dolar aşıldı",
        "Yunus Emre Enstitüsü yeni şube açtı",
        "Fosil yakıt kullanımı yüzde 5 azaldı",
        "Yarım asırlık baba yadigarı değirmende üretiyor",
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
    # yaşam/bilim akışı (İLGİNÇ) ama içerik ilginç değil: kategori kazanılmaz
    assert O.refine_category("İLGİNÇ", "Meteorolojiden altı şehir için sarı kodlu uyarı") == "GÜNDEM"
    assert O.refine_category("İLGİNÇ", t) == "İLGİNÇ"
    assert O.is_odd("Perseid meteor yağmuru bu gece izlenebilecek")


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


def test_odd_only_feed_filters():
    """Yaşam akışından (odd_only) yalnız ilginç haber aday olur; hava uyarısı/esnaf haberi atlanır."""
    entries = [
        {"link": "https://x/1", "title": "Meteorolojiden altı şehir için sarı kodlu uyarı: Yarın sabah", "summary": SUM},
        {"link": "https://x/2", "title": "Evinde günde 30 ekmek üreterek başladı. İşleri büyüttü şimdi", "summary": SUM},
        {"link": "https://x/3", "title": "Mısır'da 3 bin yıllık firavun mezarı keşfedildi", "summary": SUM},
    ]
    pt = time.localtime(time.time() - 1800)
    for e in entries:
        e["published_parsed"] = pt

    class _Feed:
        def __init__(self, es):
            self.entries = es

    saved = (bot.RSS_SOURCES, bot.feedparser.parse, bot.fetch_live_market_snapshot)
    try:
        bot.RSS_SOURCES = [{"source": "NTV", "category": "İLGİNÇ", "url": "u", "tier": 1, "odd_only": True}]
        bot.feedparser.parse = lambda url: _Feed(entries)
        bot.fetch_live_market_snapshot = lambda: {}
        out = bot.fetch_candidate_news(set())
    finally:
        bot.RSS_SOURCES, bot.feedparser.parse, bot.fetch_live_market_snapshot = saved
    titles = [a["title"] for a in out]
    assert titles == ["Mısır'da 3 bin yıllık firavun mezarı keşfedildi"], titles
    assert out[0]["category"] == "İLGİNÇ"


def test_research_assistant_tier2_odd():
    """2. kademe tek kaynaklı ilginç haber araştırma asistanında da elenmez (21.12.2026 örnek turunda eleniyordu)."""
    odd = art("Dünyanın en iyi 10 hamur işi arasında 4 Türk lezzeti var", cat="İLGİNÇ", source="Hürriyet", tier=2, corr=1)
    plain = art("Belediye yeni otopark projesini tanıttı", source="Hürriyet", tier=2, corr=1)
    assert bot.research_assistant_verify_and_enrich(odd, [odd, plain])[0]
    assert not bot.research_assistant_verify_and_enrich(plain, [odd, plain])[0]


def test_enrich_summary_skips_script():
    """Haber sayfasındaki JavaScript özet olarak alınmaz (NTV, 21.12.2026 örnek turu)."""
    real = "Muğla'daki 2 bin 400 yıllık antik kentte tarihi mezarların çöple dolduğu görüldü. Bölge halkı yetkililerden temizlik istedi."
    html = ("<html><body><p><script>function safeURL(raw){ if(typeof raw!==\"string\"||!raw)return \"about:blank\"; "
            "var a=d.createElement(\"a\"); return a.protocol+\"//\"+a.host; }</script></p>"
            "<p>if(/[a-f0-9]{16,}/i.test(s)||s.length>40)s=\"[redacted]\"; out.push(s); } return out.join(\"/\"); }</p>"
            f"<p>{real}</p></body></html>")

    class _R:
        status_code = 200
        text = html

    saved = bot.requests.get
    try:
        bot.requests.get = lambda *a, **k: _R()
        out = bot.enrich_summary_from_url("https://x/antik", "Kısa özet")
    finally:
        bot.requests.get = saved
    assert out == real, out
    assert not bot._looks_like_code(real)


def test_page_junk_falls_back_to_rss_summary():
    """Sayfadan menü artığı gelirse RSS özeti kullanılır (NTV, 21.12.2026 örnek turu)."""
    rss = ("Antalya'da UNESCO Dünya Mirası Geçici Listesi'nde yer alan Simena Antik Kenti'nde, Likya uygarlığından "
           "kalan tarihi mezarlar ziyaretçilerin bıraktığı çöplerle doldu.")
    junk = "Canlı İzle Son Dakika NTV Arama Aç Menüyü Aç Gündem Türkiye NTV Para Dünya Yaşam Spor&Skor Teknoloji Otomobil Eğitim"
    a = art("2 bin 400 yıllık antik kentte tarihi mezarlar çöple doldu", cat="İLGİNÇ")
    a["summary"] = rss
    saved = bot.enrich_summary_from_url
    try:
        bot.enrich_summary_from_url = lambda link, cur, *x, **k: junk
        if not bot.fit_clean_summary(junk, max_chars=180, wrap_width=38, max_lines=5):
            got = bot.pick_verified_article([a], "", "", [], [], {}, tech_today=5, hour=15)
            assert got is not None and got["summary"] == rss
    finally:
        bot.enrich_summary_from_url = saved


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
