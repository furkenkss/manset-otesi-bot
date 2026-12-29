"""Haber hesabı spor paylaşmaz (30.12.2026: Türk Telekom basketbol maçı GÜNDEM Reels'i olarak çıktı)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from selection_balance import is_sports

SPOR = [
    ("Türk Telekom, London Lions'ı deplasmanda mağlup etti",
     "Türk Telekom, London Lions'ı yenerek organizasyondaki B Grubu'ndaki 4. galibiyetini aldı. Başkent ekibi, "
     "daha önce deplasmanda 79-61 kaybettiği rakibinden rövanşı almış oldu."),
    ("VakıfBank, İtalyan rakibini 3-1 yendi", "Kadın voleybol takımı grubunda ilk sırada."),
    ("Anadolu Efes Paris'ten galibiyetle döndü", "Temsilcimiz deplasmanda rakibini 88-80 mağlup etti."),
    ("Milli güreşçi Avrupa şampiyonu oldu", "Ankaralı güreşçi finalde rakibini yendi."),
    ("Kocaelispor'da teknik ekiple yollar ayrıldı", "Kulüpten açıklama geldi."),
    ("Milli hentbolcular Almanya karşısında", "Karşılaşma yarın oynanacak."),
    ("Eczacıbaşı yarı finale yükseldi", "Turnuva ev sahibi ülkede sürüyor, taraftar salonu doldurdu."),
]
HABER = [
    ("Meclis'te yeni yıl öncesi vergi paketi kabul edildi", "Teklif Genel Kurul'da yasalaştı."),
    ("İYİ Parti'den seçim açıklaması", "Genel başkan, sandıkta galibiyet hedeflediklerini söyledi."),
    ("ABD, ticaret savaşında Çin'e karşı rövanş arıyor", "Yeni gümrük tarifeleri açıklandı."),
    ("Merkez Bankası para transferi limitini artırdı", "Yeni limit ocakta geçerli olacak."),
    ("Maçka'da heyelan: Yol ulaşıma kapandı", "Ekipler bölgede çalışma başlattı."),
    ("Gölcük'te deprem tatbikatı yapıldı", "Kurtarma ekipleri 120-150 kişilik ekiple katıldı."),
    ("Tüketici hakem heyeti başvuru sınırı açıklandı", "Yeni sınır 1 Ocak'ta geçerli."),
    ("Arap Ligi Gazze için olağanüstü toplanıyor", "Toplantı Kahire'de yapılacak."),
]


class SporEngeli(unittest.TestCase):
    def test_spor_elenir(self):
        for title, summary in SPOR:
            self.assertTrue(is_sports({"title": title, "summary": summary}), title)

    def test_haber_kalir(self):
        for title, summary in HABER:
            self.assertFalse(is_sports({"title": title, "summary": summary}), title)

    def test_spor_bolumu_adresi(self):
        for link in ("https://www.aa.com.tr/tr/spor/turk-telekom/4175043", "https://www.hurriyet.com.tr/sporarena/x-1",
                     "https://www.trthaber.com/haber/spor/x.html", "https://www.ntvspor.net/basketbol/x"):
            self.assertTrue(is_sports({"title": "Başkent ekibinden güzel haber", "link": link}), link)
        self.assertFalse(is_sports({"title": "Ulaştırmada yeni dönem", "link": "https://www.aa.com.tr/tr/gundem/sporla-ilgisiz/1"}))


if __name__ == "__main__":
    unittest.main()
