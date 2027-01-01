"""26.12.2026 günlük denetimi (ağ yok): ikinci okuma tarihi, savaş haberi simgesi, küçük yabancı deprem, seri etiketi."""
import importlib
import os
os.environ["GUNLUK_SERI"] = "1"  # akışta kapalı; kod yolu yine denenir
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gunluk_seri
import konum_karti
import son_denetim

bot = importlib.import_module("bot")

assert "{today}" in son_denetim._SECOND  # "25.12.2026 gelecek tarih" diye Story engellenmişti
assert konum_karti.topic_of({"title": "Sudan'da iç savaşın bilançosu: Yüzbinlerce kişi evini kaybetti",
                             "summary": "Gıda fiyatları da yükseldi.", "category": "DÜNYA"}) == "dunya"
t = "Endonezya'da 5,5 büyüklüğünde deprem"
assert bot.is_small_foreign_quake(t, t.lower())
for t in ("Japonya'da 7,1 büyüklüğünde deprem", "Malatya'da 5,5 büyüklüğünde deprem"):
    assert not bot.is_small_foreign_quake(t, t.lower()), t
assert gunluk_seri._SHOWN_TOPIC["KART"] == "KREDİ KARTI"
print("TAMAM")
