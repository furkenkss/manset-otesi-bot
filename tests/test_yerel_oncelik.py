"""Yerel haber önceliği testleri (ağ yok). Çalıştır: python3 tests/test_yerel_oncelik.py"""
import os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot, local_focus as L  # noqa: E402


def art(title, cat="GÜNDEM", source="NTV", summary="Uzun ve düzgün bir haber özeti metni burada yer alıyor ve devam ediyor."):
    return {"title": title, "summary": summary, "category": cat, "source": source, "tier": 1, "rank": 0,
            "pub_ts": time.time() - 600, "age_minutes": 10, "corroborations": 2, "trusted_corroborations": 2,
            "link": "https://x/" + str(abs(hash(title))), "kw": bot.extract_keywords(title)}


def test_classify():
    cases = {
        "Rusya'da askeri hastanede yangın! 7 asker hayatını kaybetti": "world",
        "İran'dan ABD'ye uyarı: Çocuklarınızın hayatı tehlikeye girer": "world",
        "İsrail ordusu Gazze'ye saldırdı": "world",
        "ABD Dışişleri Bakanı açıklama yaptı": "world",
        "Rusya İçişleri Bakanlığı açıklama yaptı": "world",
        "İstanbul'da 2 polis görevden uzaklaştırıldı": "local",
        "Erdoğan Putin ile telefonda görüştü": "local",
        "Ordu'da sel felaketi": "local",
        "İçişleri Bakanlığından deprem bölgesi açıklaması": "local",
        "Asgari ücret 2027 için ilk toplantı yapıldı": "local",
        "Abdullah adlı vatandaş ödül aldı": "local",
        "Mısır fiyatları tarlada yükseldi": "neutral",
        "Merzifon'da trafik düzenlemesi": "neutral",
    }
    for t, want in cases.items():
        got = L.classify({"title": t, "category": "GÜNDEM"})
        assert got == want, (t, got, want)
    assert L.classify({"title": "Yeni bir gelişme yaşandı", "category": "DÜNYA"}) == "world"


def test_score_and_pick():
    now = time.time()
    w = art("Fransa'da Sarı Yelekliler yeniden sokaklarda: 370 gözaltı", "DÜNYA")
    l = art("Ankara'da belediye otobüs seferlerini artırdı", "GÜNDEM", source="TRT Haber")
    assert bot.score_article(l, now) > bot.score_article(w, now)
    # Dış haber puanı yüksek olsa bile yerel aday varken seçilmez
    w["score"], l["score"] = 999, 1
    pool = L.prefer_local([w, l], 0)
    assert pool == [l]
    # Yerel aday yoksa yayın kaçmasın: dış haber kalır
    assert L.prefer_local([w], 5) == [w]
    # Büyük olay muaf
    w2 = dict(w, desk_major_event="deprem 7.4")
    assert L.prefer_local([w2, l], 0) == [w2, l]


def test_breaking_world_only_major():
    w = art("Son dakika: Fransa'da hükümet düştü", "DÜNYA")
    bk = getattr(bot, "BREAKING_KEYWORDS", [])
    if not any(k in w["title"].lower() for k in bk):
        return
    c, major = bot.pick_breaking_article([w], max_age_minutes=60)
    assert c is None or major, "dış haber normal son dakika olmamalı"


def test_count_world_today():
    items = [{"title": "Trump yeni gümrük vergisi açıkladı", "category": "EKONOMİ", "d": "2026-12-21"},
             {"title": "İzmir'de su kesintisi", "category": "GÜNDEM", "d": "2026-12-21"},
             {"title": "Putin açıklama yaptı", "category": "DÜNYA", "d": "2026-12-20"}]
    assert L.count_world_today(items, "2026-12-21") == 1


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f(); print("OK", n)
