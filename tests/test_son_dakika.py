"""Son dakika turu gecikme testi (ağ yok). Başlıklar 21-23.12.2026 çalıştırma kayıtlarından. Çalıştır: python tests/test_son_dakika.py"""
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import acil_tarama as at  # noqa: E402
import bot  # noqa: E402
import site_artigi  # noqa: E402

# 1) Tarayıcı: paylaşılmış büyük haber arkasındaki yenisini gölgelemesin
now = time.time()


def item(src, title, age=5):
    return {"source": src, "tier": 1, "lang": "tr", "title": title, "summary": "", "pub_ts": now - age * 60}


ITEMS = [item("A", "Konya'da altı katlı bina çöktü"), item("B", "Konya'da altı katlı bina çöktü, ekipler sevk edildi"),
         item("A", "Rusya-Ukrayna hattında ateşkes yürürlüğe girdi"), item("B", "Rusya ile Ukrayna arasında ateşkes yürürlüğe girdi")]
posted = {"today_items": [{"title": "Konya'da altı katlı bina çöktü", "sum": ""}]}
assert "Konya" in at.find_big_news(ITEMS, now, "haber")["titles"][0]
hit = at.find_big_news(ITEMS, now, "haber", skip=lambda t: at.already_shared(posted, t))
assert hit and "ateşkes" in hit["titles"][0], hit

# 2) Tahmin/liste/görüntü/tepki başlığı SON DAKİKA değil; kesin haber öyle
for t in ("5 grafikte 2027 asgari ücreti", "2027 Asgari ücret ile alınabilecek telefonlar",
          "İşsizlik maaşı ne kadar olacak? Asgari ücret zammı sonrası ödenek hesaplanacak",
          "Van'daki 5,4'lük depremin yeni görüntüleri ortaya çıktı", "Bakan Bolat'tan asgari ücret sonrası net uyarı"):
    assert bot.is_commentary_title(t), t
for t in ("Asgari ücret 36 bin 521 TL oldu", "Konya’da bina çöktü: 2 kişi hayatını kaybetti",
          "Rusya-Ukrayna hattında Noel molası: Ateşkes yürürlüğe girdi", "Ege Denizi'nde 4 büyüklüğünde deprem"):
    assert not bot.is_commentary_title(t), t

# 3) Metne karışan bülten çağrısı silinir
dirty = "Merkez Bankası faizi indirdi. Gelişmelerden anında haberdar olun. Google’da tercih edilen kaynak olarak ekleyin. Karar oy birliğiyle alındı."
clean = site_artigi.strip_site_header(dirty)
assert "haberdar" not in clean and "tercih" not in clean and "Karar oy birliğiyle" in clean, clean


# 4) Bot: bulunan haberin ilk kaynağı elenince aynı olayın başka kaynağı aynı turda denenir
def cand(source, title, age):
    return {"source": source, "tier": 1, "lang": "tr", "title": title, "summary": "x", "link": f"https://x/{source}",
            "category": "GÜNDEM", "age_minutes": age, "corroborations": 2, "trusted_corroborations": 2}


T = "Rusya ile Ukrayna arasında Noel ateşkesi yürürlüğe girdi"
os.environ["ACIL_HABER"] = json.dumps({"titles": [T], "sources": ["AA", "TRT"]}, ensure_ascii=False)
published, notes = [], []
bot.enrich_summary_from_url = lambda link, summary, title="": summary
bot.save_posted = lambda data: None
bot.desk_review = lambda art: []
bot.apply_neutral_title = lambda art: None
bot.verify_news_relevance = lambda art: art["source"] != "AA"
bot._publish_breaking_article = lambda art, *a: published.append(art["source"]) or True
bot.send_ops_notification = lambda *a, **k: notes.append(a)
data = {"urls": [], "today_items": []}
assert bot._run_breaking([cand("AA", T, 3), cand("TRT", T, 6)], data, datetime.now(), "g", "d")
assert published == ["TRT"] and not notes, (published, notes)

# 5) Hiçbiri paylaşılamazsa neden Telegram'a yazılır
published.clear()
bot.verify_news_relevance = lambda art: False
assert not bot._run_breaking([cand("AA", T, 3), cand("TRT", T, 6)], data, datetime.now(), "g", "d")
assert not published and len(notes) == 1 and "AA" in notes[0][1] and "TRT" in notes[0][1], notes
print("OK")
