"""Spam kısıtı (code 4 + 2207051) önleme testleri; sahte requests/time, ağ yok.
Çalıştır: python3 tests/test_spam_korumasi.py"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import account_guard as ag  # noqa: E402
import ops_plus  # noqa: E402
import bot  # noqa: E402

TR = timezone(timedelta(hours=3))


def check(cond, msg):
    assert cond, msg
    print("OK ", msg)


class R:
    def __init__(self, status=200, payload=None, text=None):
        self.status_code = status
        self._p = payload if payload is not None else {}
        self.text = text if text is not None else json.dumps(self._p)

    def json(self):
        return self._p


def fresh():
    data = {}
    ag.bind(data, None)
    ag._last_publish_mono = 0
    return data


class FakeReq:
    def __init__(self):
        self.calls = []

    def get(self, url, **kw):
        self.calls.append(("GET", url))
        return R(200, {"data": [{"id": "c1", "text": "bedava bonus http://x.com"}]})

    def post(self, url, **kw):
        self.calls.append(("POST", url))
        return R(200, {"id": "x"})


now_tr = datetime(2026, 12, 20, 15, 0, tzinfo=TR)
now = now_tr.timestamp()

# 1) İlk yorum varsayılan kapalı; ENABLE_FIRST_COMMENT=1 ile açılır
fresh()
os.environ.pop("ENABLE_FIRST_COMMENT", None)
fr = FakeReq()
res = ops_plus.post_first_summary_comment("m1", "özet", "tok", requests_mod=fr)
check(res.get("posted") is False and not fr.calls, "ilk yorum varsayılan kapalı, Graph çağrısı yok")
os.environ["ENABLE_FIRST_COMMENT"] = "1"
res = ops_plus.post_first_summary_comment("m1", "özet", "tok", requests_mod=fr)
check(res.get("posted") is True and fr.calls, "ENABLE_FIRST_COMMENT=1 ile açılır")
os.environ.pop("ENABLE_FIRST_COMMENT")

# 1b) Spam yorum gizleme: yayından hemen sonra yok, 30 dk sonra var, sonra 6 saat yok
fresh()
fr = FakeReq()
ag.record_publish("feed")
r = ops_plus.hide_spam_comments_via_api("m1", "tok", requests_mod=fr)
check(r.get("skipped") and not fr.calls, "yayından hemen sonra yorum gizleme çağrısı yok")
check(ag.comment_cleanup_allowed(now=ag._last_publish_ts() + 31 * 60), "yayından 31 dk sonra izinli")
fresh()
ag._state()["log"].append([now - 8 * 3600, "feed"])
t0 = now
check(ag.comment_cleanup_allowed(now=t0), "ilk temizlik izinli")
ag.note_comment_cleanup(now=t0)
check(not ag.comment_cleanup_allowed(now=t0 + 5 * 3600), "temizlikten 5 saat sonra yok")
check(ag.comment_cleanup_allowed(now=t0 + 6 * 3600 + 1), "6 saat sonra izinli")

# 2) Tur içi yayın aralığı 75-150 sn
fresh()
slept = []
ag.record_publish("feed")
for _ in range(20):
    slept.clear()
    ag._last_publish_mono = __import__("time").monotonic()
    ag.pace_before_publish(sleep_fn=lambda s: slept.append(s))
    check(slept and 73 <= slept[0] <= 150, f"tur içi bekleme 75-150 sn aralığında ({slept[0]})") if _ in (0, 19) else None
    assert slept and 73 <= slept[0] <= 150

# 3) Isınma kuralları
d = fresh()
st = ag._state()
until = now - 10 * 60   # soğuma 10 dk önce bitti
st["cooldown_until"] = until
ok, wait, why = ag.check_turn("reel", now_tr)
check(ok and wait >= 5 * 60, f"ısınma: soğuma bitimine 15 dk dolmadan ilk tur ertelenir ({wait} sn)")
st["cooldown_until"] = now - 20 * 60
ok, wait, _ = ag.check_turn("reel", now_tr)
check(ok and wait == 0, "ısınma: 15 dk geçtiyse ilk tur serbest")
st["log"].append([now - 10 * 60, "feed"])
ok, wait, _ = ag.check_turn("story", now_tr)
check(ok and wait >= 15 * 60, f"ısınma: son yayından 25 dk dolmadan bekletir ({wait} sn)")
st["cooldown_until"] = now - 4 * 3600
ok, wait, _ = ag.check_turn("story", now_tr)
check(wait < 15 * 60, "ısınma 3 saat sonra biter (normal 8 dk kuralı)")
# turda ikinci yayın
st["cooldown_until"] = now - 20 * 60
ag._last_publish_mono = 0
check(not ag.warmup_blocks_second_publish(now), "ısınmada henüz yayın yoksa ilk yayın serbest")
ag._last_publish_mono = __import__("time").monotonic()
check(ag.warmup_blocks_second_publish(now), "ısınmada turda ikinci yayın (Story) engellenir")
bot.DRY_RUN = False
bot.SKIP_JITTER = False
real_now = __import__("time").time()
st["cooldown_until"] = real_now - 20 * 60
check(bot._publish_halted(), "bot._publish_halted ısınmada ikinci yayını durdurur")
st["cooldown_until"] = real_now - 5 * 3600
check(not bot._publish_halted(), "ısınma bitince engel yok")

# 4) Hashtag <=5, CTA dönüşümü, ilk satır tekrarı
fresh()
for cat in ("GÜNDEM", "EKONOMİ", "TEKNOLOJİ", "DÜNYA"):
    for _ in range(30):
        tags = bot.build_dynamic_hashtags(cat, "Dolar ve altın zam faiz borsa", is_breaking=True).split()
        assert len(tags) <= 5, tags
check(True, "build_dynamic_hashtags en çok 5 etiket")
sets = {bot.build_dynamic_hashtags("GÜNDEM", "x") for _ in range(40)}
check(len(sets) > 3, f"hashtag seti dönüşümlü ({len(sets)} farklı)")
long_cap = "Başlık\n\nmetin\n#a #b #c #d #e #f #g\n#a"
out = ag.limit_hashtags(long_cap)
check(len(ag._HASHTAG_RE.findall(out)) == 5 and "#f" not in out, "limit_hashtags fazlasını siler")
prev = None
for i in range(40):
    cta = bot.follow_cta_line("news", f"haber {i % 3}")
    assert cta != prev, "aynı CTA üst üste"
    prev = cta
check(True, "follow_cta_line aynı cümleyi üst üste vermez (40 deneme)")
prev = None
for i in range(40):
    line = bot.reel_follow_line("aynı")
    assert line != prev
    prev = line
check(True, "reel_follow_line aynı satırı üst üste vermez")
d = fresh()
cap = "[GÜNDEM] Aynı başlık\n\nmetin #a"
c1 = ag.finalize_caption(cap, now=now)
ag.record_publish("feed", now=now, caption=c1)
c2 = ag.finalize_caption(cap, now=now + 3600)
check(c2.splitlines()[0] != c1.splitlines()[0], "24 saat içinde aynı ilk satır değiştirilir")
c3 = ag.finalize_caption(cap, now=now + 25 * 3600)
check(c3.splitlines()[0] == c1.splitlines()[0], "24 saat sonra aynı ilk satıra izin")

# 5) 2207051 sonrası media_publish yeniden denenmez
fresh()
calls = []
BODY = json.dumps({"error": {"message": "Application request limit reached", "code": 4, "error_subcode": 2207051}})


def post(url, **kw):
    calls.append(url)
    return R(403, text=BODY)


bot.requests.post = post
bot.time.sleep = lambda *_: None
bot.DRY_RUN = True  # pace ve günlük karışmasın
bot.son_denetim.consume_pass = lambda: True
resp = bot._post_media_publish("cid")
check(len([c for c in calls if c.endswith("/media_publish")]) == 1, "2207051 sonrası media_publish tek istek (yeniden deneme yok)")

# 6) telegram_sync Graph'a gitmez
src = (ROOT / "telegram_sync.py").read_text(encoding="utf-8")
check("graph.facebook.com" not in src and "GRAPH_BASE" not in src, "telegram_sync.py Graph API çağırmaz")

# 7) Workflow timeout jitter + yayın süresine yeter
wf = (ROOT / ".github/workflows/instagram_news_bot.yml").read_text(encoding="utf-8")
check("timeout-minutes: 45" in wf, "workflow timeout 45 dk")
print("TÜM TESTLER GEÇTİ")
