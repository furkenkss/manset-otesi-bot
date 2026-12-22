"""Asgari ücret Reels testleri (ağ yok). Çalıştır: python3 tests/test_asgari_ucret.py"""
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import asgari_ucret as au  # noqa: E402
import bot  # noqa: E402

for bad in ("", "abc", "28.000", "335.00", "3.350", "33,500", "90.000"):
    try:
        au.parse_amount(bad)
    except ValueError:
        continue
    raise AssertionError(f"kabul edilmemeliydi: {bad!r}")
assert au.parse_amount("33.500,50 TL") == 33500.5 and au.parse_amount("33500") == 33500
assert round(au.NET_2026 / au.NET_RATIO, 2) == au.BRUT_2026  # 2026 tutarlarıyla sağlama

c = au.result_content("35.094,38")
assert "%25" in c["caption"] and "%25," not in c["caption"] and "35.094,38 TL" in c["title"], c["caption"]
assert "%20" in au.result_content("33.690,60")["caption"]  # sondaki sıfır düşerken tam sayı bozulmaz

assert au.HUNGER > au.NET_2026 / 2 and au.POVERTY > au.HUNGER * 2 and "2026" in au.LIMIT_MONTH
for x, word in ((au.HUNGER - 100, "100 TL altında"), (au.HUNGER + 100, "100 TL üstünde")):
    cap = au.result_content(au.dr._fmt_tr(x, 2))["caption"]
    assert f"açlık sınırının {word}" in cap and au.money(au.POVERTY) in cap, cap

k = au.result_content("36.521")  # gerçek karar (22.12.2026)
assert "%30\n" in k["caption"] and "36.521 TL" in k["title"] and "rüt" not in str(k), k["caption"]

T = bot.TR_TZ
assert au.meeting_open(datetime(2026, 12, 22, 16, 29, tzinfo=T))
assert not au.meeting_open(datetime(2026, 12, 22, 16, 30, tzinfo=T))
assert not au.meeting_open(datetime(2026, 12, 23, 10, 0, tzinfo=T))

pub = {"ok": False, "caps": []}
bot.DRY_RUN = False
bot.account_guard_gate = lambda *a: (True, 0)
bot.save_posted = lambda d: None
bot.write_step_summary = lambda *a: None
bot.push_reel_to_github = lambda: "u"
bot.video_reels.render_data_reel = lambda *a, **k: {"credit": "", "records": []}
bot.publish_reel = lambda u, cap: pub["caps"].append(cap) or pub["ok"]
data = {"daily_counts": {}}
now = datetime(2026, 12, 22, 16, 0, tzinfo=T)
os.environ["ASGARI_NET"] = ""
assert not bot.run_asgari_ucret(now, data) and not data["asgari_ucret"]  # yayın başarısızsa kilit yazılmaz
pub["ok"] = True
assert bot.run_asgari_ucret(now, data) and data["asgari_ucret"]["toplanti"]
assert not bot.run_asgari_ucret(now, data) and len(pub["caps"]) == 2  # ikinci kez yayınlanmaz
assert "28.075,50 TL" in pub["caps"][-1] and "bugün açıklanmayabilir" in pub["caps"][-1]
# Toplantı kaydı, kararın haberini 24 saatlik tekrar kilidine takmamalı
assert not bot._is_duplicate_event_24h("Asgari ücret belli oldu: 2027 net asgari ücret 35.094 TL",
                                       "Bakan Işıkhan yeni asgari ücreti açıkladı.", data.get("today_items", []))
os.environ["ASGARI_NET"] = "35.094,38"
assert bot.run_asgari_ucret(now, data) and pub["caps"][-1].startswith("SON DAKİKA: 2027 asgari ücreti net 35.094,38 TL")
assert data["today_items"][-1]["title"].startswith("2027 asgari ücreti net")
print("TAMAM")
