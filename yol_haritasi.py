"""Otoyol haberlerine güzergâh animasyonu (kullanıcı isteği 24.12.2026: "tamamlanacak yol bölümünü animasyonla göster").

Güzergâh uydurulmaz: `geo/yollar.json` (OpenStreetMap verisi; `araclar/yol_verisi.py` ile yenilenir) içinde yapımı
süren kesim, haberdeki "A-B Otoyolu" adının iki ucuna da gerçekten uzanıyorsa çizilir. Eşleşme yoksa, haber yapım
aşamasıyla ilgili değilse ya da kaza haberiyse None döner ve Reels eskisi gibi haberin fotoğrafıyla çıkar.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import kalite
from quake_map import load_geo

DATA = Path(__file__).with_name("geo") / "yollar.json"
W, H, FPS = 1080, 1920, 25
BOX = (110, 470, 970, 920)  # güzergâhın sığdırıldığı alan: marka şeridinin altı, başlığın üstü
_KY = 111.0

_WORD = r"[A-ZÇĞİÖŞÜ][a-zçğıöşü]+"
_PAIR_RE = re.compile(rf"\b({_WORD})\s*[-–]\s*(?:{_WORD}\s*[-–]\s*)*({_WORD})\s+[Oo]toyol")
_PHASE_RE = re.compile(r"yapım|inşa|tamamlan(?:ınca|acak|ması|ıyor)|açılacak|hizmete (?:girecek|alınacak)|sona doğru|"
                       r"çalışmalar|temel(?:i)? at|düş(?:ecek|üyor)|in(?:ecek|iyor)|kısal(?:acak|ıyor|tacak)", re.I)
_SKIP_RE = re.compile(r"\b(?:kaza|çarpış|devril|yaralı|hayatını kaybet|öldü|trafiğe kapa|ulaşıma kapa|zam|geçiş ücret)", re.I)

_cache: dict | None = None


def _data() -> dict:
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(DATA.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"Güzergâh verisi okunamadı: {exc}")
            _cache = {"yollar": [], "kavsaklar": [], "yerler": [], "kara": []}
    return _cache


def _fold(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").lower().strip()


def _km(a, b) -> float:
    kx = _KY * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * _KY)


def _places(name: str) -> list:
    """Adı `name` olan yerleşim ve kavşaklar ("Malkara", "Malkara 1")."""
    key = _fold(name)
    d = _data()
    centers = [(n, lon, lat) for n, lat, lon, *_ in load_geo().get("cities", [])]  # il merkezleri
    return [(x, y) for n, x, y in d["yerler"] + d["kavsaklar"] + centers if re.sub(r"\s*\d+$", "", _fold(n)) == key]


def find_route(article: dict) -> dict | None:
    text = f"{article.get('title', '')}. {article.get('summary', '')}"
    if _SKIP_RE.search(text) or not _PHASE_RE.search(text):
        return None
    m = _PAIR_RE.search(text)
    if not m:
        return None
    ends = [_places(m.group(1)), _places(m.group(2))]
    if not all(ends):
        return None
    roads = _data()["yollar"]
    works: dict = {}
    for name, uc, pts in roads:
        if uc and name:
            works.setdefault(name, []).append(pts)
    best = None
    for name, segs in works.items():
        # Her uç için: yapımdaki kesime en yakın (yer, uzaklık)
        near = [min(((_km(p, q), p) for p in cand for s in segs for q in s[::3] + s[-1:]), default=(1e9, None))
                for cand in ends]
        if max(near[0][0], near[1][0]) > 15:
            continue
        a, b = near[0][1], near[1][1]
        span = _km(a, b)
        if span < 8:
            continue
        inside = [s for s in segs if _km(s[len(s) // 2], a) + _km(s[len(s) // 2], b) <= 1.3 * span]
        # Kesim iki uç arasını gerçekten kaplamalı (yarısı eksikse çizim yanıltır)
        ts = sorted(_t(q, a, b) for s in inside for q in s)
        if not ts or ts[0] > 0.18 or ts[-1] < 0.82 or max((y - x for x, y in zip(ts, ts[1:])), default=1) > 0.3:
            continue
        score = near[0][0] + near[1][0]
        if best is None or score < best[0]:
            opened = [p for n, uc, p in roads if n == name and not uc]
            best = (score, {"road": name, "a": (m.group(1), a), "b": (m.group(2), b), "works": inside, "open": opened})
    return best[1] if best else None


def _t(q, a, b) -> float:
    """Noktanın A→B ekseni üzerindeki yeri (0..1)."""
    k = math.cos(math.radians((a[1] + b[1]) / 2))
    dx, dy = (b[0] - a[0]) * k, b[1] - a[1]
    return ((q[0] - a[0]) * k * dx + (q[1] - a[1]) * dy) / (dx * dx + dy * dy)


def _font(size: int, bold: bool = True):
    p = f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf"
    return ImageFont.truetype(p, size) if Path(p).exists() else ImageFont.load_default()


def _projector(route: dict):
    pts = [q for s in route["works"] for q in s]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    k = math.cos(math.radians(cy))
    scale = min((BOX[2] - BOX[0]) / max((max(xs) - min(xs)) * k, 1e-6), (BOX[3] - BOX[1]) / max(max(ys) - min(ys), 1e-6))
    scale *= 0.86  # uç etiketleri için pay
    ox, oy = (BOX[0] + BOX[2]) / 2, (BOX[1] + BOX[3]) / 2
    return lambda q, s=1: ((ox + (q[0] - cx) * k * scale) * s, (oy - (q[1] - cy) * scale) * s)


def _base(route: dict, proj) -> Image.Image:
    """Sabit katman (2x çizilip küçültülür): deniz, kara, il sınırları, öteki otoyollar, açık kesim, lejant."""
    d_ = _data()
    img = Image.new("RGB", (W * 2, H * 2), (9, 20, 38))
    d = ImageDraw.Draw(img)

    def visible(p):
        xy = [proj(q, 2) for q in p]
        return xy if (max(x for x, _ in xy) > 0 and min(x for x, _ in xy) < W * 2
                      and max(y for _, y in xy) > 0 and min(y for _, y in xy) < H * 2) else None

    rings = [r for r in map(visible, d_["kara"]) if r]
    for r in rings:
        d.polygon(r, fill=(36, 49, 70))
    for r in rings:
        d.line(r + r[:1], fill=(86, 104, 132), width=3)
    for _n, uc, p in d_["yollar"]:
        xy = visible(p)
        if xy and not uc:
            d.line(xy, fill=(98, 114, 138), width=4)
    for p in route["open"]:
        xy = visible(p)
        if xy:
            d.line(xy, fill=(226, 232, 240), width=9, joint="curve")
    img = img.resize((W, H), Image.LANCZOS)
    # Başlık ve özetin arkası koyulaştırılır ki harita çizgileri yazıya karışmasın
    fade = Image.new("L", (1, H), 0)
    for y in range(BOX[3], H):
        fade.putpixel((0, y), min(225, int((y - BOX[3]) * 2.2)))
    img.paste((9, 14, 28), (0, 0, W, H), fade.resize((W, H)))
    return img


def _town_labels(d: ImageDraw.ImageDraw, route: dict, proj) -> None:
    """Güzergâh çevresindeki yerleşim adları (üst üste binmeyecek kadar)."""
    font = _font(24, False)
    taken = []
    for _name, pt in (route["a"], route["b"]):
        x, y = proj(pt)
        taken.append((x - 150, y - 90, x + 150, y + 40))
    for name in ("İstanbul", "Tekirdağ", "Çanakkale", "Edirne", "Kırklareli", "Silivri", "Çorlu", "Ankara", "İzmir",
                 "Antalya", "Alanya", "Kırıkkale", "Mersin", "Gaziantep", "Bursa", "Konya", "Adana", "Silifke", "Aydın",
                 "Denizli", "Manisa", "Kayseri", "Samsun", "Sivrihisar", "Keşan", "Gelibolu", "Manavgat"):
        for x, y in map(proj, _places(name)[:1]):
            if not (60 < x < W - 200 and BOX[1] - 40 < y < BOX[3] + 60):
                continue
            box = (x - 8, y - 16, x + 16 + d.textlength(name, font=font), y + 16)
            if any(box[0] < t[2] and box[2] > t[0] and box[1] < t[3] and box[3] > t[1] for t in taken):
                continue
            taken.append(box)
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(203, 213, 225))
            d.text((x + 14, y), name, font=font, fill=(203, 213, 225), anchor="lm")


def _pin(d: ImageDraw.ImageDraw, xy, name: str, grow: float, accent: tuple) -> None:
    x, y = xy
    r = 13 * grow
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255), outline=accent, width=5)
    if grow >= 1:
        font = _font(34)
        tw = d.textlength(name, font=font)
        left = max(24, min(W - tw - 60, x - tw / 2 - 18))
        d.rounded_rectangle((left, y - 76, left + tw + 36, y - 24), radius=12, fill=(248, 250, 252))
        d.text((left + 18, y - 50), name, font=font, fill=(15, 23, 42), anchor="lm")


def _frame(base: Image.Image, route: dict, proj, t: float, accent: tuple) -> Image.Image:
    a, b = route["a"][1], route["b"][1]
    progress = max(0.0, min(1.0, (t - 0.8) / 4.5))
    progress = progress * progress * (3 - 2 * progress)
    top = BOX[1] - 130
    crop = base.crop((0, top, W, BOX[3] + 130))
    big = crop.resize((W * 2, crop.height * 2), Image.BILINEAR)
    d = ImageDraw.Draw(big)
    head = None
    for s in route["works"]:
        xy = [(x, y - top * 2) for x, y in (proj(q, 2) for q in s)]
        d.line(xy, fill=(120, 93, 40), width=10, joint="curve")  # henüz çizilmemiş: soluk
    for s in route["works"]:
        ts = [_t(q, a, b) for q in s]
        for (p, q), (u, v) in zip(zip(s, s[1:]), zip(ts, ts[1:])):
            if (u + v) / 2 > progress:
                continue
            x0, y0 = proj(p, 2)
            x1, y1 = proj(q, 2)
            d.line((x0, y0 - top * 2, x1, y1 - top * 2), fill=(251, 191, 36), width=16)
            d.ellipse((x1 - 8, y1 - top * 2 - 8, x1 + 8, y1 - top * 2 + 8), fill=(251, 191, 36))
            if head is None or max(u, v) > head[0]:
                head = (max(u, v), (x1, y1 - top * 2))
    if head and progress < 1:
        x, y = head[1]
        d.ellipse((x - 26, y - 26, x + 26, y + 26), fill=(255, 255, 255), outline=(251, 191, 36), width=8)
    img = base.copy()
    img.paste(big.resize(crop.size, Image.LANCZOS), (0, top))
    d = ImageDraw.Draw(img)
    _town_labels(d, route, proj)
    _pin(d, proj(a), route["a"][0], min(1.0, t / 0.6), accent)
    if progress >= 0.99:
        _pin(d, proj(b), route["b"][0], max(0.1, min(1.0, (t - 5.3) / 0.4)), accent)
    # Lejant ve zorunlu veri atfı
    font = _font(26)
    y = BOX[1] - 45
    d.rounded_rectangle((60, y - 28, 690 if route["open"] else 430, y + 28), radius=14, fill=(9, 20, 38))
    d.line((84, y, 134, y), fill=(251, 191, 36), width=10)
    d.text((148, y), "Yapımı süren", font=font, fill=(248, 250, 252), anchor="lm")
    if route["open"]:
        d.line((420, y, 470, y), fill=(226, 232, 240), width=6)
        d.text((484, y), "Açık kesim", font=font, fill=(248, 250, 252), anchor="lm")
    d.text((W - 60, y), "© OpenStreetMap", font=_font(20, False), fill=(148, 163, 184), anchor="rm")
    return img


def build(article: dict, out_mp4: Path, duration: float, accent: tuple = (214, 31, 38)) -> bool:
    """Güzergâh animasyonunu (yazısız 1080x1920 zemin) `out_mp4`'e yazar. Güzergâh yoksa ya da hata olursa False."""
    try:
        route = find_route(article)
        if not route:
            return False
        proj = _projector(route)
        base = _base(route, proj)
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", str(FPS), "-i", "-", *kalite.ARA_VIDEO, str(out_mp4)], stdin=subprocess.PIPE)
        last = None
        for i in range(int(duration * FPS)):
            t = i / FPS
            if last is None or t <= 6.0:  # sonrası sabit kare
                last = _frame(base, route, proj, t, accent).tobytes()
            ff.stdin.write(last)
        ff.stdin.close()
        if ff.wait(timeout=180) != 0:
            return False
        print(f"Güzergâh animasyonu: {route['road']} ({route['a'][0]} → {route['b'][0]})")
        return True
    except Exception as exc:
        print(f"::warning::Güzergâh animasyonu üretilemedi: {type(exc).__name__}: {exc}")
        return False
