"""Teknoloji sinyali ve siyasi söz düellosu elemesi (ağ yok). Çalıştır: python3 tests/test_teknoloji_ve_duello.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot  # noqa: E402
import selection_balance as S  # noqa: E402

# Teknoloji OLMAYAN (22.12.2026 akışından): etiket almaz, payda öne çekilmez
NOT_TECH = [
    ("Kademeli emeklilik için Meclis'e kanun teklifi sunuldu",
     "CHP Niğde Milletvekili kademeli emeklilik düzenlemesi için hazırladığı teklifi Meclis'e sundu.", "EKONOMİ"),
    ("Bilim Üsküp kapılarını açtı",
     "T3 Vakfı'nın Bilim Türkiye projesinin yeni merkezinde yapay zeka, robotik ve uzay atölyeleri yer alıyor.", "GÜNDEM"),
    ("Memur maaşlarında yeni tablo netleşti", "Maaşlar e-devlet uygulaması üzerinden sorgulanabilecek.", "EKONOMİ"),
    ("Bilim merkezi törenle açıldı", "Merkezde ziyaretçiler için bölümler bulunuyor.", "GÜNDEM"),
    ("Sanayi ve Teknoloji Bakanı Kacır il ziyaretinde konuştu", "Bakan, esnafla buluştu.", "EKONOMİ"),
]
for title, summary, want in NOT_TECH:
    got = bot.refine_news_category("TEKNOLOJİ", title, summary)
    assert got == want, f"{title}: {got} != {want}"
    assert not S.tech_eligible({"category": "TEKNOLOJİ", "title": title, "summary": summary}), title

TECH = [
    ("Yapay zeka şirketi ajanlarını anlamakta zorlanıyor", ""),
    ("Anthropic'in Claude'a getirdiği yeni kısıtlama teknoloji dünyasında tepki çekti", ""),
    ("Yerli meteoroloji platformu dünyanın hava durumu verilerini haritaya taşıyor",
     "WStatMap, internet sitesi ve mobil uygulaması üzerinden hizmet veriyor."),
    ("WhatsApp'a yeni özellik geliyor", ""),
    ("Türksat uydusu yörüngeye yerleşti", ""),
    ("Siber saldırıda milyonlarca kullanıcının bilgisi çalındı", ""),
    ("Yeni yerli işlemci tanıtıldı", ""),
    ("Togg yeni modelinin teslimatına başlıyor", ""),
    ("SpaceX roketi fırlatıldı", ""),
    ("Meclis'te yapay zeka kanun teklifi görüşülecek", ""),
]
for title, summary in TECH:
    assert bot.refine_news_category("TEKNOLOJİ", title, summary) == "TEKNOLOJİ", title
    assert S.tech_eligible({"category": "TEKNOLOJİ", "title": title, "summary": summary}), title

SPATS = [
    "AK Partili Eyyüp Kadir İnan’dan Özgür Özel’in iftiralarına yanıt: Sahibine aynı şekilde iade ediyorum",
    "CHP sözcüsünden Bahçeli'ye sert tepki",
    "Özgür Özel Erdoğan'a cevap verdi: Meydan burada",
    "MHP'li vekil muhalefeti hedef aldı",
    "Cumhurbaşkanı Erdoğan'dan muhalefete sert sözler",
]
for t in SPATS:
    assert S.is_political_spat({"title": t, "summary": "Açıklama sosyal medyadan yapıldı."}), t

KEEP = [
    ("Özgür Özel'den asgari ücret kararına sert tepki", ""),
    ("CHP'li belediye başkanı gözaltında: Özgür Özel'den sert tepki", ""),
    ("AK Parti Sözcüsü Çelik'ten İsrail'e sert tepki", ""),
    ("Suudi Arabistan ve Yemen'i hedef alan saldırılar: AK Parti Sözcüsü Çelik'ten kınama", ""),
    ("Dışişleri Bakanlığından Yunanistan'a sert yanıt", ""),
    ("Sağlık Bakanı eleştirilere yanıt verdi: 8 bin 939 işçi alınacak", ""),
    ("Mahkeme kararının ardından CHP'den sert tepki", ""),
    ("Muhalefetin eleştirdiği yargı paketi Meclis'te kabul edildi", ""),
    ("Bahçeli'ye sert tepki gösteren vekil hakkında yeni gelişme", "Milletvekili partisinden ihraç edildi."),
    ("AK Partili Eyyüp Kadir İnan'dan Manisa ziyareti", ""),
    ("Vatandaşlar belediyeye tepki gösterdi: Yol çalışması bitmiyor", ""),
]
for t, s in KEEP:
    assert not S.is_political_spat({"title": t, "summary": s}), t
# Son dakika/büyük olay muaf
assert not S.is_political_spat({"title": SPATS[1], "summary": "", "desk_major_event": "deprem"})
print("TÜM TESTLER GEÇTİ")
