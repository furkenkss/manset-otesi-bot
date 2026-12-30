"""Kar tatili duyurusu Reels'i (furkan 30.12.2026): valilik/kaymakamlık okulları tatil eder etmez il/ilçe ve gün.

Acil tarayıcı (econ_flash_scan.yml, 5 dk) RSS başlık + özetinden KESİN açıklamayı yakalar (`scan`) ve ana botu
`mode=kar_tatili` ile acil şeritte başlatır; video `bot.run_kar_tatili` ile üretilir (sahne_reels) ve son denetimden geçer.
Paylaşım koşulu: "tatil edildi / ara verildi" + 1. kademe kaynakta resmî makam (valilik, kaymakamlık, MEB) ya da en az
2 kaynak (biri 1. kademe). Soru, beklenti, tahmin, eski yıl/gün, taşımalı ya da tek kademeye özel tatil sayılmaz. İl,
ilçe ve gün metinde yazmıyorsa paylaşılmaz. YALNIZ hava kaynaklı tatil: deprem tatili normal haber akışında kalır.
Durum: posted.json > kar_tatili {ilan: {gün: {il: [ilçe]}}, video: {paylaşım günü: sayı}, son: zaman, deneme: {...}}.
Modül hafif kalır (tarayıcı pillow kurmaz): yalnız standart kütüphane + acil_tarama.
"""
from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta

import acil_tarama
from acil_tarama import TR_TZ, low

STATE_KEY = "kar_tatili"
TITLE = "ACİL • kar_tatili"
FRESH_HOURS = 18
MAX_DAILY = 4               # günde en çok bu kadar kar tatili videosu (ilk + güncellemeler)
MIN_GAP_MIN = 30            # güncelleme videoları arası: kısa sürede açıklayan iller tek videoda birleşir
MAX_TRIES = 3               # aynı il kümesi denetime/kurala takılırsa en çok bu kadar tur
DISPATCH_GAP_MIN = 10
MAX_DISPATCH_6H = 8
ROWS_PER_PAGE = 4
MAX_PAGES = 10              # Reels 90 sn sınırı; sığmayan iller güncelleme videosuna kalır (kesilmez)
PAGE_SEC = 6
FOLLOW = "Tatil haberlerini kaçırmamak için takip et"

PROVINCES = (
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya", "Ardahan", "Artvin", "Aydın",
    "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik", "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale",
    "Çankırı", "Çorum", "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir",
    "Gaziantep", "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Iğdır", "Isparta", "İstanbul", "İzmir", "Kahramanmaraş",
    "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri", "Kilis", "Kırıkkale", "Kırklareli", "Kırşehir", "Kocaeli",
    "Konya", "Kütahya", "Malatya", "Manisa", "Mardin", "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu", "Osmaniye",
    "Rize", "Sakarya", "Samsun", "Siirt", "Sinop", "Sivas", "Şanlıurfa", "Şırnak", "Tekirdağ", "Tokat", "Trabzon",
    "Tunceli", "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak")
MONTHS = ("ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık")
DAYS = ("pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar")
MONTHS_T = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
DAYS_T = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")

_PLOW = {low(p): p for p in PROVINCES}
_PALT = "|".join(sorted(map(re.escape, _PLOW), key=len, reverse=True))
# "Van", "Ordu", "Muş" gibi adlar: yalnız kesme işaretli ek, "Valiliği/Valisi" ya da bunlara bağlanan listede il sayılır
_PROV_RE = re.compile(rf"\b((?:(?:{_PALT})(?:\s*,\s*|\s+ve\s+|\s+ile\s+))*(?:{_PALT}))(?='|\s+(?:valiliğ|valisi|il genelinde))")

_WEATHER_RE = re.compile(r"\bkar\b|\bkar(?:ın|da|dan|lı)\b|kar yağışı|buzlanma|\bbuz\b|\bdon\b|\btipi\b|hava (?:koşul|şart|muhalefet)|"
                         r"olumsuz hava|yoğun yağış|sağanak|fırtına|\bsel\b")
_SNOW_RE = re.compile(r"\bkar\b|\bkar(?:ın|da|dan|lı)\b|kar yağışı|buz|\btipi\b|\bdon\b")
_SCHOOL_RE = re.compile(r"okul|eğitim|\bders|öğretim")
_DECL_RE = re.compile(
    r"tatil (?:edildi|edilmiştir|ilan edildi)|tatil edildiği|tatil edildiğini|ara verildi|ara verilmiştir|ara verildiği|"
    r"tatil olduğunu (?:açıkladı|duyurdu|bildirdi)|okullar(?:da)? (?:(?:yarın|bugün) )?tatil(?=\s*(?:$|[.!:;,|]|-\s))")
# Başlıkta ya da açıklama cümlesinde kesinlik bozan ifadeler
_SOFT_RE = re.compile(
    r"\?|\bm[ıiuü](?:dır|dir|sunuz)?\b|tahmin|beklen|olabilir|ihtimal|olacak|edilecek|verilecek|açıklanacak|ne zaman|"
    r"\bhangi\b|gözler|son durum|iddia|talep|istedi|bekliyor|\bdün\b")
_REJECT_RE = re.compile(
    r"deprem|tatil edilmedi|ara verilmedi|tatil (?:yok|değil)|yalanla|asılsız|gerçek dışı|sahte|geçen yıl|geçen sene|"
    r"geçtiğimiz (?:yıl|sene)|yıl önce")
_OFFICIAL_RE = re.compile(r"valili[kğ]|\bvali(?:si)?\b|kaymakam|milli eğitim bakanlığı|\bmeb\b")
_PARTIAL_RE = re.compile(r"ilçe|\bköy|belde|mahalle|yüksek kesim|bazı okul|hariç")
_WHOLE_RE = re.compile(r"il genelinde(?:ki)?\b|(?:tüm|bütün) ilçe|merkez ve (?:tüm |bütün )?ilçelerde|"
                       r"il merkezi ve (?:tüm |bütün )?ilçelerinde")
_DISTRICT_RE = re.compile(r"((?:[A-ZÇĞİÖŞÜ][a-zçğıöşü]+(?:\s*,\s*|\s+ve\s+|\s+ile\s+|\s+))+)(?:merkez )?ilçe(?:si|leri)")
# İlçe adı yerine geçebilecek sözcükler (cümle başı büyük harfleri)
_NOT_DISTRICT = {low(w) for w in (
    "Kar Yoğun Okul Okullar Okullarda Eğitim Eğitime Tatil Ara Son Dakika Valilik Valiliği Vali Kaymakam Kaymakamlık "
    "Kaymakamlığı Yarın Bugün Bazı Tüm Bütün Diğer Bu İl Ayrıca Buna Göre Nedeniyle Yağışı Hava Olumsuz Buzlanma Tipi "
    "Açıklamada Ancak Öte Yandan İki Üç Dört Beş Altı Yedi Sekiz Dokuz On Merkezde İlçe Yüksek Haber Kentte Kentin "
    "Bölgede Aralık Ocak Şubat Mart Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar Günü").split()}


def _norm(text: str) -> str:
    return (text or "").replace("’", "'").replace("‘", "'")


def _sentences(text: str) -> list:
    return [s.strip() for s in re.split(r"(?<=[.!?;])\s+(?=[A-ZÇĞİÖŞÜ\"'])|\s+\|\s+", _norm(text)) if s.strip()]


def provinces_in(text: str) -> list:
    out = []
    for m in _PROV_RE.finditer(low(_norm(text))):
        out += [_PLOW[x] for x in re.findall(rf"\b(?:{_PALT})\b", m.group(1))]
    return list(dict.fromkeys(out))


def districts_in(sentence: str) -> list:
    out = []
    for m in _DISTRICT_RE.finditer(_norm(sentence)):
        names = []
        for part in re.split(r"\s*,\s*|\s+ve\s+|\s+ile\s+", m.group(1).strip()):
            words = [w for w in part.split() if low(w) not in _NOT_DISTRICT]
            if words:
                names.append(words[-1])
        out += [n for n in names if low(n) not in _PLOW or low(n) in ("aydın", "ordu")]
    return list(dict.fromkeys(out))


def _levels_limited(t: str) -> bool:
    """Yalnız bir-iki kademe (ör. anaokulu ve ilkokul) tatilse "okullar tatil" denemez."""
    found = sum(bool(re.search(rx, t)) for rx in (r"anaokul|okul öncesi", r"ilkokul|\bilk\b", r"ortaokul|\borta\b", r"lise"))
    return 0 < found < 3 and "tüm okul" not in t


def _restricted(sentence: str) -> bool:
    """Herkese tatil değil: taşımalı eğitim, yalnız köy/kademe, yalnız üniversite."""
    s = low(sentence)
    return bool(_SCHOOL_RE.search(s) and (re.search(r"taşımalı|sadece|yalnız(?:ca)?\b", s) or _levels_limited(s))) \
        or ("üniversite" in s and "okul" not in s)


def _resolve_days(texts: list, pub: date) -> list:
    """Metindeki tatil günü/günleri. Gün yazmıyorsa, çelişiyorsa ya da geçmişse []."""
    t = " ".join(low(x) for x in texts)
    explicit, mon = [], "|".join(MONTHS)

    def add(day, month, year=None):
        y = int(year) if year else pub.year + (1 if pub.month == 12 and month == 1 else 0)
        try:
            explicit.append(date(y, month, int(day)))
        except ValueError:
            explicit.append(date.min)

    for m in re.finditer(rf"\b(\d{{1,2}})(?:\s*(?:-|ve|ile)\s*(\d{{1,2}}))?\s+({mon})(?:\s+(\d{{4}}))?", t):
        for d in (m.group(1), m.group(2)):
            if d:
                add(d, MONTHS.index(m.group(3)) + 1, m.group(4))
    for m in re.finditer(r"\b(\d{1,2})[./](\d{1,2})[./](20\d\d)\b", t):
        add(m.group(1), int(m.group(2)), m.group(3))
    weekdays = [DAYS.index(w) for w in re.findall(rf"\b({'|'.join(DAYS)}) günü", t)]
    rel = []
    if re.search(r"\byarın\b", t):
        rel.append(pub + timedelta(days=1))
        if re.search(r"\bbugün ve yarın\b", t):
            rel.insert(0, pub)
    elif re.search(r"\bbugün\b", t):
        rel.append(pub)
    if explicit:
        days = explicit
        if (weekdays and not any(d != date.min and d.weekday() in weekdays for d in days)) or (rel and not set(rel) & set(days)):
            return []
    elif weekdays:
        days = [pub + timedelta(days=(w - pub.weekday()) % 7) for w in weekdays]
        if rel and not set(rel) & set(days):
            return []
    else:
        days = rel
    if any(not 0 <= (d - pub).days <= 4 for d in days):
        return []
    return sorted(set(days))


def parse(item: dict) -> list:
    """Haberdeki kesin tatil açıklamaları: {il, gun, ilceler, tam, kismi, resmi, yarim, kar, source, tier}."""
    title, summary = _norm(item.get("title", "")), _norm(item.get("summary", ""))
    full = low(f"{title}. {summary}")
    ts = item.get("pub_ts")
    if not ts or "?" in title or _SOFT_RE.search(low(title)) or _REJECT_RE.search(full) or not _WEATHER_RE.search(full):
        return []
    pub = datetime.fromtimestamp(ts, TR_TZ).date()
    if any(int(y) not in (pub.year, pub.year + 1) for y in re.findall(r"\b(20\d\d)\b", full)):
        return []
    if any(_restricted(x) for x in _sentences(title) + _sentences(summary)):
        return []
    title_provs = provinces_in(title)
    found: dict = {}
    declaring = []
    for sent in _sentences(title) + _sentences(summary):
        s = low(sent)
        if not _DECL_RE.search(s) or not _SCHOOL_RE.search(s) or _SOFT_RE.search(s):
            continue
        own = provinces_in(sent)
        provs = own or (title_provs if len(title_provs) == 1 else [])
        # il adı geçmeyen cümlede "Mengen'de" gibi il olmayan yer: il geneli sayılmaz
        place = not own and bool(re.search(r"\b[A-ZÇĞİÖŞÜ][a-zçğıöşü]+'[dt][ae]\b", sent))
        declaring.append(sent)  # gün, il adı geçmeyen açıklama cümlesinde olabilir
        if not provs:
            if not _WHOLE_RE.search(s) and (_PARTIAL_RE.search(s) or place):  # hangi ilin ilçesi belli değil
                for il in title_provs:
                    found.setdefault(il, {"ilceler": [], "tam": False, "kismi": False})["kismi"] = True
            continue
        whole = bool(_WHOLE_RE.search(s))
        partial = not whole and (place or bool(_PARTIAL_RE.search(s)))
        if len(provs) > 1 and districts_in(sent):  # "Bolu'da il genelinde, Düzce'nin X ilçesinde": hangisi belirsiz
            whole, partial = False, True
        names = districts_in(sent) if partial and len(provs) == 1 and "hariç" not in s else []
        for il in provs:
            f = found.setdefault(il, {"ilceler": [], "tam": False, "kismi": False})
            f["tam"] |= whole
            f["kismi"] |= partial
            f["ilceler"] += [n for n in names if n not in f["ilceler"]]
    if not found:
        return []
    days = _resolve_days(declaring + [title], pub)
    official = bool(_OFFICIAL_RE.search(full))
    half = bool(re.search(r"öğleden sonra|yarım gün", " ".join(map(low, declaring))))
    return [dict(f, il=il, gun=d.isoformat(), resmi=official, yarim=half, kar=bool(_SNOW_RE.search(full)),
                 makam=_authority(full, il, f["ilceler"]) if official else "", source=item.get("source", ""),
                 tier=item.get("tier", 2))
            for il, f in found.items() for d in days]


def _authority(full: str, il: str, ilceler: list) -> str:
    if re.search(r"valili[kğ]|\bvali(?:si)?\b", full):
        return f"{il} Valiliği"
    if "kaymakam" in full:
        return f"{ilceler[0]} Kaymakamlığı" if len(ilceler) == 1 else f"{il} kaymakamlıkları"
    return "Millî Eğitim Bakanlığı"


def still_valid(day: str, half: bool, now_tr: datetime) -> bool:
    """Geçmiş gün paylaşılmaz; bugünün tatili öğleden sonra artık haber değildir."""
    d = date.fromisoformat(day)
    return d > now_tr.date() or (d == now_tr.date() and now_tr.hour < (15 if half else 11))


def confirmed(items: list, now_tr: datetime) -> list:
    """Doğrulanmış (il, gün) tatilleri: {il, gun, ilceler, tam, yarim, kar, makam, sources}."""
    groups: dict = {}
    for it in items:
        age = (now_tr.timestamp() - it["pub_ts"]) / 3600 if it.get("pub_ts") else None
        if age is None or not -acil_tarama.FUTURE_MINUTES / 60 <= age <= FRESH_HOURS or it.get("lang", "tr") != "tr":
            continue
        for d in parse(it):
            if still_valid(d["gun"], d["yarim"], now_tr):
                groups.setdefault((d["gun"], d["il"]), []).append(d)
    out = []
    for (gun, il), ds in sorted(groups.items(), key=lambda g: (g[0][0], PROVINCES.index(g[0][1]))):
        official = any(d["resmi"] and d["tier"] == 1 for d in ds)
        if not official and not (len({d["source"] for d in ds}) >= 2 and any(d["tier"] == 1 for d in ds)):
            continue
        whole = any(d["tam"] for d in ds)
        ilceler = [] if whole else list(dict.fromkeys(n for d in ds for n in d["ilceler"]))
        if not whole and not ilceler and any(d["kismi"] for d in ds):
            continue  # "bazı ilçelerde" deniyor ama ad yok: il geneli sanılmasın
        out.append({"il": il, "gun": gun, "ilceler": ilceler, "tam": whole,
                    "yarim": all(d["yarim"] for d in ds), "kar": any(d["kar"] for d in ds),
                    "makam": next((d["makam"] for d in ds if d["makam"]), ""),
                    "sources": sorted({d["source"] for d in ds})})
    return out


# ---------------------------------------------------------------- durum
def shared(data: dict, gun: str, il: str) -> bool:
    return il in (((data.get(STATE_KEY) or {}).get("ilan") or {}).get(gun) or {})


def pending(items: list, data: dict, now_tr: datetime) -> list:
    return [t for t in confirmed(items, now_tr) if not shared(data, t["gun"], t["il"])]


def _signature(todo: list) -> str:
    return ",".join(f"{t['gun'][5:]}:{t['il']}" for t in todo)[:200]


def limit_reason(data: dict, todo: list, now_tr: datetime) -> str:
    st = data.get(STATE_KEY) or {}
    day = now_tr.strftime("%Y-%m-%d")
    if (st.get("video") or {}).get(day, 0) >= MAX_DAILY:
        return f"günlük {MAX_DAILY} kar tatili videosu sınırı doldu"
    if now_tr.timestamp() - float(st.get("son", 0)) < MIN_GAP_MIN * 60:
        return f"son kar tatili videosu {MIN_GAP_MIN} dk dolmadı (yeni iller birleşecek)"
    if (st.get("deneme") or {}).get(_signature(todo), 0) >= MAX_TRIES:
        return f"aynı iller {MAX_TRIES} kez denendi, yayınlanamadı"
    return ""


def note_try(data: dict, todo: list) -> None:
    st = data.setdefault(STATE_KEY, {})
    sig = _signature(todo)
    st["deneme"] = {**dict(list((st.get("deneme") or {}).items())[-10:]), sig: (st.get("deneme") or {}).get(sig, 0) + 1}


def undo_try(data: dict, todo: list) -> None:
    tries = (data.get(STATE_KEY) or {}).get("deneme") or {}
    if tries.get(_signature(todo)):
        tries[_signature(todo)] -= 1


def mark_done(data: dict, done: list, now_tr: datetime) -> None:
    st = data.setdefault(STATE_KEY, {})
    ilan = st.setdefault("ilan", {})
    for t in done:
        ilan.setdefault(t["gun"], {})[t["il"]] = t["ilceler"]
    day = now_tr.strftime("%Y-%m-%d")
    st["video"] = {day: (st.get("video") or {}).get(day, 0) + 1}
    st["son"] = now_tr.timestamp()
    cutoff = (now_tr.date() - timedelta(days=5)).isoformat()
    for k in [k for k in ilan if k < cutoff]:
        ilan.pop(k)


def blocks_normal_flow(title: str, summary: str, pub_ts: float, data: dict) -> bool:
    """Normal haber akışı bu haberi atlamalı mı? Kesin kar tatili açıklaması yalnız bu yoldan çıkar; paylaşılmış
    illerin tatiliyle ilgili diğer haberler de ikinci kez paylaşılmaz."""
    item = {"title": title, "summary": summary, "pub_ts": pub_ts}
    if parse(item):
        return True
    full = low(_norm(f"{title}. {summary}"))
    ilan = (data.get(STATE_KEY) or {}).get("ilan") or {}
    if not ilan or "deprem" in full or "tatil" not in full and not _DECL_RE.search(full) or not _SCHOOL_RE.search(full):
        return False
    day = datetime.fromtimestamp(pub_ts, TR_TZ).date() if pub_ts else datetime.now(TR_TZ).date()
    done = {il for gun, m in ilan.items() if gun >= day.isoformat() for il in m}
    provs = provinces_in(f"{title}. {summary}")
    return bool(provs) and set(provs) <= done


# ---------------------------------------------------------------- video ve açıklama
def date_tr(gun: str) -> str:
    d = date.fromisoformat(gun)
    return f"{d.day} {MONTHS_T[d.month - 1]} {DAYS_T[d.weekday()]}"


def _upper(s: str) -> str:
    return s.replace("i", "İ").upper()


def _rows(t: dict) -> list:
    """İl satırları; ilçe listesi sığacak parçalara bölünür (hiçbir ad atılmaz)."""
    half = " (öğleden sonra)" if t["yarim"] else ""
    if not t["ilceler"]:
        return [(t["il"], ("il geneli" if t["tam"] else "okullar tatil") + half)]
    chunks = [""]
    for name in t["ilceler"]:
        if chunks[-1] and len(chunks[-1]) + len(name) + 2 > 24:
            chunks.append(name)
        else:
            chunks[-1] = f"{chunks[-1]}, {name}" if chunks[-1] else name
    return [(t["il"], c) for c in chunks]


def _source_line(rows: list, limit: int = 0) -> str:
    """"Kaynak: Bolu Valiliği" / "Kaynak: Bolu, Sivas valilikleri • ...". limit: videodaki tek satıra sığacak uzunluk."""
    names = list(dict.fromkeys(n for t in rows for n in ([t["makam"]] if t["makam"] else t["sources"])))
    gov = [n[:-len(" Valiliği")] for n in names if n.endswith(" Valiliği")]
    if len(gov) > 1:
        names = [f"{', '.join(gov)} valilikleri"] + [n for n in names if not n.endswith(" Valiliği")]
    line = "Kaynak: " + " • ".join(names)
    if not limit or len(line) <= limit:
        return line
    rest = list(dict.fromkeys(s for t in rows if not t["makam"] for s in t["sources"]))
    return "Kaynak: valilik açıklamaları" + (" • " + ", ".join(rest) if rest else "")


def content(todo: list, update: bool) -> dict | None:
    """Sahne içeriği + açıklama. Dönen "iller": bu videoya sığanlar (kalanı sonraki güncellemede)."""
    if not todo:
        return None
    label = "KAR TATİLİ" if any(t["kar"] for t in todo) else "OKULLAR TATİL"
    pages, used = [], []
    for gun in sorted({t["gun"] for t in todo}):
        page: list = []
        for t in (x for x in todo if x["gun"] == gun):
            rows = [(t, r) for r in _rows(t)]
            if page and len(rows) <= ROWS_PER_PAGE < len(page) + len(rows):  # ilin ilçeleri sayfalara bölünmesin
                pages.append((gun, page))
                page = []
            if len(pages) + (len(page) + len(rows) - 1) // ROWS_PER_PAGE + 1 > MAX_PAGES:
                break
            page += rows
            used.append(t)
            while len(page) > ROWS_PER_PAGE:
                pages.append((gun, page[:ROWS_PER_PAGE]))
                page = page[ROWS_PER_PAGE:]
        if page:
            pages.append((gun, page))
    scenes = []
    for gun, page in pages:
        d = date.fromisoformat(gun)
        scenes.append({"kicker": label + (" • YENİ İLLER" if update else ""), "big": _upper(f"{d.day} {MONTHS_T[d.month - 1]}"),
                       "head": f"{DAYS_T[d.weekday()]}: okullar tatil", "rows": [r for _t, r in page],
                       "source": _source_line([t for t, _r in page], 75)})
    days = sorted({t["gun"] for t in used})
    name = "Kar tatili" if label == "KAR TATİLİ" else "Okullar tatil"
    head = (f"{name}{' güncellemesi' if update else ''}, {', '.join(date_tr(g) for g in days)}: "
            + ", ".join(dict.fromkeys(t["il"] for t in used)))
    blocks = []
    for gun in days:
        lines = [f"• {t['il']}" + (f": {', '.join(t['ilceler'])}" if t["ilceler"] else " (il geneli)" if t["tam"] else "")
                 + (" (öğleden sonra)" if t["yarim"] else "") for t in used if t["gun"] == gun]
        blocks.append(f"{date_tr(gun)} günü okulların tatil edildiği yerler:\n" + "\n".join(lines))
    caption = (f"{head}\n\n{FOLLOW}.\n\n" + "\n\n".join(blocks) + f"\n\n{_source_line(used)}\n\n@manset.otesi\n"
               "#kartatili #okullartatil #gündem")
    summary = " ".join(f"{date_tr(t['gun'])}: {t['il']} {', '.join(t['ilceler'])} okullar tatil." for t in used)
    return {"scenes": scenes, "caption": caption, "outro": "Tatil haberleri için takip et", "iller": used,
            "article": {"title": head, "summary": summary, "category": "GÜNDEM", "tekrar_muaf": True}}


def fetch_items() -> list:
    """Botun video turunda ve tarayıcıda okunan akışlar (GÜNDEM + EKONOMİ)."""
    import econ_flash
    return acil_tarama.fetch_items(econ_flash.rss_sources(), limit=30)


# ---------------------------------------------------------------- tarayıcı
def scan(items: list, posted: dict, dry: bool) -> bool:
    now_ts, now_tr = time.time(), datetime.now(TR_TZ)
    todo = pending(items, posted, now_tr)
    if not todo:
        print("Yeni kar tatili açıklaması yok.")
        return False
    print("KAR TATİLİ: " + ", ".join(f"{t['il']} {t['gun']} ({', '.join(t['sources'])})" for t in todo))
    why = acil_tarama.blocked_reason(posted, now_tr) or limit_reason(posted, todo, now_tr)
    if why:
        print(f"Kar tatili turu başlatılmadı: {why}.")
        return False
    if dry:
        print("DENEME: kar tatili turu başlatılacaktı.")
        return True
    import os
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    wf = acil_tarama.WORKFLOW["haber"]
    r = acil_tarama._gh("GET", f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/runs?event=workflow_dispatch&per_page=60",
                        token)
    r.raise_for_status()
    recent = [now_ts - datetime.fromisoformat(x["created_at"].replace("Z", "+00:00")).timestamp()
              for x in r.json().get("workflow_runs", []) if x.get("display_title") == TITLE]
    if any(a < DISPATCH_GAP_MIN * 60 for a in recent) or sum(a < 6 * 3600 for a in recent) >= MAX_DISPATCH_6H:
        print("Kar tatili turu yakın zamanda başlatıldı; yeniden başlatılmıyor.")
        return False
    r = acil_tarama._gh("POST", f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/dispatches", token,
                        json={"ref": os.environ.get("DISPATCH_REF", "main"), "inputs": {"mode": "kar_tatili"}})
    if r.status_code not in (200, 204):
        raise RuntimeError(f"workflow_dispatch başarısız: {r.status_code} {r.text[:200]}")
    print("Kar tatili turu başlatıldı.")
    return True
