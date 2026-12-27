"""27.12.2026 günlük denetimi (ağ yok): hafta sonu piyasa kartı 'kaçan' sayılmaz, zirve yarışı geçişi hata değil."""
import importlib
import os
import sys
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import son_denetim

bot = importlib.import_module("bot")

assert "Zirve yarışı animasyonunda" in son_denetim._PROMPT
for day, expected in ((27, False), (29, True)):  # 26.12 cumartesi, 28.12 pazartesi
    now = datetime(2026, 12, day, 8, 0)
    data = {"daily_counts": {f"2026-12-{day - 1}": {"posts": 1}}, "special_days": {}}
    sent = []
    with mock.patch.object(bot, "send_ops_notification", lambda t, m, **k: sent.append(m)):
        bot.maybe_send_daily_report(data, now)
    assert ("markets_open" in sent[0]) is expected, (day, sent)
print("TAMAM")
