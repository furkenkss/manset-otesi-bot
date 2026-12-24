# -*- coding: utf-8 -*-
"""Haberin kişisi/kurumu için serbest lisanslı gerçek fotoğraf (Wikipedia baş görseli, Wikimedia Commons).

Haber fotoğrafı kullanılamadığında kendi tasarımımızdan önce denenir (furkan 23.12.2026: görsel haberle ilgili olsun).
Yanlış kişi riskine karşı: kişi yalnız görev unvanıyla birlikte tam adıyla geçiyorsa ("Adalet Bakanı Akın Gürlek")
ve Wikipedia sayfası bir görev sözcüğü içeriyorsa; kurum yalnız listedeki adlarla. Lisans yalnız CC0 / kamu malı /
CC BY. CC BY'de sahibin adı kartın üstüne yazılır (Story'de açıklama yok).
"""
from __future__ import annotations

import html
import io
import re
from pathlib import Path

from PIL import Image

import kalite

UA = {"User-Agent": "haber-karti/1.0"}
WIKI = "https://tr.wikipedia.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
_LICENSE_OK = re.compile(r"^(?:cc0|public domain|pd\b|cc[ -]by(?:[ -]\d(?:\.\d)?)?(?: [a-z]{2})?$|attribution)", re.I)
_ROLE = r"(?:Cumhurbaşkanı(?: Yardımcısı)?|Bakanı?|Genel Başkanı?|Başkanvekili|Başkanı|Milletvekili|Lideri|Valisi|Sözcüsü)"
_NAME = r"[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]+"
_PERSON_RE = re.compile(rf"\b{_ROLE}\s+((?:{_NAME}\s+){{1,2}}[A-ZÇĞİÖŞÜ][a-zçğıöşüâîûA-ZÇĞİÖŞÜ]+)")
_PAGE_ROLE_RE = re.compile(r"siyasetçi|politikacı|bakan|milletvekili|başkan|hukukçu|bürokrat|vali|devlet adamı|sözcü", re.I)
_INSTITUTIONS = (
    ("Merkez Bankası", "Türkiye Cumhuriyet Merkez Bankası"), ("TBMM", "Türkiye Büyük Millet Meclisi"),
    ("Büyük Millet Meclisi", "Türkiye Büyük Millet Meclisi"), ("TÜİK", "Türkiye İstatistik Kurumu"),
    ("Anayasa Mahkemesi", "Anayasa Mahkemesi (Türkiye)"), ("Yargıtay", "Yargıtay (Türkiye)"), ("Danıştay", "Danıştay (Türkiye)"),
)

credit = ""  # kartlara yazılacak atıf (her yeni haberde sıfırlanır)


def _words(s: str) -> str:
    s = (s or "").replace("İ", "i").replace("I", "i").lower().translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    return "".join(w for w in re.findall(r"[a-z]+", s) if len(w) > 1 and w not in {"jpg", "jpeg", "png", "webp", "cover", "thumb", "big", "foto"})


def borrowable(article: dict, others: list) -> list:
    """Haberde unvanıyla bir kişi geçiyorsa başka haberin fotoğrafı yalnız dosya adı o kişiyse ödünç alınır
    (furkan 24.12.2026: spor botunda başka kaynağın fotoğrafı yanlış kişiydi; yüz tanımaya güvenilmez)."""
    names = {_words(n) for n in _PERSON_RE.findall(f"{article.get('title', '')}. {article.get('summary', '')}")}
    if not names:
        return others
    out = []
    for o in others:
        stem = str(o.get("image_url", "")).split("?")[0].rsplit("/", 1)[-1].rsplit(".", 1)[0]
        if _words(stem) in names:
            out.append(o)
    return out


def reset() -> None:
    global credit
    credit = ""


def subjects(article: dict) -> list:
    """[(Wikipedia sayfa adı, kişi mi)] en çok 3 aday; kişi önce."""
    title = str(article.get("title", ""))
    text = f"{title}. {article.get('summary', '')}"
    # Yalnız başlıkta soyadı geçen kişi: özette anılan başka biri haberin yüzü olmasın (Zelenskiy haberine Putin çıkmıştı)
    out = [(n.strip(), True) for n in _PERSON_RE.findall(text) if n.split()[-1] in title]
    out += [(page, False) for key, page in _INSTITUTIONS if key in text]
    return list(dict.fromkeys(out))[:3]


def _query(requests_mod, url: str, **params) -> dict:
    r = requests_mod.get(url, params={"action": "query", "format": "json", **params}, headers=UA, timeout=12)
    if r.status_code != 200:
        return {}
    return next(iter(((r.json().get("query") or {}).get("pages") or {}).values()), {})


def _plain(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def _find(requests_mod, title: str, person: bool) -> tuple[bytes, str] | None:
    page = _query(requests_mod, WIKI, titles=title, redirects=1, prop="pageimages|extracts", piprop="name", exintro=1, explaintext=1)
    name = page.get("pageimage")
    if not name or (person and not _PAGE_ROLE_RE.search(str(page.get("extract", ""))[:600])):
        return None
    info = _query(requests_mod, COMMONS, titles=f"File:{name}", prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=1920)
    ii = (info.get("imageinfo") or [{}])[0]  # Commons'ta olmayan (adil kullanım) dosyada boş kalır
    meta = ii.get("extmetadata") or {}
    lic = _plain((meta.get("LicenseShortName") or {}).get("value", ""))
    url = ii.get("thumburl") or ii.get("url")
    if not url or not _LICENSE_OK.match(lic) or "-sa" in lic.lower().replace(" ", "-"):
        return None
    r = requests_mod.get(url, headers=UA, timeout=20)
    if r.status_code != 200 or not 10_000 < len(r.content) < 20_000_000:
        return None
    by = ""
    if not re.match(r"cc0|public domain|pd\b", lic, re.I):
        who = _plain((meta.get("Artist") or {}).get("value", ""))[:40] or "Wikimedia"
        by = f"Foto: {who} / Wikimedia Commons ({lic})"
    return r.content, by


def fetch(article: dict, out_img: Path, requests_mod) -> bool:
    global credit
    for title, person in subjects(article):
        try:
            found = _find(requests_mod, title, person)
            if not found:
                continue
            content, by = found
            with Image.open(io.BytesIO(content)) as im:
                if im.width < 600 or im.height < 400:
                    continue
                im.convert("RGB").save(out_img, format="JPEG", **kalite.JPEG)
            credit = by
            print(f"Serbest lisanslı fotoğraf kullanılıyor: {title} ({by or 'atıf gerekmiyor'})")
            return True
        except Exception as exc:
            print(f"Serbest fotoğraf aranamadı ({title}): {type(exc).__name__}")
    return False


def stamp(draw, x: int, y: int, font, fill=(148, 163, 184)) -> None:
    """CC BY fotoğrafta atıf satırı (sağa dayalı)."""
    if credit:
        draw.text((x, y), credit, font=font, fill=fill, anchor="rs")
