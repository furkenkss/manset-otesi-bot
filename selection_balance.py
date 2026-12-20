# -*- coding: utf-8 -*-
"""
Haber seçimi dengesi (yalnız sıralama/seçim; yayın sayısı değişmez).

- Teknoloji payı: günde en az 2 TEKNOLOJİ haberi. Günün yarısı (12:00 TSİ) geçmiş ve sayı 0 ise (ya da 18:00'de 1'den
  azsa) uygun bir teknoloji haberi öne alınır. Ürün tanıtımı/reklam (indirim, kampanya, kupon, satış fiyatı...) ve spor elenir.
- Kaynak dengesi: aynı gün aynı kaynaktan en çok 3, aynı yayın çizgisi grubundan en çok 5 haber. Sınıra takılan haber
  atlanmaz, sıra sonrakine geçer; uygun haber kalmazsa sınır o tur için gevşetilir. Son dakika/büyük olay muaf.
- Sayaç: posted.json > source_mix[gün] = {"s:Kaynak": n, "g:grup": n} (son 3 gün).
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
_SPORT_RE = re.compile(
    r"süper lig|galatasaray|fenerbahçe|beşiktaş|trabzonspor|şampiyonlar ligi|avrupa ligi|nba\b|teknik direktör|"
    r"derbi|futbolcu|basketbol|voleybol|formula 1|tff\b|transfer|premier lig|la liga|maç\b|\bfifa\b|e-spor|espor",
    re.IGNORECASE,
)


def _tr_lower(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


def is_tech_ad(article: dict) -> bool:
    """Ürün tanıtımı/reklam/inceleme tarzı teknoloji haberi (başlık + özet)."""
    return bool(_TECH_AD_RE.search(_tr_lower(f"{article.get('title', '')} {article.get('summary', '')}")))


def is_sports(article: dict) -> bool:
    return bool(_SPORT_RE.search(_tr_lower(f"{article.get('title', '')} {article.get('summary', '')}")))


def tech_eligible(article: dict) -> bool:
    return article.get("category") == "TEKNOLOJİ" and not is_tech_ad(article) and not is_sports(article)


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
