"""geo/yollar.json üretir: Türkiye otoyolları (açık + yapımı süren), yapımı süren yol, tren, metro, tünel ve köprüler, il kara sınırları ve yerleşim adları.

Kaynak: Overture Maps açık verisi (OpenStreetMap'ten derlenir, ODbL; videoda "© OpenStreetMap" yazılır), S3'ten
anahtarsız okunur. Elle çalışır (pip install pyarrow): `python araclar/yol_verisi.py [sürüm]`.
Yol durumu eskidikçe yenile: yapımı biten kesim veride "yapımda" kalırsa animasyon yanlış bilgi gösterir.
"""
import json
import os
import struct
import sys
import urllib.request
import re
from datetime import date
from pathlib import Path

import pyarrow.dataset as ds
import pyarrow.fs as fs

OUT = Path(__file__).resolve().parent.parent / "geo" / "yollar.json"
BUCKET = "overturemaps-us-west-2"
BOX = (25.6, 35.8, 44.9, 42.2)  # batı, güney, doğu, kuzey


def latest_release() -> str:
    url = f"https://{BUCKET}.s3.us-west-2.amazonaws.com/?list-type=2&prefix=release/&delimiter=/"
    return sorted(re.findall(r"<Prefix>release/([^<]+)/</Prefix>", urllib.request.urlopen(url, timeout=30).read().decode()))[-1]


def read(release: str, theme: str, typ: str, columns: list, extra):
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"),
                         tls_ca_file_path=os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE"))
    d = ds.dataset(f"{BUCKET}/release/{release}/theme={theme}/type={typ}", filesystem=s3, format="parquet")
    box = ((ds.field("bbox", "xmin") < BOX[2]) & (ds.field("bbox", "xmax") > BOX[0])
           & (ds.field("bbox", "ymin") < BOX[3]) & (ds.field("bbox", "ymax") > BOX[1]))
    return d.to_table(columns=columns, filter=box & extra).to_pylist()


def rings(wkb: bytes) -> list:
    """WKB LineString / Polygon / MultiPolygon → nokta listeleri (çokgende yalnız dış halka)."""
    pos = 0

    def take(fmt):
        nonlocal pos
        v = struct.unpack_from("<" + fmt, wkb, pos)
        pos += struct.calcsize("<" + fmt)
        return v

    def points():
        n = take("I")[0]
        return [take("dd") for _ in range(n)]

    def geom():
        _order, kind = take("BI")
        if kind == 2:
            return [points()]
        if kind == 3:
            return [points() for _ in range(take("I")[0])][:1]
        return [r for _ in range(take("I")[0]) for r in geom()]
    return geom()


def simplify(pts: list, tol: float) -> list:
    """Douglas-Peucker (derece cinsinden)."""
    keep = {0, len(pts) - 1}
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        best, idx = 0.0, None
        for i in range(a + 1, b):
            px, py = pts[i]
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length)) if length else 0.0
            d = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if d > best:
                best, idx = d, i
        if idx is not None and best > tol * tol:
            keep.add(idx)
            stack += [(a, idx), (idx, b)]
    return [[round(pts[i][0], 4), round(pts[i][1], 4)] for i in sorted(keep)]


def _kind(name: str, cls: str, subtype: str) -> str:
    """o: otoyol, y: öteki karayolu, r: demiryolu, m: metro, t: tünel/köprü."""
    if subtype == "rail":
        return "m" if cls == "subway" or "Metro" in name or "Bursaray" in name else "r"
    if re.search(r"Tünel|Köprü(?!lü)|Viyadü", name) and not re.search(r"Cadde|Sokak|Bağlantı|Kavşağı", name):
        return "t"
    return "o" if cls == "motorway" else "y"


def transport(release: str) -> tuple[list, list]:
    """Otoyolların hepsi; öteki yol, tren ve metroda yalnız yapımı süren projeler (ve aynı adlı açık kesimleri)."""
    rows = read(release, "transportation", "segment", ["geometry", "names", "road_flags", "rail_flags", "class", "subtype"],
                (ds.field("subtype") == "rail") | ds.field("class").isin(["motorway", "trunk", "primary"]))
    items = []
    for r in rows:
        name = (r["names"] or {}).get("primary") or ""
        if not re.search(r"[a-zçğıöşü]", name) or re.search(r"[^\x00-\u024f\s’–]", name):
            name = ""  # adsız ya da komşu ülke alfabesi
        uc = any("is_under_construction" in f["values"] for k in ("road_flags", "rail_flags") for f in (r[k] or []))
        items.append((name, uc, r["class"], r["subtype"], r["geometry"]))
    projects = {n for n, uc, *_ in items if uc and n}
    cells = {(round(x * 5), round(y * 5)) for n, uc, c, _s, g in items if uc and n and c != "motorway" for x, y in rings(g)[0]}
    roads, junctions = [], []
    for name, uc, cls, subtype, geom in items:
        pts = rings(geom)[0]
        near = cls == "trunk" and (round(pts[0][0] * 5), round(pts[0][1] * 5)) in cells  # harita bağlamı
        if not (cls == "motorway" or name in projects or near):
            continue
        pts = simplify(pts, 0.0004 if uc else 0.0012)
        if "Kavşağı" in name:
            junctions.append([name.replace(" Kavşağı", ""), pts[0][0], pts[0][1]])
            name = ""
        roads.append([name, 1 if uc else 0, _kind(name, cls, subtype), pts])
    return roads, junctions


def main() -> None:
    release = sys.argv[1] if len(sys.argv) > 1 else latest_release()
    roads, junctions = transport(release)
    towns = []
    for r in read(release, "divisions", "division", ["geometry", "names", "subtype", "class", "country"],
                  ds.field("country") == "TR"):
        if r["subtype"] in ("locality", "county") and r["class"] in ("megacity", "city", "town", None):
            lon, lat = struct.unpack_from("<dd", r["geometry"], 5)
            towns.append([(r["names"] or {}).get("primary") or "", round(lon, 4), round(lat, 4)])
    land = []
    for r in read(release, "divisions", "division_area", ["geometry", "subtype", "country", "is_land"],
                  (ds.field("country") == "TR") & (ds.field("subtype") == "region") & (ds.field("is_land") == True)):  # noqa: E712
        land += [s for s in (simplify(p, 0.002) for p in rings(r["geometry"])) if len(s) > 4]
    # Yalnız otoyola yakın yerleşimler tutulur (~15 km)
    cells = {(round(x * 8), round(y * 8)) for _n, _uc, _k, pts in roads for x, y in pts}
    towns = [t for t in towns if any((round(t[1] * 8) + i, round(t[2] * 8) + j) in cells for i in (-1, 0, 1) for j in (-1, 0, 1))]
    out = {"_lisans": "© OpenStreetMap katkıcıları (ODbL), Overture Maps Foundation", "surum": release,
           "tarih": date.today().isoformat(), "yollar": roads, "kavsaklar": junctions, "yerler": towns, "kara": land}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(roads)} yol parçası, {len(towns)} yer, {len(land)} kara halkası, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
