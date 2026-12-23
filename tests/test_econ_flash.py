"""Ekonomi son dakika hızlı yolu testleri (ağ yok). Çalıştır: python3 tests/test_econ_flash.py"""
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import econ_flash as ef  # noqa: E402

# --- Konu tespiti: yalnız kesinleşmiş haber, tahmin/talep/soru/yabancı ülke yok ---
YES = {
    "2027 asgari ücret belli oldu: Net 35.094,38 TL": "asgari",
    "Son dakika: Yeni asgari ücret açıklandı": "asgari",
    "Asgari ücret 35 bin 94 lira oldu": "asgari",
    "Bakan Işıkhan açıkladı: 2027 asgari ücret net 35 bin TL": "asgari",
    "Asgari ücrete yüzde 25 zam: net 35.094 TL": "asgari",
    "Merkez Bankası politika faizini yüzde 38'de sabit tuttu": "faiz",
    "TCMB faizi 150 baz puan indirdi": "faiz",
    "Aralık ayı enflasyon rakamları açıklandı: Yıllık yüzde 30,9": "enflasyon",
    "TÜİK açıkladı: Enflasyon yüzde 31,2 oldu": "enflasyon",
    "Emekli zammı belli oldu: SSK ve Bağ-Kur emeklisine yüzde 16,7 zam": "maas",
    "Memur maaş zammı kesinleşti: Yüzde 18,6": "maas",
}
NO = [
    "2027 asgari ücret belli oldu mu?",
    "Asgari ücret ne kadar olacak? TÜRK-İŞ 46 bin TL talep etti",
    "Asgari ücret toplantısı başladı",
    "İşveren tarafı 32 bin TL teklif etti, asgari ücret belli oldu sanıldı",
    "Fed faizi sabit tuttu",
    "ABD Merkez Bankası faizi indirdi",
    "Faiz kararı öncesi piyasalarda son durum",
    "Ekonomistlerden faiz kararı tahmini: TCMB indirecek mi",
    "ABD'de enflasyon yüzde 3 oldu",
    "Enflasyon beklenti anketi açıklandı",
    "İTO: İstanbul'da enflasyon yüzde 2 açıklandı",
    "Memur maaş zammı ne kadar olacak? Yüzde 18 tahmini",
    "Emekli zammı için yüzde 16 hesaplaması",
    "Galatasaray yeni transferini açıkladı",
    # 22.12.2026 canlı akıştan gerçek başlıklar
    "2026 ASGARİ ÜCRET NE ZAMAN AÇIKLANDI? 2026 Asgari Ücretin Açıklandığı Tarih...",
    "Yeni zamlı asgari ücret ne kadar oldu? 2027 asgari ücret açıklandı mı? İşte son dakika asgari ücret haberleri",
    "2027 asgari ücret için ilk kez net rakam verildi: Sinan Burhan kulis bilgisini paylaştı",
    "Asgari ücrete son 5 yılda ne kadar zam yapıldı? İşte 2027 için olası senaryolar",
    "Asgari ücrette 3. toplantı başladı",
    "Faizsiz evlilik kredisi desteği artıyor. Yeni tutarlar 1 Ocak'ta geçerli olacak",
    "Şimşek 'emekli maaşı' için niye bu kadar beklediklerini açıkladı",
]
for t, want in YES.items():
    assert ef.topic_of(t) == want, (t, ef.topic_of(t))
for t in NO:
    assert ef.topic_of(t) is None, (t, ef.topic_of(t))

# --- Net tutar ---
N = 28075.50
assert ef.net_amount("2027 asgari ücret belli oldu: Net 35.094,38 TL", "", N) == 35094.38
assert ef.net_amount("Asgari ücret 35 bin 94 lira oldu", "", N) == 35094
assert ef.net_amount("Asgari ücret belli oldu: brüt 41.287 TL", "Net 35.094,38 TL olarak belirlendi", N) == 35094.38
assert ef.net_amount("Yeni asgari ücret açıklandı", "Brüt 41.287 TL, net 35.094,38 TL oldu", N) == 35094.38
assert ef.net_amount("Asgari ücret belli oldu: brüt 41.287 TL", "", N) is None        # yalnız brüt
assert ef.net_amount("2026 asgari ücret net 28.075,50 TL oldu", "", N) is None         # eski yıl
assert ef.net_amount("Asgari ücret belli oldu: 35.094 TL ve 36.000 TL", "", N) is None  # belirsiz
assert ef.net_amount("Asgari ücret için son rakam açıklandı", "TÜRK-İŞ net 46 bin TL talep etti", N) is None
assert ef.net_amount("Asgari ücret açıklandı, açlık sınırı 39.507 TL", "", N) is None
assert ef.net_amount("Asgari ücret belli oldu", "İşveren tarafı net 33.000 TL teklif etmişti. Net 35.094,38 TL oldu.", N) == 35094.38
assert ef.fmt_amount(35094.38) == "35.094,38" and ef.fmt_amount(35000.0) == "35.000" and ef.fmt_amount(35094.4) == "35.094,40"
import asgari_ucret as au  # noqa: E402
assert au.parse_amount(ef.fmt_amount(35094.38)) == 35094.38 and au.parse_amount(ef.fmt_amount(35000.0)) == 35000
assert ef._read_const(ef.ROOT / "asgari_ucret.py", "NET_2026") == au.NET_2026
assert ef.rss_sources() and all(s["category"] in ("EKONOMİ", "GÜNDEM") for s in ef.rss_sources())

# --- Kaynak doğrulaması ---
now = time.time()


def it(src, tier, title, mins=5, summary=""):
    return {"source": src, "tier": tier, "title": title, "summary": summary, "pub_ts": now - mins * 60}


one = [it("AA", 1, "2027 asgari ücret belli oldu: Net 35.094,38 TL")]
assert ef.find_hits(one, now, N) == []  # tek kaynak yetmez
two_t2 = [it("Sözcü", 2, "Asgari ücret belli oldu: net 35.094,38 TL"), it("Sabah", 2, "Asgari ücret 35 bin 94 lira oldu")]
assert ef.find_hits(two_t2, now, N) == []  # 1. kademe yoksa yetmez
ok = [it("Sabah", 2, "Asgari ücret 35 bin 94 lira oldu"), it("NTV", 1, "2027 asgari ücret belli oldu: Net 35.094,38 TL")]
h = ef.find_hits(ok, now, N)
assert len(h) == 1 and h[0]["topic"] == "asgari" and h[0]["amount"] == 35094.38, h  # kuruşlu tutar seçilir
clash = ok + [it("TRT Haber", 1, "Asgari ücret belli oldu: net 36.500 TL"), it("Hürriyet", 2, "Asgari ücret net 36.500 TL oldu")]
assert [x for x in ef.find_hits(clash, now, N) if x["topic"] == "asgari"] == []  # iki farklı tutar: tetik yok
faiz = [it("AA", 1, "Merkez Bankası politika faizini yüzde 38'de sabit tuttu"),
        it("Bloomberg HT", 1, "TCMB faizi sabit tuttu"),
        it("Sözcü", 2, "Merkez Bankası faiz kararını açıkladı: Politika faizi yüzde 38")]
assert [x["topic"] for x in ef.find_hits(faiz, now, N)] == ["faiz"]
old = [dict(x, pub_ts=now - 5 * 3600) for x in faiz]
assert ef.find_hits(old, now, N) == []  # bayat haber
nodate = [dict(x, pub_ts=0.0) for x in faiz]
assert ef.find_hits(nodate, now, N) == []  # tarihsiz faiz haberi sayılmaz
cnn = [dict(faiz[0]), dict(faiz[2], source="CNN Türk", tier=1, pub_ts=now + 170 * 60)]
assert [x["topic"] for x in ef.find_hits(cnn, now, N)] == ["faiz"]  # CNN Türk'ün ileri görünen saati

# --- Dönem anahtarı ve tekrar kilidi ---
T = ef.TR_TZ
d = datetime(2026, 12, 22, 20, 0, tzinfo=T)
assert ef.period_key("asgari", d) == "asgari-2027"
assert ef.period_key("faiz", d) == "faiz-2026-12-22"
assert ef.period_key("enflasyon", datetime(2027, 1, 5, 10, 5, tzinfo=T)) == "enflasyon-2027-01"
assert ef.period_key("maas", datetime(2027, 1, 5, tzinfo=T)) == "maas-2027-1"
assert ef.period_key("maas", datetime(2027, 7, 3, tzinfo=T)) == "maas-2027-2"
assert ef.topic_from_key("faiz-2026-12-22") == "faiz" and ef.topic_from_key("x-1") is None
assert not ef.already_done({"asgari_ucret": {"toplanti": "2026-12-22T15:48:33+03:00"}}, "asgari", "asgari-2027", d)
assert ef.already_done({"asgari_ucret": {"sonuc": "2026-12-22T19:00:00+03:00"}}, "asgari", "asgari-2027", d)
assert not ef.already_done({"asgari_ucret": {"sonuc": "2025-12-20T19:00:00+03:00"}}, "asgari", "asgari-2027", d)
assert ef.already_done({"econ_flash": {"faiz-2026-12-22": "x"}}, "faiz", "faiz-2026-12-22", d)

# --- Bot tarafı: run_econ_flash ---
import bot  # noqa: E402

cands = [
    {"source": "AA", "tier": 1, "category": "EKONOMİ", "title": "Merkez Bankası politika faizini yüzde 38'de sabit tuttu",
     "summary": "TCMB PPK faizi sabit tuttu.", "link": "https://aa/x", "age_minutes": 8, "corroborations": 3, "trusted_corroborations": 2},
    {"source": "Sözcü", "tier": 2, "category": "EKONOMİ", "title": "Faiz kararı öncesi piyasalar",
     "summary": "", "link": "https://s/x", "age_minutes": 60, "corroborations": 3, "trusted_corroborations": 1},
]
calls = []
bot.DRY_RUN = False
bot.account_guard_gate = lambda *a: (True, 0)
bot.save_posted = lambda dd: None
bot.write_step_summary = lambda *a: None
bot.fetch_candidate_news = lambda urls: [dict(c) for c in cands]
bot.desk_review = lambda a: []
bot.apply_neutral_title = lambda a: None
bot.enrich_summary_from_url = lambda link, s, title="": s
bot.verify_news_relevance = lambda a: True
bot._publish_breaking_article = lambda art, major, data, now_tr, tk, ds, cands=None: calls.append((art["title"], major)) or True
os.environ["FLASH_TOPIC"] = "faiz-2026-12-22"
data = {"urls": [], "today_items": [], "daily_counts": {}}
assert bot.run_econ_flash(d, data, "x") is True
assert calls == [("Merkez Bankası politika faizini yüzde 38'de sabit tuttu", True)], calls
assert "faiz-2026-12-22" in data["econ_flash"]
assert bot.run_econ_flash(d, data, "x") is True and len(calls) == 1  # ikinci kez paylaşılmaz
os.environ["FLASH_TOPIC"] = "asgari-2027"
assert bot.run_econ_flash(d, {"urls": [], "today_items": [], "daily_counts": {}}, "x") is False  # asgari kendi yolundan
os.environ["FLASH_TOPIC"] = "enflasyon-2026-12"
assert bot.run_econ_flash(d, {"urls": [], "today_items": [], "daily_counts": {}}, "x") is False and len(calls) == 1
# tek kaynaklı haber paylaşılmaz
cands[0]["corroborations"] = 1
os.environ["FLASH_TOPIC"] = "faiz-2026-12-23"
assert bot.run_econ_flash(d, {"urls": [], "today_items": [], "daily_counts": {}}, "x") is False and len(calls) == 1
print("econ_flash testleri geçti")
