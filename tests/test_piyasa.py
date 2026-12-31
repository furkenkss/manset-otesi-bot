"""Piyasalar kartı: güncel veride dört satır; bayat veri, hafta sonu ve eksik veride kart yok."""
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import piyasa  # noqa: E402

data = {"Update_Date": "2026-12-25 09:44:55", "USD": {"Selling": 51.6222, "Change": -0.06},
        "EUR": {"Selling": 55.2974, "Change": 0}, "GRA": {"Selling": 6032.22, "Change": -0.05},
        "XU100": {"Selling": 11094.44, "Change": 1.32}}
rows = piyasa.rows(data, datetime(2026, 12, 25, 9, 45))
assert rows == ["▼ Dolar: 51,62 TL (%0,06)", "• Euro: 55,30 TL (%0,00)", "▼ Gram altın: 6.032 TL (%0,05)",
                "▲ BIST 100 (son kapanış): 11.094 puan (%1,32)"], rows
assert "BIST 100:" in piyasa.rows(data, datetime(2026, 12, 25, 18, 0))[-1]
assert piyasa.rows(data, datetime(2026, 12, 26, 10, 0)) == []  # cumartesi
assert piyasa.rows(data, datetime(2026, 12, 28, 10, 0)) == []  # bayat veri
assert piyasa.rows({"Update_Date": "2026-12-25", "USD": data["USD"]}, datetime(2026, 12, 25, 11, 0)) == []
assert piyasa.rows({}, datetime(2026, 12, 25, 11, 0)) == []


# Anlık kesinti (30.12.2026): denemeler arasında beklenir, kaynak dönünce veri alınır
class Net:
    def __init__(self, fails):
        self.fails, self.status_code = fails, 200

    def get(self, *a, **k):
        self.fails -= 1
        if self.fails >= 0:
            raise ConnectionError("RemoteDisconnected")
        return self

    def json(self):
        return data


waits = []
piyasa.time = SimpleNamespace(sleep=waits.append)
assert piyasa.fetch(Net(2)) == data and waits == [0, 20, 60], waits
assert piyasa.fetch(Net(3)) == {}

# Kapanışta veri yoksa günün son gönderi hakkı 20:15 turuna kalır; toplam gönderi 7'yi aşmaz
import bot  # noqa: E402

published = []
bot.save_posted = bot.write_step_summary = bot.build_house_card_image = lambda *a, **k: None
bot.upload_to_imgbb = str
bot.publish_feed_post = lambda url, cap: published.append(cap) or True


def turn(hour, minute, posts, market, day=25):
    """(tur bitti mi, gün sonundaki gönderi sayısı); tur bitmediyse normal haber çıkar."""
    now = datetime(2026, 12, day, hour, minute)
    key = now.strftime("%Y-%m-%d")
    # ekonomi takvimi bu testin konusu değil: yalnız cuma/cumartesi günleri kullanılır
    state = {"daily_counts": {key: {"posts": posts}}, "special_days": {key: ["top5_morning", "markets_open"]}}
    bot.piyasa.fetch = lambda: market
    return bot.try_house_special_card("post", now, state, "25 Aralık"), state["daily_counts"][key]["posts"]


bot.SKIP_JITTER = False
assert turn(18, 31, 6, {}) == (True, 6) and not published  # hak saklanır
assert turn(20, 15, 6, data) == (True, 7) and len(published) == 1  # kart çıkar
assert turn(20, 15, 6, {}) == (False, 6)  # yine veri yok: haber çıkar
assert turn(18, 31, 5, {}) == (False, 5)  # iki hak var: haber çıkar, 20:15'te hâlâ yer kalır
assert turn(18, 31, 6, {}, day=26) == (False, 6)  # cumartesi kart zaten yok
bot.SKIP_JITTER = True
assert turn(18, 31, 6, {}) == (False, 6)  # elle çalıştırma
assert len(published) == 1
print("OK")
