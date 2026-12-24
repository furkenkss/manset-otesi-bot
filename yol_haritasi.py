"""Ulaşım projesi haberlerine (otoyol, yol, hızlı tren, metro, tünel, köprü) güzergâh animasyonu (kullanıcı isteği 24.12.2026: "tamamlanacak yol bölümünü animasyonla göster").

Güzergâh uydurulmaz: `geo/yollar.json` (OpenStreetMap verisi; `araclar/yol_verisi.py` ile yenilenir) içinde yapımı
süren kesim, haberdeki "A-B Otoyolu/Hızlı Tren/Duble Yol" adının iki ucuna da gerçekten uzanıyorsa ya da proje
(tünel, köprü, çevre yolu, metro hattı) haberde adıyla geçiyorsa çizilir. Eşleşme yoksa, haber yapım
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
BOX = (110, 545, 970, 920)  # güzergâhın sığdırıldığı alan: lejant ve uç etiketlerinin altı, başlığın üstü
_KY = 111.0

_WORD = r"[A-ZÇĞİÖŞÜ][a-zçğıöşü]+"
# "A-B Otoyolu / Hızlı Tren / Duble Yol ...": uçlar adıyla yazan hatlar
_KINDS = (
    ("o", r"[Oo]toyol"),
    ("r", r"(?:[Yy]üksek [Hh]ızlı|[Hh]ızlı [Tt]ren|YHT|[Dd]emiryolu|[Tt]ren [Hh]attı)"),
    ("y", r"(?:[Dd]uble [Yy]ol|[Bb]ölünmüş [Yy]ol|[Kk]arayolu|[Yy]olu)"),
)
_PHASE_RE = re.compile(r"yapım|inşa|tamamlan(?:ınca|acak|ması|ıyor)|açılacak|hizmete (?:girecek|alınacak)|sona (?:doğru|yaklaş)|"
                       r"çalışmalar|temel(?:i)? at|düş(?:ecek|üyor)|in(?:ecek|iyor)|kısal(?:acak|ıyor|tacak)|ilerleme|kazı|"
                       r"ışık görün|raylar|test sürüş", re.I)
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
    s = (s or "").replace("İ", "i").replace("I", "ı").lower().replace("–", "-").replace("’", "'")
    return " ".join(s.split())


def _km(a, b) -> float:
    kx = _KY * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * _KY)


def _places(name: str) -> list:
    """Adı `name` olan yerleşim ve kavşaklar ("Malkara", "Malkara 1")."""
    key = _fold(name)
    d = _data()
    centers = [(n, lon, lat) for n, lat, lon, *_ in load_geo().get("cities", [])]  # il merkezleri
    return [(x, y) for n, x, y in d["yerler"] + d["kavsaklar"] + centers if re.sub(r"\s*\d+$", "", _fold(n)) == key]


def _project(name: str) -> str:
    """Aynı projenin farklı yazımları tek anahtarda toplanır."""
    s = re.sub(r"\(.*?\)", " ", _fold(name))
    s = re.sub(r"\b(?:yüksek (?:hızlı|standartlı) demiryolu|hızlı (?:tren|demiryolu)(?: hattı)?|projesi|inşaatı|güzergahı)\b", " ", s)
    return " ".join(s.replace(" - ", "-").split())


def _groups(kinds: str) -> dict:
    """Yapımı süren projeler: anahtar → (görünen ad, parçalar)."""
    out: dict = {}
    for name, uc, kind, pts in _data()["yollar"]:
        if uc and name and kind in kinds:
            out.setdefault(_project(name), (name, []))[1].append(pts)
    return out


def _by_ends(text: str, kind: str, word: str) -> dict | None:
    """Haberdeki "A-B <tür>" hattı: yapımdaki kesim iki uca da uzanıyorsa."""
    for m in re.finditer(rf"\b({_WORD})\s*[-–]\s*(?:{_WORD}\s*[-–]\s*)*({_WORD})\s+{word}", text):
        ends = [_places(m.group(1)), _places(m.group(2))]
        if not all(ends):
            continue
        best = None
        for name, segs in _groups(kind + ("t" if kind == "y" else "")).values():
            # Her uç için: yapımdaki kesime en yakın (uzaklık, yer)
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
                best = (score, {"road": name, "kind": kind, "a": (m.group(1), a), "b": (m.group(2), b), "works": inside})
        if best:
            return best[1]
    return None


def _ends_of(segs: list) -> tuple:
    """Birbirine en uzak iki nokta (çizim yönü: batıdan doğuya)."""
    pts = [q for s in segs for q in s]
    far = max(pts, key=lambda q: _km(q, pts[0]))
    other = max(pts, key=lambda q: _km(q, far))
    return tuple(sorted([far, other]))


def _by_name(text: str) -> dict | None:
    """Adıyla anılan tünel, köprü, çevre yolu ya da metro hattı."""
    low = _fold(text)
    for key, (name, segs) in _groups("tym").items():
        if "metro" in key or "bursaray" in key:
            parts = [p.strip() for p in re.sub(r"\bm\d+[ab]?\b|metro(?:su)?|hattı|etap|\d+\.", " ", key).split("-")]
            if "metro" not in low or len(parts) < 2 or not all(p and re.search(rf"\b{re.escape(p)}\b", low) for p in parts):
                continue
            kind, label = "m", "-".join(re.findall(_WORD, name)[:2]) + " metrosu"
        else:
            # "tünel inşaatı", "T2 tüneli", "çevre yolu" gibi genel adlar eşleşmez: ayırt edici bir sözcük şart
            own = [w for w in re.split(r"[\s-]+", key) if len(w) > 2 and not re.match(
                r"(?:tünel|köprü|viyadü|çevre|yolu?\b|duble|bölünmüş|kuzey|güney|doğu|batı|t-?\d)", w)]
            if not own or not re.search(r"tünel|köprü|viyadük|yol", key):
                continue
            stem = re.sub(r"(tünel|köprü|yol)(?:i|ü|su|u)?$", r"\1", key)
            if not re.search(rf"\b{re.escape(stem)}", low):
                continue
            kind, label = "t", re.sub(r"\s*\(.*?\)|\s+(?:Projesi|İnşaatı)\b", "", name)
        a, b = _ends_of(segs)
        return {"road": name, "kind": kind, "label": label, "a": (None, a), "b": (None, b), "works": segs}
    return None


def find_route(article: dict) -> dict | None:
    text = f"{article.get('title', '')}. {article.get('summary', '')}"
    if _SKIP_RE.search(text) or not _PHASE_RE.search(text):
        return None
    route = None
    for kind, word in _KINDS:
        route = _by_ends(text, kind, word)
        if route:
            break
    route = route or _by_name(text)
    if route:
        names = {n for n, segs in [(route["road"], 0)]}
        route["open"] = [p for n, uc, _k, p in _data()["yollar"] if n in names and not uc]
    return route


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
    # Kısa tünel/metro aşırı yakınlaşmasın: çevresi görünsün
    least = {"t": 14.0, "m": 14.0}.get(route["kind"], 0.0)
    if least:
        scale = min(scale, (BOX[2] - BOX[0]) / (least / _KY))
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
    for _n, uc, kind, p in d_["yollar"]:
        xy = visible(p)
        if xy and not uc and kind in "oyt":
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
    """Güzergâh çevresindeki yerleşim adları: önce il merkezleri, sonra yakın yerler (en çok 6, üst üste binmeden)."""
    font = _font(24, False)
    taken = []
    for name, pt in (route["a"], route["b"]):
        if name:
            x, y = proj(pt)
            taken.append((x - 150, y - 90, x + 150, y + 40))
    way = [proj(q) for s in route["works"] for q in s[::4] + s[-1:]]
    centers = [(n, (lon, lat)) for n, lat, lon, *_ in load_geo().get("cities", [])]
    others = sorted(((n, (x, y)) for n, x, y in _data()["yerler"]),
                    key=lambda it: min(math.dist(proj(it[1]), w) for w in way[::3] or way))
    count = 0
    for name, pt in centers + others:
        x, y = proj(pt)
        if count >= 6 or not (60 < x < W - 220 and BOX[1] - 10 < y < BOX[3] + 30):
            continue
        box = (x - 40, y - 34, x + 46 + d.textlength(name, font=font), y + 34)
        if any(box[0] < t[2] and box[2] > t[0] and box[1] < t[3] and box[3] > t[1] for t in taken) \
                or any(box[0] < wx < box[2] and box[1] < wy < box[3] for wx, wy in way):
            continue
        taken.append(box)
        count += 1
        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(203, 213, 225))
        d.text((x + 14, y), name, font=font, fill=(203, 213, 225), anchor="lm")


def _pin(d: ImageDraw.ImageDraw, xy, name: str, grow: float, accent: tuple) -> None:
    x, y = xy
    r = 13 * grow
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255), outline=accent, width=5)
    if grow >= 1 and name:
        _label(d, xy, name)


def _label(d: ImageDraw.ImageDraw, xy, name: str) -> None:
    x, y = xy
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
    _pin(d, proj(a), route["a"][0] or "", min(1.0, t / 0.6), accent)
    if progress >= 0.99 and not route["a"][0]:  # adıyla eşleşen proje: tek etiket
        _pin(d, proj(b), "", max(0.1, min(1.0, (t - 5.3) / 0.4)), accent)
        mid = min((q for s in route["works"] for q in s), key=lambda q: abs(_t(q, a, b) - 0.5))
        _label(d, proj(mid), route["label"])
    elif progress >= 0.99:
        _pin(d, proj(b), route["b"][0], max(0.1, min(1.0, (t - 5.3) / 0.4)), accent)
    # Lejant ve zorunlu veri atfı
    font = _font(26)
    y = BOX[1] - 120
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
