"""Yayın doğrulama testleri (sahte requests). Çalıştır: python3 tests/test_publish_verify.py"""
import json, os, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("IG_USER_ID", "123")
os.environ.setdefault("IG_ACCESS_TOKEN", "tok")
import bot, account_guard  # noqa: E402

LIMIT_BODY = json.dumps({"error": {"message": "Application request limit reached", "code": 4, "error_subcode": 2207051}})


class R:
    def __init__(self, status=200, payload=None, text=None):
        self.status_code = status
        self._p = payload if payload is not None else {}
        self.text = text if text is not None else json.dumps(self._p)

    def json(self):
        return self._p


def iso(ago=60):
    return datetime.fromtimestamp(time.time() - ago, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")


def setup(listing):
    """listing: media GET yanıtı (R) ya da Exception."""
    tmp = Path(tempfile.mkdtemp()) / "posted.json"
    tmp.write_text("{}")
    data = {}
    account_guard.bind(data, tmp)
    account_guard._bound["data"] = data
    account_guard._last_publish_mono = 0
    bot.PUBLISH_HALT["on"] = False
    bot._PUBLISHED_IDS.clear()
    bot.DRY_RUN = False
    bot.send_ops_notification = lambda *a, **k: None
    bot.account_guard.pace_before_publish = lambda *a, **k: None
    calls = []

    def post(url, **kw):
        calls.append(("POST", url))
        if url.endswith("/media_publish"):
            return R(403, text=LIMIT_BODY)
        return R(200, {"id": "c1"})

    def get(url, **kw):
        calls.append(("GET", url))
        if url.endswith("/media") or url.endswith("/stories"):
            if isinstance(listing, Exception):
                raise listing
            return listing
        return R(200, {"status_code": "FINISHED"})

    bot.requests.post, bot.requests.get = post, get
    bot.time.sleep = lambda *_: None
    bot.CONTAINER_POLL_SCHEDULE = (0,)
    bot.run_management_board_review = lambda **k: {"approved": True, "log": []}
    bot._final_gate = lambda kind, caption="", *a: caption  # son denetim ayrı test edilir (test_son_denetim.py)
    bot.son_denetim.consume_pass = lambda: True
    bot.run_post_publish_team = lambda **k: {"mert": {}, "critical_issues": []}
    return data, calls


CAP = "Test başlık haber metni\n\n@manset.otesi #gündem"


def test_a_published():
    listing = R(200, {"data": [{"id": "m9", "caption": CAP, "timestamp": iso(30), "media_product_type": "FEED"}]})
    data, calls = setup(listing)
    ok = bot.publish_feed_post("http://x/i.jpg", CAP)
    assert ok is True
    st = data["account_guard"]
    # akış (post_publish) 2207051 + doğrulanmış yayın: hesap soğuması değil yalnız akış duraklatması
    assert "cooldown_until" not in st and st["feed_pause_until"] > time.time(), "akış duraklatması başlamalı"
    assert st["log"], "record_publish yapılmalı"
    assert bot.PUBLISH_HALT["on"]
    # sonraki yayın bu turda başlatılmaz
    assert bot.publish_story("http://x/s.jpg") is False
    print("a) OK: 403 + gönderi listede -> yayınlandı sayıldı, akış duraklatıldı")


def test_b_not_in_list():
    listing = R(200, {"data": [{"id": "m1", "caption": "başka bir gönderi", "timestamp": iso(30)}]})
    data, calls = setup(listing)
    try:
        bot.publish_feed_post("http://x/i.jpg", CAP)
    except SystemExit as e:
        assert e.code == 0
    else:
        raise AssertionError("exit(0) beklenirdi")
    assert data["account_guard"]["cooldown_until"] > time.time()
    assert not data["account_guard"]["log"]
    assert not bot.PUBLISH_HALT["on"]
    print("b) OK: listede yok -> eski davranış (exit 0 + soğuma)")


def test_b2_old_item():
    listing = R(200, {"data": [{"id": "m1", "caption": CAP, "timestamp": iso(3600)}]})
    data, calls = setup(listing)
    try:
        bot.publish_feed_post("http://x/i.jpg", CAP)
    except SystemExit as e:
        assert e.code == 0
    else:
        raise AssertionError
    print("b2) OK: eski zaman damgalı aynı caption sayılmaz")


def test_c_get_raises():
    data, calls = setup(RuntimeError("ağ hatası"))
    try:
        bot.publish_feed_post("http://x/i.jpg", CAP)
    except SystemExit as e:
        assert e.code == 0
    else:
        raise AssertionError
    assert not bot.PUBLISH_HALT["on"]
    print("c) OK: doğrulama GET hatası -> eski davranış")


def test_story():
    listing = R(200, {"data": [{"id": "s5", "timestamp": iso(20)}]})
    data, calls = setup(listing)
    assert bot.publish_story("http://x/s.jpg") is True
    assert any(u.endswith("/stories") for m, u in calls)
    print("story) OK")


def test_d_normal():
    data, calls = setup(R(200, {"data": []}))

    def post(url, **kw):
        calls.append(("POST", url))
        return R(200, {"id": "ok1"})
    bot.requests.post = post
    assert bot.publish_feed_post("http://x/i.jpg", CAP) is True
    assert not bot.PUBLISH_HALT["on"]
    assert not any(u.endswith("/media") and m == "GET" for m, u in calls), "normal yayında ek doğrulama GET'i olmamalı"
    assert data["account_guard"]["log"] and "cooldown_until" not in data["account_guard"]
    print("d) OK: normal başarı etkilenmedi")


def test_quota_cache():
    data, calls = setup(R(200, {"data": []}))
    n = {"c": 0}

    def get(url, **kw):
        n["c"] += 1
        return R(200, {"data": [{"quota_usage": 5, "config": {"quota_total": 100}}]})
    bot.requests.get = get
    for _ in range(3):
        assert account_guard.fetch_meta_quota_cached("g", "1", "t", bot.requests) == (5, 100)
    assert n["c"] == 1
    print("quota cache) OK: 3 turda 1 çağrı")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("TÜM TESTLER GEÇTİ")
