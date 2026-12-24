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
    y._cache = {"yollar": [["Deneme Otoyolu", 1, "o", road], ["Deneme Otoyolu", 0, "o", [[27.0, 41.0], [26.8, 40.9]]],
                          ["Ilgaz Dağı Tüneli", 1, "t", [[33.7, 41.0], [33.75, 41.05]]], ["Tünel İnşaatı", 1, "t", [[33.0, 40.0], [33.1, 40.0]]],
                          ["M9 Yıldıztepe - Gülbahçe Metro Hattı", 1, "m", [[29.0, 41.0], [29.1, 41.02]]],
                          ["Kınalı-Malkara Hızlı Tren Hattı", 1, "r", road]],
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


def test_tren_tunel_metro():
    _fake()
    f = lambda title: y.find_route({"title": title, "summary": ""})
    assert f("Kınalı-Malkara Hızlı Tren hattının yapımı sürüyor")["kind"] == "r"
    assert f("Ilgaz Dağı Tüneli'nde kazı çalışmaları sürüyor")["kind"] == "t"
    assert f("Yıldıztepe-Gülbahçe metro hattının yapımı sürüyor")["kind"] == "m"
    assert not f("Yeni tünel inşaatı sürüyor") and not f("Gülbahçe'de metro çalışmaları")
    assert not f("Ilgaz Dağı Tüneli'nde kaza: çalışmalar aksadı")


def test_gercek_veri():
    y._cache = None
    r = y.find_route(NEWS)
    assert r and "Kınalı" in r["road"], r
    assert not y.find_route({"title": "İstanbul-İzmir Otoyolu çalışmaları", "summary": ""})


if __name__ == "__main__":
    test_eslesme()
    test_tren_tunel_metro()
    test_gercek_veri()
    print("OK")
