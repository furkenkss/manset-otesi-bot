# -*- coding: utf-8 -*-
"""Otoyol güzergâh animasyonu: yalnız veride gerçekten yapımda olan kesim çizilir (24.12.2026)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import yol_haritasi as y  # noqa: E402

NEWS = {"title": "İstanbul-Tekirdağ arası 1 saatin altına düşüyor",
        "summary": "Kınalı-Malkara Otoyolu’nun tamamlanması ile ulaşım süresi 1 saatin altına düşecek."}


def _fake():
    road = [[28.0 - i * 0.05, 41.0] for i in range(21)]  # 28.0 → 27.0
    y._cache = {"yollar": [["Deneme Otoyolu", 1, road], ["Deneme Otoyolu", 0, [[27.0, 41.0], [26.8, 40.9]]]],
                "kavsaklar": [["Kınalı", 28.0, 41.01]], "yerler": [["Malkara", 27.0, 41.02], ["Uzakköy", 25.9, 41.0]],
                "kara": []}


def test_eslesme():
    _fake()
    r = y.find_route(NEWS)
    assert r and r["a"][0] == "Kınalı" and r["b"][0] == "Malkara" and r["open"]
    # kaza haberi, yapımla ilgisiz haber, adı verilmeyen ya da yapımda kesimi olmayan güzergâh → animasyon yok
    assert not y.find_route({"title": "Kınalı-Malkara Otoyolu'nda kaza: 2 yaralı", "summary": "yapım"})
    assert not y.find_route({"title": "Kınalı-Malkara Otoyolu'nda yoğunluk", "summary": ""})
    assert not y.find_route({"title": "Yeni otoyol tamamlanacak", "summary": ""})
    assert not y.find_route({"title": "Kınalı-Uzakköy Otoyolu yapımı sürüyor", "summary": ""})


def test_gercek_veri():
    y._cache = None
    r = y.find_route(NEWS)
    assert r and "Kınalı" in r["road"], r
    assert not y.find_route({"title": "İstanbul-İzmir Otoyolu çalışmaları", "summary": ""})


if __name__ == "__main__":
    test_eslesme()
    test_gercek_veri()
    print("OK")
