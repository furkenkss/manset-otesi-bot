# -*- coding: utf-8 -*-
"""
Haber seçimi dengesi (yalnız sıralama/seçim; yayın sayısı değişmez).

- Teknoloji payı: günde en az 2 TEKNOLOJİ haberi. Günün yarısı (12:00 TSİ) geçmiş ve sayı 0 ise (ya da 18:00'de 1'den
  azsa) uygun bir teknoloji haberi öne alınır. Ürün tanıtımı/reklam (indirim, kampanya, kupon, satış fiyatı...) ve spor elenir.
- Kaynak dengesi: aynı gün aynı kaynaktan en çok 3, aynı yayın çizgisi grubundan en çok 5 haber. Sınıra takılan haber
  atlanmaz, sıra sonrakine geçer; uygun haber kalmazsa sınır o tur için gevşetilir. Son dakika/büyük olay muaf.
- Sayaç: posted.json > source_mix[gün] = {"s:Kaynak": n, "g:grup": n} (son 3 gün).
- Teknoloji sinyali (has_tech_signal): TEKNOLOJİ etiketi yalnız başlık/özette gerçek teknoloji karşılığı varsa verilir
  (emeklilik, kanun teklifi, bilim merkezi/müze açılışı gibi haberler almaz). bot.refine_news_category ve tech_eligible kullanır.
- Siyasi söz düellosu (is_political_spat): yalnız "X'ten Y'ye yanıt/sert tepki" olan, somut olay (karar, yasa, rakam,
  seçim sonucu, gözaltı/mahkeme...) içermeyen siyaset haberi seçime girmez.
Ağ çağrısı yok.
"""
from __future__ import annotations

import re

MAX_PER_SOURCE = 3
MAX_PER_GROUP = 5
MIN_DAILY_TECH = 2
TECH_ZERO_HOUR = 12   # bu saatten sonra teknoloji hâlâ 0 ise öne al
TECH_ONE_HOUR = 18    # bu saatten sonra 2'den azsa öne al
MIX_DAYS = 3

# Yayın çizgisi grupları (botun RSS_SOURCES kaynak adlarına göre; listede olmayan kaynak grupsuzdur)
SOURCE_GROUPS = {
    "Sözcü": "muhalif", "Diken": "muhalif", "Halk TV": "muhalif", "Cumhuriyet": "muhalif",
    "Medyascope": "muhalif", "BirGün": "muhalif",
    "Yeni Şafak": "hükümete yakın", "Sabah": "hükümete yakın", "A Haber": "hükümete yakın",
    "Star": "hükümete yakın", "Akit": "hükümete yakın",
    "TRT Haber": "kamu", "Anadolu Ajansı": "kamu",
    "Hürriyet": "ana akım", "CNN Türk": "ana akım", "NTV": "ana akım", "Habertürk": "ana akım",
    "Milliyet": "ana akım", "DW Türkçe": "ana akım", "Euronews Türkçe": "ana akım",
    "Bloomberg HT": "ekonomi", "Dünya": "ekonomi", "Ekonomim": "ekonomi",
}
# Teknoloji kaynakları kendi başına bir çizgi değil: grup sınırına girmez (teknoloji payı korunsun)

_TECH_AD_RE = re.compile(
    r"indirim|kampanya|kupon|fırsat|ön sipariş|sepette|satın al|satışa\s+(?:çıktı|sunuldu|sundu|başladı)|"
    r"fiyatı\s+(?:belli|açıklandı|ne kadar)|fiyatıyla|fiyat listesi|inceleme|test ettik|inceledik|"
    r"en iyi \d+|hangisi alınır|tanıttı\b.*\bfiyat|\bfiyat\b.*\btanıttı",
    re.IGNORECASE,
)
# Haber hesabı spor paylaşmaz (furkan 30.12.2026: "Türk Telekom, London Lions'ı mağlup etti" GÜNDEM diye çıktı).
# Kaynağın spor bölümü (adres) ya da tek başına yeterli sözcük; maç dili (_SPORT_WEAK_RE) ise en az iki farklı sözcük ister.
_SPORT_URL_RE = re.compile(
    r"//(?:www\.)?(?:spor|sporarena|skorer|ntvspor|aspor|ajansspor|fotomac|fotospor)\b|"
    r"/(?:spor|sporlar|sporskor|sporarena|skorer|sport|sports|futbol|basketbol|voleybol)(?:/|-haber)",
    re.IGNORECASE,
)
_SPORT_RE = re.compile(
    r"süper lig|galatasaray|fenerbahçe|beşiktaş|trabzonspor|\b[a-zçğıöşü]{3,}spor\b|şampiyonlar ligi|avrupa ligi|"
    r"konferans ligi|euroleague|eurocup|\bnba\b|teknik direktör|\bderbi|maç sonucu|puan durumu|futbol|basketbol|voleybol|"
    r"hentbol|su ?topu|formula ?1|motogp|milli takım|milli (?:futbolcu|güreşçi|boksör|tenisçi|atlet|yüzücü|halterci)|"
    r"\bsporcu|güreşçi|boksör|tenisçi|halterci|atletizm|\btff\b|pfdk|\bfifa\b|\buefa\b|\bfiba\b|bonservis|"
    r"(?<!para )(?<!veri )(?<!döviz )(?<!kan )(?<!nakit )(?<!teknoloji )\btransfer(?!i? (?:ücretsiz|limit))|"
    r"premier lig|la liga|serie a\b|bundesliga|sportif direktör|\bufc\b|manchester united|real madrid"
)
_SPORT_WEAK_RE = re.compile(
    r"\b(galibiyet|mağlup|yenil?(?:di|erek)|deplasman|rövanş|maç(?=\b|ı|ta|a\b|lar)|kupa(?=\b|sı|da)|şampiyona|turnuva|"
    r"(?:çeyrek |yarı )final|final four|antrenör|hakem|tribün|taraftar|olimpiyat|gol(?=\b|ü|ler)|lig(?=\b|i|de)|"
    r"\d{2,3}-\d{2,3}\b)"
)


def _tr_lower(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


def is_tech_ad(article: dict) -> bool:
    """Ürün tanıtımı/reklam/inceleme tarzı teknoloji haberi (başlık + özet)."""
    return bool(_TECH_AD_RE.search(_tr_lower(f"{article.get('title', '')} {article.get('summary', '')}")))


def is_sports(article: dict) -> bool:
    if _SPORT_URL_RE.search(str(article.get("link") or "")):
        return True
    text = _tr_lower(f"{article.get('title') or ''} {article.get('summary') or article.get('sum') or ''}")
    if _SPORT_RE.search(text):
        return True
    return len({m[:4] for m in _SPORT_WEAK_RE.findall(text)}) >= 2


# ---------------------------------------------------------------------------
# Teknoloji sinyali
# ---------------------------------------------------------------------------
# Başlıkta ya da özette tek başına yeterli sinyaller
_TECH_STRONG_RE = re.compile(
    r"\b(?:yapay zek|yazılım|akıllı (?:telefon|saat|gözlük)|iphone|ipad\b|android|macbook|mobil uygulama|siber|hacker|"
    r"veri (?:sızıntı|ihlal|merkez)|çip(?!ura)|yarı iletken|işlemci|kuantum|uzay (?:aracı|istasyon|teleskop|mekiğ)|"
    r"uydu(?!r)|spacex|nasa\b|openai|chatgpt|elektrikli (?:araç|araba|otomobil)|otonom (?:araç|sürüş)|sürücüsüz|robotik)"
)
# Yalnız başlıkta yeterli (özette "Instagram hesabından paylaştı" gibi ifadeler her haberde geçebiliyor)
_TECH_TITLE_RE = re.compile(
    r"\b(?:uzay|astronot|teleskop|asteroit|göktaşı|mars['’]|roket(?!\s*(?:atar|saldırı|mermi))|[56]g\b|apple\b|google|"
    r"microsoft|samsung|galaxy\b|xiaomi|huawei|nvidia|intel\b|amd\b|tesla|togg\b|meta\b|anthropic|claude\b|gemini\b|copilot|"
    r"whatsapp|instagram|youtube|tiktok|netflix|spotify|playstation|xbox|nintendo|steam\b|twitter|telegram|windows|linux|"
    r"deepfake|metaverse|dizüstü|sosyal medya (?:platform|devi|uygulama))"
)
# Genel sözcükler: başlıkta yeterli (siyaset/ekonomi/açılış konusu değilse), özette en az 2 farklısı gerekir
_TECH_WEAK_RE = re.compile(
    r"\b(teknoloji|internet|telefon(?!da|la|unda)|dijital|veri(?=\b|ler|si\b|sini\b)|platform|robot|bilgisayar|oyun(?!cu)|"
    r"uygulama|ekran|kamera|batarya|şarj|elektrikli|girişim(?!de\b)|startup|sunucu(?!su)|güncelleme|konsol)"
)
# Teknoloji akışına düşse de teknoloji haberi olmayan konular (başlıkta güçlü sinyal yoksa geçerli)
_NOT_TECH_TOPIC_RE = re.compile(
    r"\b(?:emekli|maaş|asgari ücret|sgk\b|kanun teklif|meclis|tbmm|milletvekil|tahliye|tutuklu|tutuklan|mahkeme|gözaltı|"
    r"iddianame|müze|kapılarını (?:aç|açtı)|açılışı|açılış töreni|enflasyon|tüik\b|vergi|ceza|trafik|kira\b|işsizlik)"
)
# Unvan/kurum adında geçen "teknoloji" sinyal sayılmaz
_TECH_TITLE_NOISE_RE = re.compile(r"sanayi ve teknoloji(?:\s+bakan\w*)?")


def has_tech_signal(title: str, summary: str = "") -> bool:
    """Başlık/özette gerçek teknoloji karşılığı var mı (yazılım, yapay zeka, telefon, uzay, siber, çip...)."""
    tl = _TECH_TITLE_NOISE_RE.sub(" ", _tr_lower(title))
    if _TECH_STRONG_RE.search(tl) or _TECH_TITLE_RE.search(tl):
        return True
    if _NOT_TECH_TOPIC_RE.search(tl):
        return False
    if _TECH_WEAK_RE.search(tl):
        return True
    sl = _TECH_TITLE_NOISE_RE.sub(" ", _tr_lower(summary))
    return bool(_TECH_STRONG_RE.search(sl)) or len(set(_TECH_WEAK_RE.findall(sl))) >= 2


def tech_eligible(article: dict) -> bool:
    return (article.get("category") == "TEKNOLOJİ" and not is_tech_ad(article) and not is_sports(article)
            and has_tech_signal(article.get("title", ""), article.get("summary", "")))


# ---------------------------------------------------------------------------
# Siyasi söz düellosu elemesi (kural tabanlı)
# ---------------------------------------------------------------------------
# Yurt içi siyaset aktörü (parti, parti görevi ya da siyasetçi adı)
_POLITICIAN_RE = re.compile(
    r"\b(?:ak parti|akp\b|chp|mhp|dem parti|iyi parti|yeni parti|zafer partisi|saadet|deva partisi|gelecek partisi|"
    r"yeniden refah|türkiye işçi partisi|büyük birlik|bbp\b|genel başkan|grup başkanvekil|parti sözcüsü|milletvekil|"
    r"erdoğan|özgür özel|özel['’](?:den|e|in)\b|bahçeli|imamoğlu|mansur yavaş|özdağ|dervişoğlu|arıkan|babacan|davutoğlu|"
    r"kılıçdaroğlu|erbakan|bakırhan|hatimoğulları|ömer çelik|muhalefet)"
)
_SPAT_RE = re.compile(
    r"\b(?:iftira\w*|sert (?:tepki|yanıt|cevap|sözler|eleştiri)|yanıt (?:verdi|geldi|gecikmedi)|cevap (?:verdi|geldi|gecikmedi)|"
    r"(?:['’](?:a|e|ya|ye|na|ne)|sözlerine|açıklamalarına|açıklamasına|iddialarına|eleştirilerine) (?:\w+ )?(?:yanıt|cevap|tepki)\b|"
    r"tepki gösterdi|hedef aldı|yüklendi|eleştirdi|topa tuttu|ateş püskür\w*|meydan okudu|haddini (?:bil|aş)\w*|"
    r"hodri meydan|yazıklar olsun)"
)
# Somut olay: başlıkta bunlardan biri (ya da rakam) varsa haber kalır
_CONCRETE_RE = re.compile(
    r"\d|\b(?:karar(?!lı)|yasa\b|yasas|yasay|yasalaş|yasak|kanun|teklif|oylama|onayla|kabul edildi|imzala|resmi gazete|"
    r"seçim sonu|sandık|referandum|gözaltı|tutukla|tutuklu|tahliye|mahkeme|dava|soruşturma|iddianame|savcı|ceza|fezleke|"
    r"dokunulmazlık|istifa|ihraç|disiplin|atama|atandı|görevden|görevine|kayyum|zam\b|zamm|vergi|maaş|emekli|asgari|bütçe|"
    r"faiz|merkez bankası|deprem|olağanüstü|savaş|ateşkes|tatil|saldırı|operasyon|kaza|yangın|çöktü|öldü|hayatını kaybet|"
    r"yaralan)"
)
# Özette yalnız kesinleşmiş olay ifadeleri (tartışma haberleri özette eski davaları anabiliyor)
_CONCRETE_SUMMARY_RE = re.compile(
    r"gözaltına alındı|tutuklandı|tahliye edildi|karar verdi|karara bağlandı|kabul edildi|yasalaştı|resmi gazete'?de yayım|"
    r"istifa etti|ihraç edildi|görevden alındı"
)
# Dış politika tepkisi parti içi/partiler arası düello değildir
_SPAT_FOREIGN_RE = re.compile(
    r"\b(?:israil|gazze|filistin|yunanistan|yunan\b|abd\b|amerika|rusya|ukrayna|iran|irak|suriye|fransa|almanya|ingiltere|"
    r"çin\b|avrupa|nato|trump|netanyahu|putin|kıbrıs|ermenistan)"
)


def is_political_spat(article: dict) -> bool:
    """Yalnız siyasetçiler arası söz düellosu olan haber mi? Son dakika/büyük olay muaf."""
    if exempt(article):
        return False
    title = _tr_lower(article.get("title", ""))
    if not _SPAT_RE.search(title) or not _POLITICIAN_RE.search(title):
        return False
    if _CONCRETE_RE.search(title) or _SPAT_FOREIGN_RE.search(title):
        return False
    return not _CONCRETE_SUMMARY_RE.search(_tr_lower(article.get("summary", "")))


def count_tech_today(today_items: list, today_key: str) -> int:
    """Bugün paylaşılan TEKNOLOJİ sayısı. today_items'ta gün damgası ('d') yoksa bu turda eklenmiş sayılır."""
    n = 0
    for it in today_items or []:
        if isinstance(it, dict) and it.get("category") == "TEKNOLOJİ" and it.get("d", today_key) == today_key:
            n += 1
    return n


def tech_needed(tech_today: int, hour: int | None) -> bool:
    if hour is None:
        return False
    if tech_today <= 0 and hour >= TECH_ZERO_HOUR:
        return True
    return tech_today < MIN_DAILY_TECH and hour >= TECH_ONE_HOUR


def prefer_tech(pool: list, tech_today: int, hour: int | None) -> list | None:
    """Kota devredeyse uygun teknoloji adaylarını (sıra korunur) döner; yoksa/gerekmiyorsa None."""
    if not tech_needed(tech_today, hour):
        return None
    techs = [c for c in pool if tech_eligible(c)]
    return techs or None


# ---------------------------------------------------------------------------
# Kaynak / grup dengesi
# ---------------------------------------------------------------------------
def group_of(source: str) -> str:
    return SOURCE_GROUPS.get(source, "")


def exempt(article: dict) -> bool:
    return bool(article.get("desk_major_event") or article.get("is_breaking") or article.get("breaking"))


def _capped(article: dict, mix_today: dict) -> bool:
    if exempt(article):
        return False
    if mix_today.get("s:" + article.get("source", ""), 0) >= MAX_PER_SOURCE:
        return True
    g = group_of(article.get("source", ""))
    return bool(g) and mix_today.get("g:" + g, 0) >= MAX_PER_GROUP


def apply_limits(pool: list, mix_today: dict | None) -> list:
    """Sınıra takılanları ayıklar; hiç uygun kalmazsa sınırı gevşetip havuzu olduğu gibi döner (yayın kaçmasın)."""
    if not mix_today:
        return pool
    ok = [c for c in pool if not _capped(c, mix_today)]
    if ok:
        return ok
    print("[KAYNAK DENGESİ] Tüm adaylar sınırda; sınır bu tur için gevşetildi.")
    return pool


def mix_for_day(data: dict, day_key: str) -> dict:
    return dict((data.get("source_mix") or {}).get(day_key, {}))


def record(data: dict, article: dict, day_key: str) -> None:
    """Yayınlanan haberi gün sayacına işler; son 3 günü tutar."""
    mix = data.setdefault("source_mix", {})
    day = mix.setdefault(day_key, {})
    k = "s:" + article.get("source", "")
    day[k] = day.get(k, 0) + 1
    g = group_of(article.get("source", ""))
    if g:
        day["g:" + g] = day.get("g:" + g, 0) + 1
    for old in sorted(mix.keys())[:-MIX_DAYS]:
        mix.pop(old, None)
