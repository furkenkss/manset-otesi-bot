# -*- coding: utf-8 -*-
"""
Yerel haber önceliği (kullanıcı isteği 21.12.2026: "dünyadan haberler minimuma, sürekli yerel haber dönsün").

- Haber, kategorisinden bağımsız olarak başlık (+ gerekirse özet) üzerinden "dış haber" mi "yerel" mi diye ayrılır.
  RSS kategorisi yetmiyor: GÜNDEM/EKONOMİ akışlarından da "Rusya'da yangın", "İran'dan ABD'ye uyarı" gibi dış haberler geliyor.
- Türkiye'yi doğrudan ilgilendiren dış haber ("Erdoğan Putin ile görüştü", "Türkiye'den Gazze'ye yardım") yereldir.
- Seçimde yerel aday varsa dış haber hiç seçilmez; yalnız uygun yerel haber kalmazsa (yayın kaçmasın diye) dış habere düşülür.
  Günde en çok MAX_DAILY_WORLD dış haber bu yedekle de aşılmaz (yine de başka aday yoksa tempo için gevşer).
- Son dakika/büyük olay (deprem ≥6.5 vb.) bu kuraldan muaftır; bot.py'deki pick_breaking_article dış haberde yalnız
  "çok büyük" olaya izin verir.
Ağ çağrısı yok, Gemini harcamaz.
"""
from __future__ import annotations

import re

MAX_DAILY_WORLD = 2
LOCAL_SCORE_BONUS = 20
WORLD_SCORE_PENALTY = 45
HOT_SCORE_BONUS = 62  # yerel (20) + GÜNDEM kategorisi (22) + olay haberi (20): kaza haberiyle eşit başlar
MAX_DAILY_HOT = 4   # öne alınan savaş haberi (is_hot); dolunca olağan dış haber kuralı geçerli

# 81 il (kelime başı, ek serbest: "İstanbul'da", "Konya'nın"). Başka anlamı olan il adları (ağrı, tokat, ordu, batman,
# van, aydın, uşak, kars, muş) yalnız kesme işaretiyle ya da "-lı/-li" ekiyle il sayılır ("İsrail ordusu" yerel değil).
_ILLER = (
    "adana adıyaman afyon amasya ankara antalya artvin balıkesir bilecik bingöl bitlis bolu burdur bursa "
    "çanakkale çankırı çorum denizli diyarbakır edirne elazığ erzincan erzurum eskişehir gaziantep giresun gümüşhane "
    "hakkari hatay ısparta mersin istanbul izmir kastamonu kayseri kırklareli kırşehir kocaeli konya kütahya "
    "malatya manisa kahramanmaraş mardin muğla nevşehir niğde rize sakarya samsun siirt sinop sivas tekirdağ "
    "trabzon tunceli şanlıurfa yozgat zonguldak aksaray bayburt karaman kırıkkale şırnak "
    "bartın ardahan iğdır yalova karabük kilis osmaniye düzce"
).split()
_ILLER_BELIRSIZ = "ağrı tokat ordu batman van aydın uşak kars muş".split()

# Yalnız Türkiye'ye özgü işaretler. "bakan", "meclis", "cumhurbaşkanı", "merkez bankası", "ordu" gibi dış haberde de
# geçen kelimeler bilinçli olarak yok (yoksa "ABD Dışişleri Bakanı" yerel sayılırdı).
_LOCAL_PATTERNS = [re.escape(i) for i in _ILLER] + [
    re.escape(i) + r"(?:['’]|l[ıiuü])" for i in _ILLER_BELIRSIZ
] + [
    r"türkiye", r"türk\b", r"türkler", r"tbmm", r"erdoğan", r"chp\b", r"akp\b", r"ak parti", r"mhp\b", r"dem parti",
    r"iyi parti", r"tcmb", r"asgari ücret", r"emekli", r"sgk\b", r"meb\b", r"ösym", r"yks\b", r"kpss", r"afad",
    r"kandilli", r"belediye", r"valilik", r"valisi", r"kaymakam", r"muhtar", r"jandarma", r"emniyet müdürlüğü",
    r"resmi gazete", r"tüik", r"bist\b", r"borsa istanbul", r"türk lirası", r"togg", r"diyanet", r"yargıtay",
    r"danıştay", r"anayasa mahkemesi", r"başsavcılı", r"mit\b", r"tsk\b", r"msb\b", r"rtük", r"bddk", r"epdk",
    r"btk\b", r"thy\b", r"türk hava yolları", r"kktc", r"imamoğlu", r"bahçeli", r"özgür özel", r"mansur yavaş",
    r"hakan fidan", r"mehmet şimşek", r"yerlikaya", r"yılmaz tunç", r"yaşar güler", r"\bsavcılık",
]

_FOREIGN_TERMS = [
    # Ülke/bölge
    "re:abd\\b", "amerika", "rusya", "re:çin(?:\\b|['’]|li)", "ukrayna", "israil", "gazze", "filistin", "batı şeria", "iran", "irak", "suriye",
    "lübnan", "almanya", "fransa", "ingiltere", "birleşik krallık", "italya", "ispanya", "yunanistan", "hindistan",
    "pakistan", "afganistan", "re:mısır(?:['’]|lı)", "venezuela", "kanada", "meksika", "brezilya", "arjantin", "güney kore",
    "kuzey kore", "tayvan", "endonezya", "filipinler", "japonya", "suudi", "yemen", "husi", "katar", "birleşik arap",
    "bae", "ürdün", "libya", "sudan", "somali", "etiyopya", "nijerya", "güney afrika", "polonya", "macaristan",
    "romanya", "bulgaristan", "sırbistan", "hollanda", "belçika", "isveç", "norveç", "finlandiya", "danimarka",
    "avusturya", "isviçre", "portekiz", "avustralya", "yeni zelanda", "tayland", "vietnam", "myanmar", "bangladeş",
    "kolombiya", "şili", "peru", "küba", "ermenistan", "gürcistan", "kazakistan", "özbekistan", "azerbaycan",
    "türkmenistan", "avrupa birliği", "ab'", "birleşmiş milletler", "bm'", "nato", "dünya bankası", "imf",
    # Şehir/kurum/kişi
    "beyaz saray", "kremlin", "pentagon", "washington", "moskova", "londra", "paris", "berlin", "tahran", "kudüs",
    "tel aviv", "kiev", "kyiv", "pekin", "brüksel", "trump", "putin", "zelenski", "netanyahu", "macron", "re:merz\\b",
    "starmer", "biden", "şi cinping", "xi jinping", "hamas", "hizbullah", "sarı yelek", "senato", "re:fed\\b", "ecb",
]


def _tr_lower(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


_B = r"(?<![\wçğıöşü])"
_LOCAL_RE = re.compile(_B + "(?:" + "|".join(sorted(_LOCAL_PATTERNS, key=len, reverse=True)) + ")")
_FOREIGN_RE = re.compile(_B + "(?:" + "|".join(t[3:] if t.startswith("re:") else re.escape(t) for t in _FOREIGN_TERMS) + ")")
# "ab"/"bm" tek başına: yalnız kelime olarak (abdal/bmw yanlış eşleşmesin)
_FOREIGN_SHORT_RE = re.compile(_B + r"(?:ab|bm|ab\s*komisyonu)(?![\wçğıöşü])")


# Zayıf yerel işaretler: dış haberde de geçebilir, bu yüzden yalnız başlıkta dış işaret YOKSA yerel sayılır
# ("İçişleri Bakanlığından deprem bölgesine..." yerel; "Rusya İçişleri Bakanlığı..." dış).
_WEAK_LOCAL_RE = re.compile(_B + r"(?:bakanlığ|bakanı|cumhurbaşkan|meclis|merkez bankası|polis|vatandaş|deprem bölgesi|"
                            r"ilçe|mahalle|mahkeme|savcı|tutuklan|gözaltı|okul|öğrenci|hastane|zam\b|zamm|maaş|kira|"
                            r"akaryakıt|benzin|motorin|doğalgaz|elektrik|memur|esnaf|çiftçi|şehit|operasyon)")


def _local_hits(text: str) -> int:
    return len(_LOCAL_RE.findall(text))


def _foreign_hits(text: str) -> int:
    return len(_FOREIGN_RE.findall(text)) + len(_FOREIGN_SHORT_RE.findall(text))


def classify(article: dict) -> str:
    """'local' | 'world' | 'neutral'. Başlık önceliklidir; başlıkta işaret yoksa özete bakılır."""
    title = _tr_lower(article.get("title_orig") or article.get("title", ""))
    for text in (title, _tr_lower(article.get("summary") or article.get("sum") or "")[:300]):
        loc = _local_hits(text)
        frn = _foreign_hits(text)
        if loc:
            return "local"   # Türkiye'yi ilgilendiren dış haber de yereldir
        if frn:
            return "world"
        if _WEAK_LOCAL_RE.search(text):
            return "local"
    return "world" if article.get("category") == "DÜNYA" else "neutral"


_PROVINCE_RE = re.compile(_B + "(?:" + "|".join([re.escape(i) for i in _ILLER]
                                                  + [re.escape(i) + r"(?:['’]|l[ıiuü])" for i in _ILLER_BELIRSIZ]) + ")")


def is_domestic(title: str, summary: str = "") -> bool:
    """Başlıkta il adı var, başlık ve özette dış işaret yok."""
    t = _tr_lower(title)
    return bool(_PROVINCE_RE.search(t)) and not _foreign_hits(f"{t} {_tr_lower(summary)[:300]}")


def is_world(article: dict) -> bool:
    return classify(article) == "world"


# İran ile ABD/İsrail savaşı okurun önem verdiği konudur (furkan 2.01.2027: "bu tip haberler önemli"): yerel habere
# elenmez. İran'ın başka haberleri (maç, deprem, eser iadesi) buraya girmez.
_IRAN_RE = re.compile(_B + r"(?:iran|tahran|devrim muhafız|hürmüz)")
_RIVAL_RE = re.compile(_B + r"(?:abd(?![a-zçğıöşü])|amerika|trump|beyaz saray|pentagon|centcom|israil|netanyahu|tel aviv)")
_WAR_RE = re.compile(_B + r"(?:savaş|saldır|füze|bomba|vurdu|vuruldu|abluka|ateşkes|misilleme|nükleer|uranyum|müzakere|"
                     r"tehdit|uyarı|operasyon|hava harekat|askeri|ordu|gemi|donanma|imha|iha\b|siha\b|yaptırım|hürmüz)")
_NOT_WAR_RE = re.compile(_B + r"(?:maç|futbol|basketbol|voleybol|milli takım|dünya kupası|deprem)")


def is_hot(article: dict) -> bool:
    title = _tr_lower(article.get("title_orig") or article.get("title", ""))
    text = f"{title} {_tr_lower(article.get('summary') or article.get('sum') or '')[:300]}"
    return bool(_IRAN_RE.search(title) and _RIVAL_RE.search(text) and _WAR_RE.search(text)) and not _NOT_WAR_RE.search(title)


def count_hot_today(today_items: list, today_key: str) -> int:
    return sum(1 for it in today_items or [] if isinstance(it, dict) and it.get("d", today_key) == today_key and is_hot(it))


def _is_odd(article: dict) -> bool:
    # İlginç haber masası (odd_news): çoğu yurtdışından gelir; yerel öncelik cezası/elemesi uygulanmaz
    return (article or {}).get("category") == "İLGİNÇ"


def score_adjust(article: dict) -> int:
    if _is_odd(article):
        return 0
    if is_hot(article):
        return HOT_SCORE_BONUS
    c = classify(article)
    if c == "local":
        return LOCAL_SCORE_BONUS
    if c == "world":
        return -WORLD_SCORE_PENALTY
    return 0


def count_world_today(today_items: list, today_key: str) -> int:
    n = 0
    for it in today_items or []:
        if isinstance(it, dict) and it.get("d", today_key) == today_key and not _is_odd(it) and is_world(it):
            n += 1
    return n


def exempt(article: dict) -> bool:
    return bool(article.get("desk_major_event") or article.get("is_breaking") or article.get("breaking") or _is_odd(article))


def prefer_local(pool: list, world_today: int = 0, hot_today: int = 0) -> list:
    """Yerel/nötr aday varsa dış haberleri havuzdan çıkarır (sıra korunur). Hiç kalmazsa havuz aynen döner:
    yayın kaçmasın. Günlük dış haber sınırı dolmuşsa bunu ayrıca loglar."""
    keep = [c for c in pool if exempt(c) or not is_world(c) or (hot_today < MAX_DAILY_HOT and is_hot(c))]
    hot = [c for c in pool if is_hot(c)]
    if hot:
        print(f"[SAVAŞ GÜNDEMİ] {len(hot)} aday, bugün {hot_today}/{MAX_DAILY_HOT} paylaşıldı. İlki: {str(hot[0].get('title'))[:80]}")
    if keep:
        if len(keep) < len(pool):
            print(f"[YEREL ÖNCELİK] {len(pool) - len(keep)} dış haber adayı geri plana alındı (bugün {world_today} dış haber).")
        return keep
    if world_today >= MAX_DAILY_WORLD:
        print(f"[YEREL ÖNCELİK] Yerel aday yok; günlük dış haber sınırı ({MAX_DAILY_WORLD}) dolu ama yayın kaçmasın diye gevşetildi.")
    else:
        print("[YEREL ÖNCELİK] Yerel aday yok; dış habere düşüldü.")
    return pool
