# -*- coding: utf-8 -*-
"""Kendi çizimimiz: kullanılabilir haber fotoğrafı yoksa yurt içi haberde Türkiye haritası (telif yok, ağ yok).

Haberde tek bir ilin adı "Konya'da" / "Konya'nın Karatay ilçesinde" biçiminde geçiyorsa o il işaretlenir; il yoksa ya da başlıkta
birden çok il varsa bütün Türkiye işaretsiz çizilir (yanlış yer göstermesin). Dış haberde çizilmez. Sınır verisi ve renkler
`quake_map.py` ile ortak (Natural Earth, kamu malı).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import local_focus
from quake_map import BORDER, GRID, LAND, LAND_TR, SEA, WHITE, _font, load_geo
import kalite

CARD = Path("konum_karti.png")
# Kartın her türünde fotoğraf penceresi başka yerde: (dosya, boyut, işaretin dikey yeri)
VARIANTS = {"story": (Path("konum_karti_story.png"), (1080, 1920), 0.26), "reel": (Path("konum_karti_reel.png"), (1080, 980), 0.52)}
_KEY = "_konum_karti"

# Harita verisindeki adın Türkçesi; None: il değil, ilçe
_NAMES = {"Istanbul": "İstanbul", "Corum": "Çorum", "Icel": "Mersin", "Antakya": "Hatay", "İzmit": "Kocaeli", "Elâzığ": "Elazığ",
          "Hakkâri": "Hakkari", "Afyon": "Afyonkarahisar", "Adapazarı": None, "Bafra": None, "Ereğli": None, "Lüleburgaz": None,
          "Nusaybin": None, "Polatlı": None, "Samandagi": None, "Söke": None, "Tarsus": None, "Tatvan": None, "İskenderun": None}
# Harita verisinde olmayan iller (il merkezi)
_EXTRA = {"Yalova": (40.655, 29.277), "Şırnak": (37.517, 42.454), "Iğdır": (39.920, 44.045), "Ardahan": (41.111, 42.702),
          "Bartın": (41.636, 32.338), "Bayburt": (40.255, 40.225), "Aksaray": (38.369, 34.037), "Osmaniye": (37.074, 36.247),
          "Düzce": (40.838, 31.162)}


def provinces() -> dict:
    out = dict(_EXTRA)
    for name, lat, lon, _rank, _adm in load_geo().get("cities", []):
        tr = _NAMES.get(name, name)
        if tr:
            out[tr] = (lat, lon)
    return out


def find_province(article: dict) -> str | None:
    """Olayın ili. "Van", "Ordu", "Aydın" gibi başka anlama da gelen adlar karışmasın diye yalnız yer bildiren ek sayılır."""
    title = str(article.get("title_orig") or article.get("title", ""))
    names = provinces()
    alt = "|".join(sorted(map(re.escape, names), key=len, reverse=True))
    if len(set(re.findall(rf"\b({alt})\b", title))) > 1:
        return None
    place = re.compile(rf"\b({alt})['’](?:[dt][ae]\b|n?[ıiuü]n\s+(?:[A-ZÇĞİÖŞÜ][\wçğıöşü]+\s+){{1,2}}(?:ilçe|mahalle))")
    for text in (title, str(article.get("summary", ""))):
        found = list(dict.fromkeys(place.findall(text)))
        if found:
            return found[0] if len(found) == 1 else None
    return None


def render(place: str | None, accent: tuple, out: Path, size: tuple = (1080, 1350), marker_y: float = 0.225) -> None:
    W, H = size
    lat0, lon0 = provinces()[place] if place else (39.0, 35.4)
    kx = W / (9.0 if place else 20.5 if H < W else 26.0)  # yatay Reels penceresinde harita daha büyük
    ky = kx / math.cos(math.radians(lat0))
    mx, my = W / 2, H * marker_y

    def q(lon, lat):
        return mx + (lon - lon0) * kx, my - (lat - lat0) * ky

    img = Image.new("RGB", size, SEA)
    d = ImageDraw.Draw(img, "RGBA")
    countries = load_geo().get("countries", {})
    for code in sorted(countries, key=lambda c: c == "TUR"):  # Türkiye en üstte
        home = code == "TUR"
        for ring in countries[code]:
            pts = [q(x, y) for x, y in ring]
            if len(pts) >= 3:
                d.polygon(pts, fill=LAND_TR if home else LAND, outline=BORDER if place else None)
                if home and not place:
                    d.line(pts + pts[:1], fill=(*accent, 255), width=4, joint="curve")
    for i in range(-24, 25):
        x, y = q(round(lon0) + i, round(lat0) + i)
        d.line([(x, 0), (x, H)], fill=GRID, width=1)
        d.line([(0, y), (W, y)], fill=GRID, width=1)

    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    r = 170 if place else 330
    ImageDraw.Draw(glow).ellipse([mx - r, my - r * (1 if place else 0.5), mx + r, my + r * (1 if place else 0.5)],
                                 fill=(*accent, 95 if place else 60))
    glow = glow.filter(ImageFilter.GaussianBlur(45))
    img.paste(glow, (0, 0), glow)
    if place:
        d = ImageDraw.Draw(img, "RGBA")
        for rad, a in ((84, 80), (52, 170)):
            d.ellipse([mx - rad, my - rad, mx + rad, my + rad], outline=(*accent, a), width=5)
        d.ellipse([mx - 16, my - 16, mx + 16, my + 16], fill=accent, outline=WHITE, width=4)
        text, fs = place.replace("i", "İ").upper(), 72
        while d.textlength(text, font=_font(fs, True)) > W / 2 - 150 and fs > 36:
            fs -= 4
        d.text((mx + 108, my), text, font=_font(fs, True), fill=WHITE, anchor="lm", stroke_width=5, stroke_fill=SEA)
    img.save(out)


def draw_for_article(article: dict, out_img: Path, accent: tuple) -> bool:
    """Haber için harita kartını out_img'ye yazar. Dış haberde ya da çizilemezse False."""
    try:
        if article.get("category") == "DÜNYA" or local_focus.is_world(article):
            return False
        place = find_province(article)
        render(place, accent, CARD)
        for path, size, marker_y in VARIANTS.values():
            render(place, accent, path, size, marker_y)
        with Image.open(CARD) as im:
            im.convert("RGB").save(out_img, format="JPEG", **kalite.JPEG)
        article[_KEY] = True
        print(f"Kullanılabilir fotoğraf yok: kendi harita kartımız çizildi ({place or 'Türkiye'}).")
        return True
    except Exception as exc:
        print(f"Harita kartı çizilemedi: {exc}")
        return False


def forget(article: dict) -> None:
    """Haber için yeniden fotoğraf aranıyor: önceki denemenin haritası gerçek fotoğrafın yerine geçmesin."""
    article.pop(_KEY, None)


def variant_path(article: dict, kind: str) -> Path | None:
    """Haber için harita çizildiyse "story"/"reel" kadrajına uygun sürümün dosyası."""
    return VARIANTS[kind][0] if article.get(_KEY) else None
