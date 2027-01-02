# -*- coding: utf-8 -*-
"""Kendi çizimimiz: kullanılabilir haber fotoğrafı yoksa (telif yok, ağ yok).

Harita yalnız olay yeri haberin konusuysa (kaza, yangın, operasyon ...) ve tek bir il "Konya'da" / "Konya'nın Karatay
ilçesinde" biçiminde geçiyorsa çizilir. Diğer bütün haberlerde konuya uygun simge tasarımı çıkar (terazi, grafik, meclis,
küre ...). Boş ülke haritası çizilmez (23.12.2026: açıklama haberine boş Türkiye haritası çıktı). Sınır verisi ve renkler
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

_TOPICS = tuple((n, re.compile(rx)) for n, rx in (
    # savaş haberine ekonomi grafiği çıkmasın (25.12.2026: Sudan iç savaşı); küre simgesi
    ("savas", r"\b(?:iç savaş|savaşın|savaşta|ateşkes|mülteci|yerinden edil)"),
    ("adalet", r"\b(?:adalet|yargı|mahkeme|savcı|iddianame|dava|hapis|tutuklan|gözaltı|nafaka|anayasa mahkemesi|hukuk)"),
    ("saglik", r"\b(?:sağlık|hastane|doktor|hekim|hasta\b|ilaç|aşı|salgın|virüs)"),
    ("egitim", r"\b(?:okul|öğrenci|öğretmen|üniversite|sınav|yks|lgs|meb\b|eğitim)"),
    ("hava", r"\b(?:meteoroloji|hava durumu|yağış|yağmur|kar yağışı|fırtına|sel\b|sıcaklık)"),
    ("ulasim", r"\b(?:trafik|yol\b|otoyol|köprü|metro|tren|uçuş|havalimanı|feribot|ehliyet)"),
    ("teknoloji", r"\b(?:teknoloji|yapay zeka|yapay zekâ|uygulama|internet|siber|telefon|yazılım|çip)"),
    ("ekonomi", r"\b(?:enflasyon|faiz|maaş|ücret|zam\b|zammı|dolar|euro|altın|borsa|vergi|emekli|ihracat|fiyat|ekonomi|merkez bankası|kredi)"),
    ("guvenlik", r"\b(?:polis|jandarma|operasyon|terör|asker|savunma|güvenlik)"),
    ("siyaset", r"\b(?:meclis|tbmm|milletvekili|bakan\w*|cumhurbaşkanı|parti|seçim|belediye|chp|akp|mhp)"),
))
_EVENT_RE = re.compile(r"\b(?:deprem|yangın|sel\b|heyelan|çığ|kaza|çöktü|çöken|çökme|patlama|saldırı|cinayet|silahlı|operasyon|"
                       r"gözaltı|fırtına|dolu\b|yağış|kar yağışı|tatil edildi|trafiğe kapa|boğul|hayatını kaybetti|yaralı|yaralandı)")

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


def render(place: str, accent: tuple, out: Path, size: tuple = (1080, 1350), marker_y: float = 0.225) -> None:
    W, H = size
    lat0, lon0 = provinces()[place]
    kx = W / 9.0
    ky = kx / math.cos(math.radians(lat0))
    mx, my = W / 2, H * marker_y

    def q(lon, lat):
        return mx + (lon - lon0) * kx, my - (lat - lat0) * ky

    img = Image.new("RGB", size, SEA)
    d = ImageDraw.Draw(img, "RGBA")
    countries = load_geo().get("countries", {})
    for code in sorted(countries, key=lambda c: c == "TUR"):  # Türkiye en üstte
        for ring in countries[code]:
            pts = [q(x, y) for x, y in ring]
            if len(pts) >= 3:
                d.polygon(pts, fill=LAND_TR if code == "TUR" else LAND, outline=BORDER)
    for i in range(-24, 25):
        x, y = q(round(lon0) + i, round(lat0) + i)
        d.line([(x, 0), (x, H)], fill=GRID, width=1)
        d.line([(0, y), (W, y)], fill=GRID, width=1)

    img = _glow(img, mx, my, 170, 170, accent, 95)
    d = ImageDraw.Draw(img, "RGBA")
    for rad, a in ((84, 80), (52, 170)):
        d.ellipse([mx - rad, my - rad, mx + rad, my + rad], outline=(*accent, a), width=5)
    d.ellipse([mx - 16, my - 16, mx + 16, my + 16], fill=accent, outline=WHITE, width=4)
    text, fs = place.replace("i", "İ").upper(), 72
    while d.textlength(text, font=_font(fs, True)) > W / 2 - 150 and fs > 36:
        fs -= 4
    d.text((mx + 108, my), text, font=_font(fs, True), fill=WHITE, anchor="lm", stroke_width=5, stroke_fill=SEA)
    img.save(out)


def _glow(img: Image.Image, mx: float, my: float, rx: float, ry: float, accent: tuple, alpha: int) -> Image.Image:
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([mx - rx, my - ry, mx + rx, my + ry], fill=(*accent, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(45))
    img.paste(glow, (0, 0), glow)
    return img


def topic_of(article: dict) -> str:
    """Haberin konusu: başlık, sonra özet. "Bakan", "meclis" geneldir: asıl konu (yargı, ekonomi ...) yoksa sayılır."""
    texts = [str(article.get(k, "")).replace("İ", "i").replace("I", "ı").lower() for k in ("title", "summary")]
    for group in (_TOPICS[:-1], _TOPICS[-1:]):
        for low in texts:
            for name, rx in group:
                if rx.search(low):
                    return "dunya" if name == "savas" else name
    return "dunya" if article.get("category") == "DÜNYA" or local_focus.is_world(article) else "gundem"


def is_event(article: dict) -> bool:
    """Olayın yeri haberin konusu mu (kaza, yangın, operasyon ...)? Toplantı/açıklama haberinde harita çizilmez."""
    text = f"{article.get('title', '')} {article.get('summary', '')}".replace("İ", "i").replace("I", "ı").lower()
    return bool(_EVENT_RE.search(text))


def _icon(d: ImageDraw.ImageDraw, topic: str, cx: float, cy: float, u: float, ac: tuple) -> None:
    """u: simgenin yarı yüksekliği."""
    w = max(6, int(u * 0.09))

    def line(*pts, fill=WHITE, width=w):
        d.line([(cx + x * u, cy + y * u) for x, y in pts], fill=fill, width=width, joint="curve")

    def box(x0, y0, x1, y1, fill=None, outline=WHITE, radius=0.06, width=w):
        d.rounded_rectangle([cx + x0 * u, cy + y0 * u, cx + x1 * u, cy + y1 * u], radius=radius * u,
                            fill=fill, outline=outline, width=width)

    def circle(x, y, r, fill=None, outline=WHITE, width=w):
        d.ellipse([cx + (x - r) * u, cy + (y - r) * u, cx + (x + r) * u, cy + (y + r) * u],
                  fill=fill, outline=outline, width=width)

    def poly(pts, fill=ac):
        d.polygon([(cx + x * u, cy + y * u) for x, y in pts], fill=fill)

    if topic == "adalet":
        line((0, -0.75), (0, 0.8))
        line((-0.5, 0.85), (0.5, 0.85))
        line((-0.85, -0.55), (0.85, -0.55))
        circle(0, -0.78, 0.11, fill=ac)
        for x in (-0.85, 0.85):
            line((x - 0.32, 0.12), (x, -0.55), (x + 0.32, 0.12), width=max(3, w // 2))
            d.chord([cx + (x - 0.36) * u, cy - 0.2 * u, cx + (x + 0.36) * u, cy + 0.42 * u], 0, 180, fill=ac)
    elif topic == "ekonomi":
        for i, h in enumerate((0.45, 0.8, 1.15, 1.5)):
            box(-0.95 + i * 0.5, 0.8 - h, -0.6 + i * 0.5, 0.8, fill=ac if i == 3 else None)
        line((-0.95, -0.1), (-0.35, -0.55), (0.0, -0.4), (0.7, -0.95), fill=ac)
        line((0.35, -0.95), (0.72, -0.96), (0.7, -0.6), fill=ac)
        line((-1.1, 0.92), (1.1, 0.92))
    elif topic == "siyaset":  # meclis binası
        poly([(-1.05, -0.3), (0, -0.9), (1.05, -0.3)])
        line((-1.0, -0.15), (1.0, -0.15))
        for x in (-0.75, -0.25, 0.25, 0.75):
            line((x, -0.05), (x, 0.65), width=int(w * 1.6))
        line((-1.0, 0.75), (1.0, 0.75))
        line((-1.15, 0.95), (1.15, 0.95))
    elif topic == "saglik":
        circle(0, 0, 0.95)
        box(-0.2, -0.6, 0.2, 0.6, fill=ac, outline=ac)
        box(-0.6, -0.2, 0.6, 0.2, fill=ac, outline=ac)
    elif topic == "egitim":
        poly([(-1.15, -0.25), (0, -0.75), (1.15, -0.25), (0, 0.25)])
        line((-0.62, 0.05), (-0.62, 0.55), (0, 0.8), (0.62, 0.55), (0.62, 0.05))
        line((1.0, -0.2), (1.0, 0.55), fill=ac)
    elif topic == "hava":
        for x, y, r in ((-0.45, 0.0, 0.42), (0.1, -0.28, 0.55), (0.6, 0.05, 0.38)):
            circle(x, y, r, fill=WHITE)
        box(-0.55, 0.0, 0.65, 0.43, fill=WHITE, outline=WHITE, radius=0.2)
        for x in (-0.45, 0.05, 0.55):
            line((x, 0.6), (x - 0.16, 0.95), fill=ac)
    elif topic == "teknoloji":
        box(-0.6, -0.6, 0.6, 0.6, radius=0.12)
        box(-0.28, -0.28, 0.28, 0.28, fill=ac, outline=ac)
        for t in (-0.32, 0.0, 0.32):
            for a, b in ((0.62, 0.95), (-0.95, -0.62)):
                line((t, a), (t, b))
                line((a, t), (b, t))
    elif topic == "ulasim":
        poly([(-0.95, 0.9), (-0.3, -0.85), (0.3, -0.85), (0.95, 0.9)], fill=(51, 65, 85))
        line((-0.95, 0.9), (-0.3, -0.85))
        line((0.95, 0.9), (0.3, -0.85))
        for y0, y1 in ((-0.7, -0.45), (-0.2, 0.15), (0.45, 0.85)):
            line((0, y0), (0, y1), fill=ac)
    elif topic == "guvenlik":
        pts = [(0, -0.95), (0.8, -0.65), (0.72, 0.25), (0, 0.95), (-0.72, 0.25), (-0.8, -0.65)]
        line(*pts, pts[0], pts[1])
        line((-0.35, -0.02), (-0.08, 0.25), (0.4, -0.3), fill=ac, width=int(w * 1.4))
    elif topic == "dunya":
        circle(0, 0, 0.95)
        d.ellipse([cx - 0.45 * u, cy - 0.95 * u, cx + 0.45 * u, cy + 0.95 * u], outline=ac, width=w)
        line((-0.95, 0), (0.95, 0), fill=ac)
        line((-0.8, -0.5), (0.8, -0.5), fill=ac)
        line((-0.8, 0.5), (0.8, 0.5), fill=ac)
    else:  # gazete
        box(-0.95, -0.75, 0.95, 0.8, radius=0.1)
        box(-0.72, -0.52, 0.72, -0.2, fill=ac, outline=ac)
        box(-0.72, 0.0, -0.08, 0.55)
        for y in (0.05, 0.3, 0.55):
            line((0.12, y), (0.72, y))


def render_topic(topic: str, accent: tuple, out: Path, size: tuple = (1080, 1350), marker_y: float = 0.225) -> None:
    W, H = size
    mx, my = W / 2, H * marker_y
    img = Image.new("RGB", size, SEA)
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(0, W, 90):
        d.line([(x, 0), (x, H)], fill=GRID, width=1)
    for y in range(0, H, 90):
        d.line([(0, y), (W, y)], fill=GRID, width=1)
    img = _glow(img, mx, my, 330, 220, accent, 70)
    d = ImageDraw.Draw(img, "RGBA")
    u = 0.095 * min(H, 1350)
    _icon(d, topic, mx, my, u, accent)
    img.save(out)


def render_war(out: Path, size: tuple = (1080, 1350)) -> None:
    """İran savaşı haberi: İran vurgulu bölge haritası (2.01.2027: "Hava Yolları" sözü yüzünden yol simgesi çıkmıştı).
    Veride Körfez'in güneyi ve Afganistan yok; kadraj onları dışarıda bırakır."""
    W, H = size
    lon0, lat0 = 29.6, 43.0  # sol üst köşe; yazılar kenardan uzak: video yakınlaşırken "İSRAİL" kesiliyordu (2.01.2027)
    kx = W / 29.5
    ky = kx / math.cos(math.radians(33))

    def q(lon, lat):
        return (lon - lon0) * kx, (lat0 - lat) * ky

    img = Image.new("RGB", size, SEA)
    d = ImageDraw.Draw(img, "RGBA")
    red = (144, 22, 29)
    countries = load_geo()["countries"]
    for code in sorted(countries, key=lambda c: c == "IRN"):
        for ring in countries[code]:
            pts = [q(x, y) for x, y in ring]
            if len(pts) >= 3:
                d.polygon(pts, fill=red if code == "IRN" else LAND_TR if code in ("TUR", "ISR") else LAND, outline=BORDER)
    for name, lon, lat, fs, color in (("İRAN", 52.6, 33.0, 92, WHITE), ("IRAK", 43.4, 33.0, 40, BORDER), ("TÜRKİYE", 38.2, 39.0, 40, BORDER),
                                      ("SURİYE", 38.6, 35.1, 32, BORDER), ("İSRAİL", 34.4, 30.6, 32, WHITE), ("S. ARABİSTAN", 42.5, 28.0, 38, BORDER)):
        d.text(q(lon, lat), name, font=_font(fs, True), fill=color, anchor="mm", stroke_width=4, stroke_fill=SEA)
    img.save(out)


def draw_for_article(article: dict, out_img: Path, accent: tuple) -> bool:
    """Fotoğrafsız haber: olay haberinde ili işaretli harita, diğerlerinde konu simgesi tasarımı. Çizilemezse False."""
    try:
        world = article.get("category") == "DÜNYA" or local_focus.is_world(article)
        place = find_province(article) if not world and is_event(article) else None
        war = local_focus.is_hot(article)
        what = place or ("savaş haritası" if war else topic_of(article))
        for path, size, marker_y in ((CARD, (1080, 1350), 0.225), *VARIANTS.values()):
            if war:
                render_war(path, size)
            else:
                (render if place else render_topic)(what, accent, path, size, marker_y)
        with Image.open(CARD) as im:
            im.convert("RGB").save(out_img, format="JPEG", quality=94)
        article[_KEY] = True
        print(f"Kullanılabilir fotoğraf yok: kendi tasarımımız çizildi ({'harita: ' + place if place else 'konu: ' + what}).")
        return True
    except Exception as exc:
        print(f"Konu kartı çizilemedi: {exc}")
        return False


def forget(article: dict) -> None:
    """Haber için yeniden fotoğraf aranıyor: önceki denemenin haritası gerçek fotoğrafın yerine geçmesin."""
    article.pop(_KEY, None)


def variant_path(article: dict, kind: str) -> Path | None:
    """Haber için harita çizildiyse "story"/"reel" kadrajına uygun sürümün dosyası."""
    return VARIANTS[kind][0] if article.get(_KEY) else None
