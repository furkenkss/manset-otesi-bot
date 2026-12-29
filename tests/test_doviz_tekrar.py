"""Dolar/euro grafiği tekrar kilidi testleri (ağ yok). Çalıştır: python3 tests/test_doviz_tekrar.py"""
import os, sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot  # noqa: E402

PTS = [(f"{i:02d}.12", 42.0 + i / 100) for i in range(1, 21)]
published, result = [], {"ok": True}


def fake_publish(data, now_tr, cap, res, context):
    published.append((now_tr.strftime("%Y-%m-%d"), context))
    return result["ok"]


bot.video_reels.fetch_recent_quakes = lambda **k: ([], "")
bot.fetch_candidate_news = lambda *a, **k: []  # ocak/temmuzda zam videosu haber arar
bot.video_reels.fetch_fx_history = lambda *a, **k: PTS
bot.video_reels.render_data_reel = lambda *a, **k: {"credit": "", "records": []}
bot._publish_video_special = fake_publish
bot.save_posted = lambda data: None
bot.write_step_summary = lambda *a, **k: None


def run(data, start, days):
    """Her gün 12:15 Reels turu; grafik yayınlanan günleri döner."""
    published.clear()
    for i in range(days):
        bot.try_video_special_reel(start + timedelta(days=i), data, "")
    return [d for d, c in published if c == "fx_chart"]


def at(y, m, d):
    return datetime(y, m, d, 12, 15, tzinfo=bot.TR_TZ)


def test_existing_state_carried():
    # Canlı durum: 21 ve 22 Aralık'ta yayınlandı, kalıcı kayıt yok
    data = {"video_specials": {"2026-12-21": ["fx_chart"], "2026-12-22": ["day_list", "fx_chart"]}}
    assert run(data, at(2026, 12, 23), 40) == ["2027-01-21"]


def test_interval():
    days = run({}, at(2026, 12, 1), 90)
    assert days[0] == "2026-12-01" and len(days) == 3, days
    ds = [datetime.strptime(d, "%Y-%m-%d") for d in days]
    assert all((b - a).days >= 30 and b.weekday() < 5 for a, b in zip(ds, ds[1:])), days


def test_skipped_slot_goes_to_news():
    data = {"fx_chart_last": "2026-12-22"}
    assert bot.try_video_special_reel(at(2026, 12, 23), data, "") is False  # tur normal haber Reels'ine düşer


def test_failed_publish_does_not_lock():
    result["ok"] = False
    data = {"fx_chart_last": "2026-11-02"}
    try:
        assert run(data, at(2026, 12, 7), 2) == ["2026-12-07", "2026-12-08"]
        assert data["fx_chart_last"] == "2026-11-02"
    finally:
        result["ok"] = True


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("tamam:", name)
