"""Özet paylaşımında her başlığın altında asıl bilgi; aynı konudan tek madde; kur sorusu rakamla cevaplanır."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import isimsiz  # noqa: E402
import ozet_satiri as oz  # noqa: E402

# 25.12.2026 sabahının iki hava başlığı aynı konu
a = "Meteoroloji'den 12 il için sarı kodlu uyarı: Kuvvetli sağanak ve fırtına bekleniyor"
b = 'İçişleri Bakanlığından bazı iller için "sarı" kodlu meteorolojik uyarı'
assert oz.topic_group(a) == oz.topic_group(b) == "hava"
assert oz.topic_group("Tüketici hakem heyeti başvuru sınırı 237 bin liraya yükseltildi") == ""

line = oz.content_line(b, "Bakanlık uyardı. Antalya, Muğla, Mersin ve Adana'da kuvvetli sağanak bekleniyor.")
assert "Antalya" in line and "Adana" in line, line

# İl listesi birkaç cümleye bölünebilir
line = oz.content_line("Antalya ve İzmir dahil 12 il için sarı kodlu uyarı", "",
                       "Antalya ve Muğla çevrelerinde sağanak bekleniyor. Sinop, Ordu ve Giresun'da fırtına olacak.")
assert all(c in line for c in ("Antalya", "İzmir", "Muğla", "Sinop", "Giresun")), line
# Alıntının ortasındaki cümle tek başına yayınlanmaz
assert oz.content_line("Belçikalı diplomattan diploma açıklaması",
                       "Diplomat şöyle konuştu: “Hükümet bu sürece hiçbir şekilde dahil olmamıştır. "
                       "Rektör böyle bir karar almıştır ve saygı duyuyoruz.”") == ""

# Soru ve merak cümlesi bilgi değildir
assert oz.content_line("Dolar/TL bugün ne kadar?", "Peki, Dolar - Euro fiyatları bugün kaç lira? Güncel Dolar fiyatları ne?") == ""
line = oz.content_line("Tüketici hakem heyeti başvuru sınırı yükseltildi",
                       "Tüketici hakem heyetlerine 2027 yılında 237 bin liranın altındaki uyuşmazlıklar için başvurulabilecek.")
assert "237 bin" in line

title = "Dolar/TL bugün ne kadar? (25 Aralık 2026 Dolar - Euro fiyatları)"
assert isimsiz.currency_question(title)
assert not isimsiz.currency_question("Euro bölgesinde enflasyon ne kadar?")
assert not isimsiz.currency_question("Dolar 43 TL'yi aştı")
isimsiz.fetch_rates = lambda requests_mod=None: (42.8512, 49.9)
art = {"title": title, "summary": "Peki kaç lira?"}
assert isimsiz.apply(art, None, None)
assert "Dolar 42,85 TL" in art["title"] and "49,90" in art["summary"] and "?" not in art["title"], art
isimsiz.fetch_rates = lambda requests_mod=None: None
assert not isimsiz.apply({"title": title, "summary": ""}, None, None) and isimsiz.STATE["temporary"]

# Cevabı olmayan soru başlığı yapay zekâ yoksa paylaşılmaz
assert isimsiz.incomplete("Akaryakıtta son durum: Benzine zam var mı? (25 Aralık)")
assert not isimsiz.clearly_ok("Emekli zammı ne zaman açıklanacak? Gözler 2027'de")
print("OK")
