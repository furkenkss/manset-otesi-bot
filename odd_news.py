"""İlginç haber masası (kullanıcı isteği 21.12.2026, kural tabanlı, Gemini harcamaz).

"Dünyadan ilginç" türü haberleri (rekor, keşif, bilim tuhaflığı, hayvan/doğa, alışılmadık olay) yakalar ve
İLGİNÇ kategorisine taşır. Yayın temposu değişmez; yalnız sıralama:
- günde en az 1 (13:00'ten sonra hâlâ 0 ise uygun ilginç haber öne alınır), en çok MAX_DAILY_ODD,
- yerel öncelik (local_focus) cezası İLGİNÇ'e uygulanmaz (bu haberlerin çoğu yurtdışından gelir),
- ölüm/şiddet/istismar, bilgi saklayan tık tuzağı, burç/fal, sağlık mucizesi, magazin ve reklam elenir.
"""
from __future__ import annotations

import re

CATEGORY = "İLGİNÇ"
MAX_DAILY_ODD = 2
MIN_DAILY_ODD = 1
ODD_HOUR = 13          # bu saatten sonra bugün hiç ilginç haber yoksa öne alınır
# İlginç haber yalnız bu kategorilerden taşınır (ekonomi/teknoloji kotaları bozulmasın)
SOURCE_CATEGORIES = ("GÜNDEM", "DÜNYA", CATEGORY)


def _tr_lower(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


# Olumlu işaretler (kelime başı eşleşir: "rekor" -> "rekoru", "keşfedil" -> "keşfedildi")
_POSITIVE = (
    r"ilginç", r"şaşırtan", r"şaşırttı", r"tuhaf", r"garip", r"alışılmadık", r"sıra ?dışı", r"gizemli",
    r"gizemi çözül", r"rekor kır", r"rekor(?:u|a)? ", r"guinness", r"dünyanın en ", r"tarihte ilk",
    r"dünyada bir ilk", r"bir ilk(?:e imza)?", r"ilk kez görü", r"ilk defa görü",
    r"keşfedil", r"fosil(?! yakıt)", r"yeni tür", r"arkeolog", r"kazı(?:da|larda|sında)",
    r"bin yıllık", r"milyon yıllık", r"(?<!yarım )asırlık", r"yüzyıllık", r"antik kent", r"antik dönem",  # "yarım asırlık" esnaf haberi değil
    r"nesli tüken", r"yeniden görüldü", r"ender görülen", r"nadir görülen", r"albino",
    r"balina", r"yunus balığ", r"yunuslar", r"penguen", r"ahtapot", r"kaplumbağa", r"leylek",
    r"teleskop", r"göktaşı", r"meteor(?!oloji)", r"gök ?taşı", r"kuyruklu yıldız", r"kara delik", r"ötegezegen",
    r"yaşındaki .{0,30}(?:mezun|rekor|maraton|diploma|üniversite)", r"en yaşlı",
)
_POSITIVE_RE = re.compile(r"(?<!\w)(?:" + "|".join(_POSITIVE) + r")")

# Kesin eleme: trajedi/şiddet, bilgi saklayan merak boşluğu, burç/fal, sağlık mucizesi, magazin, reklam
_NEGATIVE = (
    # ölüm, şiddet, istismar, kaza magazini
    r"öldü", r"ölü ", r"ölüm", r"hayatını kaybet", r"can verdi", r"cinayet", r"öldür", r"cesed", r"ceset",
    r"cenaze", r"intihar", r"yaralan", r"göçük", r"taciz", r"istismar", r"tecavüz", r"bıçak", r"silahlı", r"vuruldu", r"yaralı",
    r"toprak altında", r"hastaneye kaldır", r"iş kazası", r"enkaz",
    r"kaza", r"boğul", r"dehşet", r"vahşet", r"işkence", r"kaçırıl", r"rehin", r"savaş", r"saldırı",
    r"bomba", r"terör", r"deprem", r"yangın", r"sel ", r"felaket", r"facia",
    # tık tuzağı (bilgiyi saklayan başlık)
    r"bakın ne", r"görenler", r"ne olduğunu", r"sebebi şaşırt", r"nedeni şaşırt", r"gerçek ortaya",
    r"kimse bilmiyor", r"o isim", r"şaşkına çevir", r"inanamayacak", r"ağzını açık", r"ağızları açık",
    r"herkes bunu konuşuyor", r"sosyal medyayı salladı", r"gündem oldu", r"viral oldu", r"izleyenler",
    r"o anlar", r"görüntüler", r"işte o", r"şok", r"inanılmaz", r"bu da oldu",
    # burç / fal / batıl
    r"burç", r"astroloji", r"fal ", r"falı", r"rüya", r"retro", r"yıldız haritası", r"uğur getir",
    # sağlık mucizesi
    r"mucize", r"kesin çözüm", r"kanseri yok", r"yağ yak", r"ömrü uzat", r"doktorlar şaş", r"zayıflat",
    # magazin / ünlü
    r"ünlü", r"sevgili", r"boşan", r"aşk", r"dedikodu", r"magazin", r"oyuncu", r"şarkıcı", r"fenomen",
    r"influencer", r"survivor", r"kimdir", r"kaç yaşında",
    # hava durumu / meteoroloji uyarısı (yaşam akışlarında çok; ilginç değil, gündem)
    r"meteoroloji", r"hava durumu", r"sarı kod", r"turuncu kod", r"kırmızı kod", r"sağanak", r"kuvvetli yağış",
    r"fırtına", r"kar yağışı", r"don olayı", r"zirai don",
    # ekonomi/siyaset rekorları ("dolar rekor kırdı", "rekor ihracat") ilginç haber değil
    r"dolar", r"euro(?!pa)", r"döviz", r"borsa", r"bist", r"enflasyon", r"faiz", r"ihracat", r"ithalat", r"zam\b",
    r"zamlı", r"vergi", r"asgari ücret", r"maaş", r"emekli", r"kredi", r"gram altın", r"ons altın", r"altın fiyat",
    r"akaryakıt", r"benzin", r"motorin", r"konut satış", r"seçim", r"meclis", r"milletvekili",
    # reklam / ticari
    r"sponsorlu", r"reklam", r"işbirliği", r"kampanya", r"indirim", r"satın al", r"fiyatı ne kadar",
)
_NEGATIVE_RE = re.compile(r"(?<!\w)(?:" + "|".join(_NEGATIVE) + r")")


def odd_reason(title: str, summary: str = "") -> str:
    """İlginç haberse eşleşen işareti, değilse boş döner. Başlık soru ile bitiyorsa (bilgi saklıyor) ilginç sayılmaz."""
    t = (title or "").strip()
    if not t or t.endswith("?"):
        return ""
    text = _tr_lower(f"{t} {summary or ''}") + " "
    if _NEGATIVE_RE.search(text):
        return ""
    m = _POSITIVE_RE.search(_tr_lower(t) + " ")
    if not m:
        # Başlıkta işaret yoksa özette en az iki ayrı işaret gerekir (tek kelimeyle yanlış pozitif olmasın)
        hits = {x.group(0).strip() for x in _POSITIVE_RE.finditer(text)}
        if len(hits) < 2:
            return ""
        return sorted(hits)[0]
    return m.group(0).strip()


def is_odd(title: str, summary: str = "") -> bool:
    return bool(odd_reason(title, summary))


def refine_category(category: str, title: str, summary: str = "") -> str:
    """GÜNDEM/DÜNYA haberi ilginçse İLGİNÇ'e taşır; diğer kategoriler dokunulmaz.
    İLGİNÇ olarak gelen (yaşam/bilim akışı) ama ilginç olmayan haber GÜNDEM'e düşer: kategori yalnız içerikle kazanılır."""
    if category in SOURCE_CATEGORIES and is_odd(title, summary):
        return CATEGORY
    if category == CATEGORY:
        return "GÜNDEM"
    return category


def recheck(article: dict) -> None:
    """Başlık/özet yeniden yazıldıktan sonra (isimsiz.py) İLGİNÇ etiketi hâlâ tutuyor mu (24.12.2026: yaralanmalı göçük)."""
    if article.get("category") == CATEGORY and not is_odd(article.get("title", ""), article.get("summary", "")):
        article["category"] = "GÜNDEM"


def is_odd_article(article: dict) -> bool:
    return (article or {}).get("category") == CATEGORY


def count_odd_today(today_items: list, today_key: str) -> int:
    n = 0
    for it in today_items or []:
        if isinstance(it, dict) and it.get("category") == CATEGORY and it.get("d", today_key) == today_key:
            n += 1
    return n


def odd_needed(odd_today: int, hour: int | None) -> bool:
    return hour is not None and odd_today < MIN_DAILY_ODD and hour >= ODD_HOUR


def prefer_odd(pool: list, odd_today: int, hour: int | None) -> list | None:
    """Kota devredeyse ilginç adayları (sıra korunur) döner; yoksa/gerekmiyorsa None."""
    if not odd_needed(odd_today, hour):
        return None
    odds = [c for c in pool if is_odd_article(c)]
    return odds or None
