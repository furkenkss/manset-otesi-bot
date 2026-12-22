"""Kategori düzeltme (refine_news_category) testleri (ağ yok). Çalıştır: python3 tests/test_kategori.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot  # noqa: E402

# (gelen kategori, başlık, beklenen); çoğu 20-22.12.2026'da gerçekten paylaşılan haber
CASES = [
    ("EKONOMİ", "İçişleri Bakanlığı personel alımı sonuçları sorgulama ekranı: 1170 sözleşmeli personel alımı sonuçları açıklandı", "GÜNDEM"),
    ("EKONOMİ", "Sağlık Bakanlığı 8 bin 939 işçi alacak", "GÜNDEM"),
    ("EKONOMİ", "AK Parti ile DEM Parti arasında 'Terörsüz Türkiye' görüşmesi", "GÜNDEM"),
    ("EKONOMİ", "İBB yolsuzluk davasında mütalaa verildi", "GÜNDEM"),
    ("EKONOMİ", "Üreme hücreleri ticareti operasyonu: 4 tutuklama", "GÜNDEM"),
    ("EKONOMİ", "Trump'ın Eisenkot planı! İsrail basını yazdı: Masada 'İran' var", "DÜNYA"),
    ("EKONOMİ", "Japonya'da 7,4'lük deprem, 8 büyüklüğünde deprem olasılığını 10'la çarptı", "DÜNYA"),
    ("EKONOMİ", "Okullar ne zaman kapanacak, belli oldu", "GÜNDEM"),
    ("EKONOMİ", "Köprünün altında kalan araç çıkarıldı", "GÜNDEM"),
    ("EKONOMİ", "Yapay zeka ajanlarını anlamakta zorlanıyorlar", "TEKNOLOJİ"),
    ("EKONOMİ", "Ocak 2027 emekli zammı için ilk oranlar cepte: SSK, Bağ-Kur ve memur emeklisinin yeni zam tablosu", "EKONOMİ"),
    ("EKONOMİ", "170 yıllık perakende devi iflasın eşiğinde! Yüzlerce çalışanın geleceği belirsiz", "EKONOMİ"),
    ("EKONOMİ", "Irak'tan ABD'li petrol devlerine cazip teklif: Hedef günlük 10 milyon varil", "EKONOMİ"),
    ("EKONOMİ", "Hakan Güldağ iş dünyasının asgari ücret beklentisini açıkladı: Bu rakam erken seçim işareti olur", "EKONOMİ"),
    ("EKONOMİ", "Altın güne yükselişle başladı", "EKONOMİ"),
    ("EKONOMİ", "Merkez Bankası faiz kararını açıkladı", "EKONOMİ"),
    ("EKONOMİ", "Memur maaşlarına yapılacak zam netleşiyor", "EKONOMİ"),
    ("TEKNOLOJİ", "Yerli meteoroloji platformu dünyanın hava durumu verilerini haritaya taşıyor", "TEKNOLOJİ"),
    ("TEKNOLOJİ", "Anthropic'in Claude'a getirdiği yeni kısıtlama teknoloji dünyasında tepki çekti", "TEKNOLOJİ"),
    ("TEKNOLOJİ", "Kademeli emeklilik için Meclis'e kanun teklifi sunuldu!", "EKONOMİ"),
    ("TEKNOLOJİ", "Cem Küçük ve Tahir Sarıkaya tahliye edildi", "GÜNDEM"),
    ("TEKNOLOJİ", "Yerli girişim 5 milyon dolarlık yatırım aldı", "TEKNOLOJİ"),
    ("TEKNOLOJİ", "Google emeklilik planlama uygulamasını tanıttı", "TEKNOLOJİ"),
    ("GÜNDEM", "Konya'da 5 katlı bina çöktü", "GÜNDEM"),
]
for cat, title, want in CASES:
    got = bot.refine_news_category(cat, title)
    assert got == want, f"{title[:60]}: {got} != {want}"
assert bot.refine_news_category("EKONOMİ", "Bakan Şimşek'ten önemli mesajlar", "Enflasyon düşüyor, bütçe disiplini sürüyor.") == "EKONOMİ"
assert bot.refine_news_category("EKONOMİ", "Bakan'dan önemli mesajlar", "Deprem bölgesindeki yollar tamamlandı.") == "GÜNDEM"

# Yedek haber fotoğrafı yalnız aynı olaysa
tried = []
bot.fetch_article_image = lambda a, out: tried.append(a["title"]) or False
bot._unsplash_fallback_image = lambda a, out: False


def art(t):
    return {"title": t, "link": "https://x/" + t, "kw": bot.extract_keywords(t)}


main = art("İsrail Batı Şeria'da bir haftada 230'u aşkın Filistinliyi gözaltına aldı")
same = art("Batı Şeria'da bir haftada 230 Filistinliyi gözaltına aldılar")
other = art("İsrail meclisinde haftada iki kez toplanan komisyon bütçe görüşmelerini erteledi")
bot.fetch_article_image_with_backup(main, Path("x.jpg"), [other, same])
assert tried == [main["title"], same["title"]], tried
print("TÜM TESTLER GEÇTİ")
