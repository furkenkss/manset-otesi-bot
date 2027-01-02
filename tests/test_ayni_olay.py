"""Aynı olay kuralı (ağ yok). Çalıştır: python tests/test_ayni_olay.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ayni_olay as A  # noqa: E402
import bot  # noqa: E402

GEMI = {"title": "ABD ordusu, İran'a karşı abluka dahil görevlerde 20'den fazla gemisinin olduğunu açıkladı",
        "sum": "ABD Merkez Kuvvetler Komutanlığı, Orta Doğu'daki füze savunması dahil görevlerde 20'den fazla gemi olduğunu duyurdu."}
IMHA = {"title": "İran Devrim Muhafızları Ordusu: İsrail Savaş Bakanlığı imha edildi",
        "sum": "İran, balistik füzeler ve İHA'larla İsrail'deki hava üslerine saldırılar düzenlediğini açıkladı."}
MOTORIN = {"title": "Motorine 1 lira 60 kuruş indirim, benzine 10 kuruş zam yapıldı", "sum": "2 Ocak 2027 günü İstanbul'da motorinin litre fiyatı düştü."}
ENF = {"title": "Aralık 2026 enflasyon rakamları 4 Ocak Pazartesi günü saat 10.00'da açıklanacak",
       "sum": "Devlet memurları, sözleşmeliler ve memur emeklileri, maaş artışını belirleyecek olan aralık ayı enflasyon verilerini bekliyor."}
ALL = [GEMI, IMHA, MOTORIN, ENF]


def dup(title, summary=""):
    return bot._is_duplicate_event_24h(title, summary, ALL)


# 2.01.2027: yeni saldırı haberlerinin hepsi dünkü gemi haberiyle "aynı" sayılıp elendi
assert not dup("ABD ve İsrail, İran'a saldırdı", "ABD Başkanı Donald Trump, İran'a karşı operasyonun başladığını duyurdu. Orta Doğu'da füze alarmı verildi.")
assert not dup("İran Cumhurbaşkanı Pezeşkiyan: ABD ve İsrail'e ezici bir karşılık verilecek", "Pezeşkiyan saldırıların ardından açıklama yaptı.")
assert not dup("İran Atom Enerjisi Kurumu: Fordo Nükleer Tesisi, ABD ve İsrail tarafından hedef alındı", "Kurum radyoaktif sızıntı olmadığını açıkladı.")
assert not dup("Memura en az 100 bin TL! Polis, öğretmen, doktor için yeni tablo", "2027 ocak zammıyla birlikte tutar değişti.")
assert not dup("İstanbul'da büyük elektrik kesintisi: 17 ilçe birden etkilenecek", "2 Ocak günü İstanbul'da planlı bakım yapılacak.")
# Aynı gelişme ikinci kez çıkmaz
assert dup("İran'dan misilleme: İsrail'e füze saldırısı başlatıldı", "İran İsrail'e balistik füze fırlattı.")
assert A.same_event("ABD ve İsrail, İran'a saldırdı", "", "ABD, İran'ı vurdu: ilk kez 10 tonluk bomba kullanıldı", "")
assert dup("Motorinde 1,80 TL indirim yapıldı", "Motorin ve benzin litre fiyatları değişti.")
assert dup("Memur ve emeklinin maaş zammı oranı 4 Ocak'ta açıklanacak Aralık ayı enflasyonu ile belli olacak", "Memurlar ve emekliler maaş artışına odaklandı.")
# Seçim: başlıkta 2 ortak sözcük savaş haberini elemez
K = "ABD ordusu İran'da İsrail ile birlikte nükleer tesisi vurdu"
c = {"title": K, "summary": "ABD ordusu, İran'daki Fordo tesisinin vurulduğunu açıkladı. Saldırıda ağır bombalar kullanıldı.", "source": "NTV",
     "link": "https://x/1", "score": 90, "tier": 1, "lang": "tr", "corroborations": 3, "trusted_corroborations": 2, "category": "DÜNYA",
     "kw": bot.extract_keywords(K), "pub_ts": __import__("time").time()}
bot.enrich_summary_from_url = lambda link, s, title="": s
assert bot.pick_verified_article([c], "", "", today_items=ALL) is c
# Fotoğrafsız savaş haberinde "Hava Yolları" sözü yol simgesi çıkarmaz: bölge haritası
import os  # noqa: E402
import tempfile  # noqa: E402

import konum_karti  # noqa: E402

os.chdir(tempfile.mkdtemp())
drawn = []
konum_karti.render_topic = lambda what, *a: drawn.append(what)
war = {"title": "İran körfez ülkelerine saldırıyor: HSS'ler devrede", "category": "DÜNYA",
       "summary": "ABD ve İsrail'in saldırılarının ardından Suudi Arabistan Hava Yolları uçuşları askıya aldı."}
assert konum_karti.draw_for_article(war, Path("k.jpg"), (129, 140, 248)) and not drawn
print("ayni_olay: tamam")
