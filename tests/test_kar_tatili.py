"""Kar tatili Reels'i testleri (ağ yok). Çalıştır: python3 tests/test_kar_tatili.py"""
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
import kar_tatili as kt  # noqa: E402

NOW = datetime(2026, 12, 30, 19, 0, tzinfo=kt.TR_TZ)  # Çarşamba akşamı


def it(title, summary="", source="Anadolu Ajansı", tier=1, age_h=0.2):
    return {"title": title, "summary": summary, "source": source, "tier": tier, "pub_ts": NOW.timestamp() - age_h * 3600}


def iller(items):
    return {(t["il"], t["gun"]): t["ilceler"] for t in kt.confirmed(items, NOW)}


Y = "2026-12-31"

# Kesin açıklama: resmî makam, 1. kademe
a = it("Bolu'da okullar yarın tatil edildi", "Bolu Valiliği, yoğun kar yağışı nedeniyle eğitime 1 gün ara verildiğini açıkladı.")
assert iller([a]) == {("Bolu", Y): []}
assert kt.confirmed([a], NOW)[0]["makam"] == "Bolu Valiliği"
# Açık tarih + gün adı; il listesi; ilçeler
b = it("Kar tatili: Düzce ve Karabük'te eğitime ara verildi",
       "Valiliklerden yapılan açıklamaya göre 31 Aralık Perşembe günü okullarda eğitime ara verildi.")
assert set(iller([b])) == {("Düzce", Y), ("Karabük", Y)}
c = it("Erzurum'da kar nedeniyle eğitime ara",
       "Erzurum'un Hınıs, Karayazı ve Tekman ilçelerinde yarın taşıma ve kar sorunu nedeniyle okullar tatil edildi. Kaymakamlık açıkladı.")
assert iller([c]) == {("Erzurum", Y): ["Hınıs", "Karayazı", "Tekman"]}, iller([c])
# Resmî makam yoksa 2 kaynak
d1 = it("Sivas'ta yarın okullar tatil edildi", "Kar yağışı etkili oldu.")
d2 = it("Sivas'ta kar tatili: Yarın okullar tatil edildi", "", source="NTV")
assert not iller([d1]) and iller([d1, d2]) == {("Sivas", Y): []}
assert not iller([d1, dict(d1)])  # aynı kaynak iki kez sayılmaz
assert not iller([dict(a, tier=2)])  # tek 2. kademe kaynak yetmez

# Yanlış pozitifler: hiçbiri paylaşılmaz
OFF = "Valilik kar yağışı nedeniyle"
bad = [
    it("Bolu'da yarın okullar tatil mi?", "Bolu Valiliği kar yağışı sonrası açıklama yaptı, okullar tatil edildi."),
    it("Bolu'da yarın okullar tatil mi olacak", "Kar yağışı etkili. Valilik açıklaması bekleniyor."),
    it("Bolu'da yoğun kar yağışı bekleniyor", "Bolu Valiliği uyardı. Yarın okullar tatil edilebilir."),
    it("Meteorolojiden Bolu için kar uyarısı", "Yarın kuvvetli kar bekleniyor; gözler Valiliğin tatil kararında."),
    it("Bolu'da okullar tatil edildi", "Geçen yıl bugün Bolu Valiliği kar nedeniyle yarın eğitime ara verildiğini duyurmuştu."),
    it("Bolu'da okullar tatil edildi", f"{OFF} 31 Aralık 2025 Çarşamba günü eğitime ara verildi."),
    it("Bolu'da okullar tatil edildi", f"{OFF} 31 Aralık Çarşamba günü okullarda eğitime ara verildi."),  # geçen yılın günü
    it("Bolu'da okullar tatil edildi", f"{OFF} 29 Aralık günü okullarda eğitime ara verildi."),  # geçmiş gün
    it("Bolu'da okullar tatil edildi", f"{OFF} dün okullarda eğitime ara verildi."),
    it("Bolu'da okullar tatil edildi", f"{OFF} okullarda eğitime ara verildi."),  # gün yok
    it("Okullar yarın tatil edildi", f"{OFF} yarın eğitime ara verildi."),  # il yok
    it("Van'da okullara deprem tatili", "Van Valiliği yarın okullarda eğitime ara verildiğini açıkladı. Kar da yağıyor."),
    it("Bolu'da okullar tatil edilmedi", "Bolu Valiliği: yarın kar tatili yok, eğitime ara verildi haberleri asılsız."),
    it("Bolu'da yarın taşımalı eğitime ara verildi", "Bolu Valiliği kar nedeniyle yarın taşımalı eğitime ara verildiğini açıkladı."),
    it("Bolu'da yarın okullar tatil edildi", "Bolu Valiliği kar nedeniyle yarın yalnızca köy okullarında eğitime ara verildiğini açıkladı."),
    it("Bolu'da yarın okullar tatil edildi", "Bolu Valiliği kar nedeniyle yarın anaokulu ve ilkokullarda eğitime ara verildiğini açıkladı."),
    it("Bolu'da yarın bazı ilçelerde okullar tatil edildi", "Bolu Valiliği kar nedeniyle 3 ilçede yarın eğitime ara verildiğini açıkladı."),
    it("Bolu'da yarın okullar tatil edildi", "Kar nedeniyle Bolu Valiliği açıkladı.", age_h=30),  # eski haber
    it("Bolu ve Düzce'de yarın okullar tatil edildi",
       "Kar nedeniyle yarın Bolu'da il genelinde, Düzce'nin Yığılca ilçesinde eğitime ara verildiğini valilikler açıkladı."),
    it("Bolu'da yarın okullar tatil edildi", "Kar nedeniyle yarın Mengen'de eğitime ara verildiği açıklandı, Kaymakamlık duyurdu."),
    it("Bolu'da kar nedeniyle seferlere ara verildi", "Bolu Valiliği yarın uçuşlara ara verildiğini açıkladı."),
]
for x in bad:
    assert not kt.confirmed([x, dict(x, source="NTV")], NOW), (x["title"], x["summary"], kt.parse(x))
# Bugünün tatili akşam paylaşılmaz, sabah paylaşılır
t = it("Bolu'da bugün okullar tatil edildi", "Bolu Valiliği kar nedeniyle bugün eğitime ara verildiğini açıkladı.")
assert not kt.confirmed([t], NOW)
assert kt.confirmed([dict(t, pub_ts=NOW.replace(hour=6).timestamp())], NOW.replace(hour=7))

# Aynı il+gün ikinci kez çıkmaz; yeni il güncelleme olur; günlük ve aralık sınırı
data: dict = {}
todo = kt.pending([a], data, NOW)
assert not kt.limit_reason(data, todo, NOW)
kt.mark_done(data, todo, NOW)
assert not kt.pending([a], data, NOW)
assert [x["il"] for x in kt.pending([a, b], data, NOW)] == ["Düzce", "Karabük"]
assert kt.limit_reason(data, kt.pending([a, b], data, NOW), NOW)  # 30 dk dolmadı
data["kar_tatili"]["son"] = 0
assert not kt.limit_reason(data, kt.pending([b], data, NOW), NOW)
data["kar_tatili"]["video"] = {"2026-12-30": kt.MAX_DAILY}
assert kt.limit_reason(data, kt.pending([b], data, NOW), NOW)

# Normal akış: kesin açıklama ve paylaşılan ilin tatil haberi atlanır; diğer haberler geçer
ts = NOW.timestamp()
assert kt.blocks_normal_flow(a["title"], a["summary"], ts, {})
assert kt.blocks_normal_flow("Bolu'da kar tatili öğrencileri sevindirdi", "Okullarda tatil sonrası çocuklar kar topu oynadı.", ts, data)
assert not kt.blocks_normal_flow("Sinop'ta kar tatili öğrencileri sevindirdi", "Okullarda tatil sürüyor.", ts, data)
assert not kt.blocks_normal_flow("Bolu'da kar yağışı ulaşımı aksattı", "Sürücüler zor anlar yaşadı.", ts, data)
assert not kt.blocks_normal_flow("Yarıyıl tatili ne zaman başlayacak", "Okullar ocakta tatile giriyor.", ts, data)

# İçerik: iki il + ilçe, güncelleme etiketi, kaynak, açıklamada tüm iller
many = [it(f"{p}'da okullar yarın tatil edildi", f"{p} Valiliği kar nedeniyle yarın eğitime ara verildiğini açıkladı.")
        for p in ("Bolu", "Karabük", "Kastamonu", "Sivas", "Tokat")] + [c]
todo = kt.confirmed(many, NOW)
con = kt.content(todo, False)
assert len(con["scenes"]) == 2 and all(len(s["rows"]) <= kt.ROWS_PER_PAGE for s in con["scenes"])
for p in ("Bolu", "Karabük", "Kastamonu", "Sivas", "Tokat", "Erzurum", "Hınıs", "Karayazı", "Tekman"):
    assert p in con["caption"] and any(p in str(s["rows"]) for s in con["scenes"]), p
assert "31 Aralık Perşembe" in con["caption"] and con["scenes"][0]["source"].startswith("Kaynak:")
assert "YENİ" in kt.content(todo, True)["scenes"][0]["kicker"]
# 81 il: sayfa sınırı; sığmayan kaybolmaz, sonraki videoya kalır
full = [{"il": p, "gun": Y, "ilceler": [], "tam": False, "yarim": False, "kar": True, "makam": f"{p} Valiliği",
         "sources": ["AA"]} for p in kt.PROVINCES]
con = kt.content(full, False)
assert len(con["scenes"]) == kt.MAX_PAGES and len(con["iller"]) == kt.MAX_PAGES * kt.ROWS_PER_PAGE
assert len(con["caption"]) < 2100
assert len(kt.PROVINCES) == len(set(kt.PROVINCES)) == 81

import konum_karti  # noqa: E402
assert set(konum_karti.provinces()) <= set(kt.PROVINCES), set(konum_karti.provinces()) - set(kt.PROVINCES)

# Tarayıcı: deneme modunda tetiklemeden söyler; yeni il yoksa hiçbir şey yapmaz
kt.datetime = type("D", (datetime,), {"now": classmethod(lambda cls, tz=None: NOW)})
kt.time.time = lambda: NOW.timestamp()
assert kt.scan([a], {}, dry=True) is True
assert kt.scan([bad[0]], {}, dry=True) is False
print("kar_tatili testleri geçti")
