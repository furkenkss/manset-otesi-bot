""""1 Ocak'ta neler değişiyor?" ve "Yarın ne var?" (ağ yok). Çalıştır: python3 tests/test_yeni_yil_yarin.py"""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import os
os.environ["YARIN_REELS"] = "1"  # akışta kapalı; kod yolu yine denenir
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import yarin  # noqa: E402
import yeni_yil  # noqa: E402

TR = timezone(timedelta(hours=3))


def at(y, m, d, h):
    return datetime(y, m, d, h, tzinfo=TR)


def test_new_year_window_and_lock():
    assert not yeni_yil.due({}, at(2026, 12, 31, 9))
    assert yeni_yil.due({}, at(2026, 12, 31, 14))
    assert not yeni_yil.due({}, at(2027, 1, 1, 18))
    data = {}
    yeni_yil.mark_done(data, at(2026, 12, 31, 14))
    assert not yeni_yil.due(data, at(2026, 12, 31, 20))


def test_new_year_content_only_sourced():
    c = yeni_yil.content()
    assert len(c["scenes"]) >= 4 and "36.521,10 TL" in c["caption"] and c["caption"].count("#") <= 5
    assert all(i.get("kaynak") for i in yeni_yil.load_items())


def test_tomorrow_events():
    cal, econ = yarin._calendar(), yarin._econ_events()
    assert [e[0] for e in yarin.events(date(2026, 12, 25), cal, econ)] == ["SSK emeklisi (4A)", "Bağ-Kur emeklisi (4B)"]
    assert any(e[0].startswith("Enflasyon") for e in yarin.events(date(2027, 1, 4), cal, econ))  # 3 Ocak pazar
    assert not yarin.events(date(2026, 12, 26), cal, econ)  # cumartesi: ödeme günü yazılmaz
    assert any(e[0].startswith("Merkez") for e in yarin.events(date(2027, 1, 21), cal, econ))


def test_tomorrow_skips_empty_day():
    assert yarin.content(at(2027, 1, 7, 21)) is None
    c = yarin.content(at(2026, 12, 24, 21))
    assert "25 Aralık Cuma" in c["caption"] and c["caption"].count("#") <= 5


def test_tomorrow_once_a_day():
    data = {}
    assert yarin.due(data, at(2026, 12, 24, 21)) and not yarin.due(data, at(2026, 12, 24, 15))
    yarin.mark_done(data, at(2026, 12, 24, 21))
    assert not yarin.due(data, at(2026, 12, 24, 23))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK")
