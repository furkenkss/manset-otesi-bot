"""1-2.01.2027 denetiminin hataları (ağ yok). Çalıştır: python tests/test_denetim_0201.py"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bot  # noqa: E402

# Aynı enflasyon haberi 14.11'de ve ertesi sabah 09.28'de çıktı: kayıt yalnız 20 haber (19 saat) tutuyordu
OLD = {"title": "Aralık 2026 enflasyon rakamları 4 Ocak Pazartesi günü saat 10.00'da açıklanacak", 
       "sum": "Devlet memurları, sözleşmeliler ve memur emeklileri, maaş artışını belirleyecek olan aralık ayı enflasyon verilerini bekliyor."}
data = {"urls": [], "today_items": [OLD] + [{"title": f"Haber {i}"} for i in range(27)]}
os.chdir(tempfile.mkdtemp())  # gerçek posted.json'a yazılmasın
bot.POSTED_FILE = Path("posted.json").resolve()
bot.save_posted(data)
assert OLD in data["today_items"], len(data["today_items"])
assert bot._is_duplicate_event_24h("Memur ve emeklinin maaş zammı oranı 4 Ocak'ta açıklanacak Aralık ayı enflasyonu ile belli olacak",
                                   "Memurlar, sözleşmeliler ve emekliler maaş artışına odaklandı.", data["today_items"])
# Sayfadan çekilen uzun metnin sonundaki rastgele sözcükler ilgisiz haberi tekrar saydırmaz
LONG = "BYD 2026'da 4,5 milyon araç sattı. " + "Şirket yeni modellerini tanıttı. " * 14 + "Memurlar enflasyon verilerini ve aralık rakamlarını bekliyor."
assert not bot._is_duplicate_event_24h("BYD'den tarihi rekor", LONG, [OLD])
# "Türkiye'nin 163. sayısı..." sıra sayısında kesildi
assert not bot.fit_clean_summary("Bloomberg Businessweek Türkiye'nin 163. sayısı çıktı ve bu hafta...").endswith("163.")
assert bot.fit_clean_summary("Derginin yeni sayısı bugün bayilerde. Kapakta ise...") == "Derginin yeni sayısı bugün bayilerde."
# Kategori
c = bot.refine_news_category
assert c("TEKNOLOJİ", "2027 MTV tutarları belli oldu", "Elektrikli otomobillerde tutarın yüzde 25'i uygulanıyor.") == "EKONOMİ"
assert c("GÜNDEM", "Karar imzalandı: Bir nesil 'sigara' nedir bilmeyecek", "İngiltere'de sigarasız nesil düzenlemesi yürürlüğe girdi.") == "DÜNYA"
assert c("GÜNDEM", "Merhametin kalbi İstanbul'da attı", "Londra'dan gelen gönüllüler de katıldı.") == "GÜNDEM"
print("denetim_0201: tamam")
