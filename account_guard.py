"""Hesap koruma: Instagram'ın otomasyon/spam incelemesine düşmemek için yayın temposunu dengeler.

Normal günde paylaşım sayısını kısmaz; yalnızca "bot gibi" görünen davranışları engeller:
  1. Kısa sürede üst üste paylaşım (aynı saat içinde yığılma) -> yayın birkaç dakika ertelenir.
  2. Gece sessiz saatleri (GitHub cron'u saatlerce gecikip gece 03:00'te paylaşım yaptırabiliyor).
  3. Meta'nın 24 saatlik yayın kotası (100 gönderi, kayan pencere) dolmaya yakınsa tur atlanır.
  4. Meta "eylem engeli / spam şüphesi / limit" hatası verdiyse hesap SOĞUMAYA alınır:
     engel sürerken her turda yeniden denemek (incelemeyi ağırlaştıran asıl davranış) yerine
     bir süre hiç paylaşım yapılmaz. Tekrarlarsa süre uzar (3 → 12 → 24 saat).

Durum posted.json içinde "account_guard" anahtarında tutulur (commit adımı zaten bu dosyayı kaydeder).
Bu modül iki repoda da aynıdır.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

TR_TZ = timezone(timedelta(hours=3))
STATE_KEY = "account_guard"

# --- Ayarlar (normal günde tempoyu kısmayacak şekilde seçildi) ---
MIN_ANY_GAP_MIN = 8            # turlar arası: son yayından (Story dahil) bu yana en az dakika (yalnız tur başında)
MIN_FEED_GAP_MIN = 10          # iki akış gönderisi (Reels/Post/Carousel) arasında en az dakika
MAX_FEED_PER_HOUR = 3          # kayan 60 dakikada en çok akış gönderisi
MAX_TOTAL_PER_HOUR = 6         # kayan 60 dakikada en çok yayın (Story dahil)
DAILY_SOFT_CAP = 60            # kendi sayacımız: 24 saatte en çok API yayını (Meta sınırı 100)
META_QUOTA_STOP_RATIO = 0.85   # Meta kotasının %85'i dolduysa tur atlanır
QUIET_START = (2, 30)          # TSİ gece sessiz saatleri başlangıcı
QUIET_END = (7, 0)             # TSİ gece sessiz saatleri bitişi
# Aynı turda iki yayın arası (Post/Carousel/Reels + Story ayna) rastgele bekleme (sn). Eski 20-45 sn, Instagram'ın
# 'otomasyon' sinyali olan art arda yayın kalıbını veriyordu (07:03 / 10:39 / 15:28 ve soğuma sonrası 21:45 kısıtları).
SAME_RUN_GAP_SEC = (75, 150)
APP_LIMIT_COOLDOWN_H = 1       # uygulama düzeyi istek limiti (code 4/17/32/613)
BLOCK_COOLDOWN_STEPS_H = (3, 12, 24)  # hesap düzeyi eylem engeli; 24 saatte tekrarlarsa uzar
# code 4 + 2207051 ("Application request limit reached"): Instagram hesap yayın kısıtı (spam koruması). Hesaba
# bağlıdır; yeni token/uygulama kaldırmaz (20.12.2026: yeni uygulamada ~37 çağrıyla, 70 dk içinde 3 yayından sonra
# yine geldi). Kısa ve kademeli bekle (12 saatlik bekleme hesabı gün boyu durduruyordu).
APP_BLOCK_STEPS_H = (1, 3, 6)

# Akış (Post/Carousel) yayın kısıtı duraklatması: code 4 + 2207051 yalnızca akış yayınında (post_publish/carousel_publish)
# gelir, gönderi doğrulanınca yayında çıkmış oluyor; Story/Reels hiç takılmıyor. Böyle durumda hesabın tamamı
# soğumaya alınmaz, yalnızca Post/Carousel/özgün carousel duraklatılır; Story ve Reels sürer.
FEED_PAUSE_H = 3                 # akış gönderisi duraklatması (saat)
FEED_PAUSE_REPEAT_H = 6          # 24 saat içinde ikinci akış kısıtında duraklatma (saat)
FEED_PAUSE_REPEAT_WINDOW_H = 24
FEED_PAUSE_KEEP_DAYS = 14        # posted.json > account_guard > feed_pauses kayıt süresi
FEED_PAUSE_MODES = ("post", "original")   # akış gönderisi yapan tur kipleri (Reels ve Story duraklatılmaz)
FEED_PAUSE_STEPS = ("post_publish", "carousel_publish")  # doğrulanmış yayında hesabı değil yalnız akışı duraklatan adımlar

# Hesap düzeyinde engel/şüphe anlamına gelen Meta hata işaretleri
ACCOUNT_BLOCK_CODES = ("368",)
ACCOUNT_BLOCK_SUBCODES = ("2207051", "2207042")
APP_LIMIT_CODES = ("4", "17", "32", "613")
_CODE_RE = re.compile(r'"code"\s*:\s*(\d+)')
_SUBCODE_RE = re.compile(r'"error_subcode"\s*:\s*(\d+)')

# --- Spam kısıtı (code 4 + 2207051) önleme ayarları ---
# Otomatik ilk yorum Instagram'da bot sinyali sayılır; varsayılan kapalı (önemli bilgi açıklamada zaten var).
# ENABLE_FIRST_COMMENT=1 ile yeniden açılır. Düzeltme yorumu da aynı kapıdan geçer.
FIRST_COMMENT_ENV = "ENABLE_FIRST_COMMENT"
# Spam yorum gizleme: en çok 6 saatte bir ve son yayından en az 30 dk sonra (yayından hemen sonra yorum okumak yok).
COMMENT_CLEANUP_MIN_INTERVAL_H = 6
COMMENT_CLEANUP_AFTER_PUBLISH_MIN = 30
# Soğuma bittikten sonra ısınma: bu süre boyunca turda en çok 1 yayın (eşli Story atlanır), yayınlar arası en az 25 dk;
# ilk tur soğuma bitiminden en az 15 dk sonra.
WARMUP_HOURS = 3
WARMUP_MIN_GAP_MIN = 25
WARMUP_FIRST_TURN_DELAY_MIN = 15
# Açıklama çeşitliliği: en çok 5 hashtag; aynı takip/CTA cümlesi üst üste yok; aynı ilk satır 24 saatte tekrar etmez.
MAX_HASHTAGS = 5
CTA_MEMORY = 3                 # son kaç CTA hatırlanır (tekrar etmez)
FIRST_LINE_WINDOW_H = 24
# Son dakika taramasında (tam saat başı tetiklenir) yayından önce küçük rastgele bekleme (sn): :00 kalıbını kırar.
BREAKING_JITTER_SEC = (20, 90)

_HASHTAG_RE = re.compile(r"#[\wçğıöşüÇĞİÖŞÜ]+")


def first_comment_enabled() -> bool:
    return os.environ.get(FIRST_COMMENT_ENV, "0").strip() == "1"


def _last_publish_ts() -> float:
    try:
        return max((float(e[0]) for e in _state()["log"]), default=0.0)
    except Exception:
        return 0.0


def comment_cleanup_allowed(now: float | None = None) -> bool:
    """Yorum gizleme için: son temizlikten >=6 saat ve son yayından >=30 dk geçtiyse True."""
    now = time.time() if now is None else now
    st = _state()
    if now - float(st.get("last_comment_cleanup", 0) or 0) < COMMENT_CLEANUP_MIN_INTERVAL_H * 3600:
        return False
    if now - _last_publish_ts() < COMMENT_CLEANUP_AFTER_PUBLISH_MIN * 60:
        return False
    return True


def note_comment_cleanup(now: float | None = None) -> None:
    _state()["last_comment_cleanup"] = round(time.time() if now is None else now, 1)


def in_warmup(now: float | None = None) -> bool:
    """Soğuma bittikten sonraki WARMUP_HOURS saat (ısınma dönemi)."""
    now = time.time() if now is None else now
    until = float(_state().get("cooldown_until", 0) or 0)
    return 0 < until <= now < until + WARMUP_HOURS * 3600


def warmup_blocks_second_publish(now: float | None = None) -> bool:
    """Isınmadaysa ve bu turda zaten yayın yapıldıysa True (eşli Story/ikinci yayın atlanır)."""
    return bool(_last_publish_mono) and in_warmup(now)


def pick_rotating(key: str, options, seed: str = "") -> str:
    """Seçenekler arasından, son CTA_MEMORY seçimde kullanılmayanı döner (aynı cümle üst üste çıkmaz).
    Hafıza posted.json > account_guard > recent_variants[key]. Başlangıç noktası seed'e göre değişir."""
    opts = list(dict.fromkeys(options))
    if not opts:
        return ""
    mem = _state().setdefault("recent_variants", {}).setdefault(key, [])
    avoid = set(mem[-min(CTA_MEMORY, len(opts) - 1):]) if len(opts) > 1 else set()
    start = sum(map(ord, seed or "")) + random.randint(0, len(opts) - 1)
    for i in range(len(opts)):
        cand = opts[(start + i) % len(opts)]
        if cand not in avoid:
            mem.append(cand)
            del mem[:-6]
            return cand
    return opts[0]


def limit_hashtags(caption: str, limit: int | None = None) -> str:
    """İlk `limit` (varsayılan MAX_HASHTAGS) farklı hashtag kalır, fazlası metinden silinir."""
    limit = MAX_HASHTAGS if limit is None else limit
    seen: list[str] = []

    def _sub(m):
        tag = m.group(0)
        low = tag.lower()
        if low in seen:
            return ""
        if len(seen) >= limit:
            return ""
        seen.append(low)
        return tag
    out = _HASHTAG_RE.sub(_sub, caption or "")
    return re.sub(r"[ \t]+\n", "\n", re.sub(r"\n{3,}", "\n\n", out)).strip()


def _norm_line(text: str) -> str:
    first = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return re.sub(r"\s+", " ", first).strip().lower()[:160]


def unique_first_line(caption: str, now: float | None = None) -> str:
    """Son 24 saatte aynı ilk satırla yayın yapıldıysa ilk satıra yayın saatini ekler (aynı kalıp tekrarı bot sinyali)."""
    now = time.time() if now is None else now
    if not (caption or "").strip():
        return caption
    seen = {n for ts, n in _state().get("first_lines", []) if now - float(ts) < FIRST_LINE_WINDOW_H * 3600}
    if _norm_line(caption) not in seen:
        return caption
    first, sep, rest = caption.partition("\n")
    hm = datetime.fromtimestamp(now, TR_TZ).strftime("%H:%M")
    return f"{first.rstrip()} • {hm}{sep}{rest}"


def finalize_caption(caption: str, now: float | None = None) -> str:
    """Yayından hemen önce: hashtag sınırı + tekrar eden ilk satır çözümü."""
    return unique_first_line(limit_hashtags(caption), now)


def note_first_line(caption: str, now: float | None = None) -> None:
    now = time.time() if now is None else now
    n = _norm_line(caption)
    if not n:
        return
    st = _state()
    st["first_lines"] = [e for e in st.get("first_lines", []) if now - float(e[0]) < FIRST_LINE_WINDOW_H * 3600][-60:]
    st["first_lines"].append([round(now, 1), n])


def publish_jitter(sleep_fn=None) -> None:
    """Son dakika yayınından önce küçük rastgele bekleme (tam saat başı kalıbı olmasın)."""
    wait = random.randint(*BREAKING_JITTER_SEC)
    print(f"Hesap koruma: son dakika yayını {wait} sn doğal gecikmeyle başlıyor.")
    (sleep_fn or time.sleep)(wait)


_bound: dict = {"data": None, "path": None}
_last_publish_mono: float = 0.0


def bind(data: dict, posted_path) -> None:
    """main() posted.json'u yükleyince çağrılır; durum bu sözlükte tutulur ve dosyaya da işlenir."""
    _bound["data"] = data
    _bound["path"] = Path(posted_path) if posted_path else None


def _state() -> dict:
    data = _bound["data"]
    if data is None:
        data = _bound["data"] = {}
    st = data.setdefault(STATE_KEY, {})
    st.setdefault("log", [])
    st.setdefault("blocks", [])
    st.setdefault("app_blocks", [])
    st.setdefault("feed_pauses", [])
    if not st.get("policy_v2"):
        # Eski sürüm code 4 + 2207051'i hesap engeli sayıp 12-24 saat bekletiyordu: kayıtları hesap yayın kısıtına
        # taşı ve süren beklemeyi yeni kademeye göre (son engelden 1/3/6 saat) kısalt
        if st["blocks"]:
            last = max(float(b) for b in st["blocks"])
            st["app_blocks"] = sorted(set(st["app_blocks"]) | set(st["blocks"]))
            st["blocks"] = []
            cap = last + APP_BLOCK_STEPS_H[min(len(st["app_blocks"]), len(APP_BLOCK_STEPS_H)) - 1] * 3600
            if float(st.get("cooldown_until", 0) or 0) > cap:
                st["cooldown_until"] = round(cap, 1)
                st["cooldown_reason"] = "post_publish (hesap yayın kısıtı)"
        st["policy_v2"] = True
    return st


def _persist() -> None:
    """Yalnızca account_guard anahtarını diske yazar (bellekteki yarım kalmış diğer değişiklikleri kaydetmez).
    Böylece yayın sonrası veya engel anında sys.exit olsa bile durum commit adımına ulaşır."""
    path = _bound["path"]
    if not path:
        return
    try:
        disk = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        disk[STATE_KEY] = _state()
        path.write_text(json.dumps(disk, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"Hesap koruma durumu yazılamadı: {e}")


def _prune(st: dict, now: float) -> None:
    st["log"] = [e for e in st["log"] if now - float(e[0]) < 48 * 3600][-200:]
    st["blocks"] = [b for b in st["blocks"] if now - float(b) < 24 * 3600]
    st["app_blocks"] = [b for b in st.get("app_blocks", []) if now - float(b) < 24 * 3600]
    st["feed_pauses"] = [e for e in st.get("feed_pauses", []) if now - float(e.get("ts", 0)) < FEED_PAUSE_KEEP_DAYS * 86400]


def _fmt_tr(ts: float) -> str:
    return datetime.fromtimestamp(ts, TR_TZ).strftime("%d.%m %H:%M")


def cooldown_message(now: float | None = None) -> str:
    """Meta engeli sonrası soğuma sürüyorsa açıklama döner, yoksa boş metin. Elle çalıştırmalar da buna uyar."""
    import time as _time
    now = _time.time() if now is None else now
    st = _state()
    until = float(st.get("cooldown_until", 0) or 0)
    if until > now:
        return f"Hesap soğumada ({st.get('cooldown_reason', 'Meta engeli')}); {_fmt_tr(until)} TSİ'ye kadar paylaşım yok"
    return ""


def cooldown_ended_within(hours: float, now: float | None = None) -> bool:
    """Meta soğuması son `hours` saat içinde bittiyse (ya da sürüyorsa) True. Engel sonrası hesabı gece
    paylaşımıyla değil, sabahki normal akışla geri döndürmek için kullanılır."""
    import time as _time
    now = _time.time() if now is None else now
    until = float(_state().get("cooldown_until", 0) or 0)
    return until > 0 and now - until < hours * 3600


def in_quiet_hours(now_tr: datetime) -> bool:
    hm = (now_tr.hour, now_tr.minute)
    return QUIET_START <= hm < QUIET_END


def record_publish(kind: str = "feed", now: float | None = None, caption: str = "") -> None:
    """Başarılı her media_publish sonrası çağrılır (kind: feed | story)."""
    global _last_publish_mono
    now = time.time() if now is None else now
    _last_publish_mono = time.monotonic()
    st = _state()
    st["log"].append([round(now, 1), "story" if kind == "story" else "feed"])
    if caption and kind != "story":
        note_first_line(caption, now)
    _prune(st, now)
    _persist()


def pace_before_publish(sleep_fn=None) -> None:
    """Aynı turda arka arkaya iki yayın (ör. Post + Story ayna) en az SAME_RUN_GAP_SEC[0] sn arayla gitsin."""
    if not _last_publish_mono:
        return
    since = time.monotonic() - _last_publish_mono
    lo, hi = SAME_RUN_GAP_SEC
    if since < lo:
        wait = random.randint(lo, hi) - int(since)
        if wait > 0:
            print(f"Hesap koruma: aynı turdaki iki yayın arasında {wait} sn bekleniyor.")
            (sleep_fn or time.sleep)(wait)


def record_feed_pause(step: str = "", now: float | None = None) -> float:
    """Doğrulanmış akış yayınında code 4 + 2207051: hesabı soğumaya almadan yalnız akış gönderilerini duraklatır.
    24 saat içinde ikinci akış kısıtında süre FEED_PAUSE_REPEAT_H. Döndürdüğü değer duraklatma süresi (saat)."""
    now = time.time() if now is None else now
    st = _state()
    _prune(st, now)
    repeat = any(now - float(e.get("ts", 0)) < FEED_PAUSE_REPEAT_WINDOW_H * 3600 for e in st["feed_pauses"])
    hours = FEED_PAUSE_REPEAT_H if repeat else FEED_PAUSE_H
    st["feed_pauses"].append({"ts": round(now, 1), "step": step, "hours": hours})
    until = now + hours * 3600
    if until > float(st.get("feed_pause_until", 0) or 0):
        st["feed_pause_until"] = round(until, 1)
    _persist()
    return hours


def feed_pause_until(now: float | None = None) -> float:
    """Akış duraklatması sürüyorsa bitiş zamanı (epoch), yoksa 0."""
    now = time.time() if now is None else now
    until = float(_state().get("feed_pause_until", 0) or 0)
    return until if until > now else 0.0


def feed_paused(now: float | None = None) -> bool:
    return bool(feed_pause_until(now))


def feed_pause_message(now: float | None = None) -> str:
    until = feed_pause_until(now)
    if not until:
        return ""
    return f"Akış gönderileri (Post/Carousel) duraklatıldı; {_fmt_tr(until)} TSİ'ye kadar. Story ve Reels devam ediyor"


def feed_pause_notice(hours: float) -> str:
    return f"Akış gönderileri {hours:g} saat duraklatıldı; Story/Reels devam ediyor"


API_BLOCKED_COOLDOWN_H = 24
API_BLOCKED_REASON = "Meta uygulama API erişimi engellendi (code 200/5258005)"
API_BLOCKED_NOTICE = ("Meta, uygulamanın API erişimini engelledi (code 200 / 5258005). developers.facebook.com > Uygulamanız > "
                      "Uyarılar/App Review bölümünü kontrol edin ya da yeni token girin. Bot 24 saat deneme yapmayacak; "
                      "yeni token girilirse hemen döner.")


def classify_error(body: str, code: str = "", subcode: str = "") -> str:
    """'api_blocked' (uygulamanın API erişimi engelli: code 200 + 5258005), 'account' (hesap düzeyi engel/spam şüphesi/kota), 'app_block' (hesap yayın kısıtı: code 4 + 2207051), 'app' (saf uygulama istek limiti) veya ''."""
    body = body or ""
    codes = {str(code)} | set(_CODE_RE.findall(body))
    subcodes = {str(subcode)} | set(_SUBCODE_RE.findall(body))
    if "5258005" in subcodes or "5258005" in body or "API access blocked" in body:
        return "api_blocked"
    app_limit = "4" in codes or "Application request limit reached" in body
    if app_limit and ("2207051" in subcodes or "2207051" in body):
        return "app_block"
    if codes & set(ACCOUNT_BLOCK_CODES) or subcodes & set(ACCOUNT_BLOCK_SUBCODES) or any(s in body for s in ACCOUNT_BLOCK_SUBCODES):
        return "account"
    if codes & set(APP_LIMIT_CODES) or "Application request limit reached" in body:
        return "app"
    return ""


def record_block(kind: str, step: str = "", now: float | None = None) -> float:
    """Meta engeli/limiti sonrası soğuma başlatır. Döndürdüğü değer soğuma süresi (saat)."""
    now = time.time() if now is None else now
    st = _state()
    _prune(st, now)
    if kind == "account":
        st["blocks"].append(round(now, 1))
        n = len(st["blocks"])
        hours = BLOCK_COOLDOWN_STEPS_H[min(n, len(BLOCK_COOLDOWN_STEPS_H)) - 1]
    elif kind == "api_blocked":
        hours = API_BLOCKED_COOLDOWN_H
        st["api_blocked_at"] = round(now, 1)
    elif kind == "app_block":
        st["app_blocks"].append(round(now, 1))
        n = len(st["app_blocks"])
        hours = APP_BLOCK_STEPS_H[min(n, len(APP_BLOCK_STEPS_H)) - 1]
    else:
        hours = APP_LIMIT_COOLDOWN_H
    until = now + hours * 3600
    if until > float(st.get("cooldown_until", 0) or 0):
        st["cooldown_until"] = round(until, 1)
        st["cooldown_reason"] = API_BLOCKED_REASON if kind == "api_blocked" else f"{step} ({ {'account': 'hesap engeli', 'app_block': 'hesap yayın kısıtı'}.get(kind, 'istek limiti') })"
        st.pop("cooldown_notified", None)
    _persist()
    return hours


def api_blocked_should_notify(now: float | None = None) -> bool:
    """api_blocked bildirimi 24 saatte en çok bir kez. True dönerse zaman damgasını yazar."""
    now = time.time() if now is None else now
    st = _state()
    if now - float(st.get("api_blocked_notified_at", 0) or 0) < 24 * 3600:
        return False
    st["api_blocked_notified_at"] = round(now, 1)
    _persist()
    return True


ACCESS_PROBE_GAP_MIN = 60   # erişim kesikken zamanlanmış turlar hesabı en sık saatte bir yoklar (kimlik incelemesi günler sürebilir)
ACCESS_LOST_NOTICE = ("Meta, token'ın Instagram hesabına erişimini reddediyor (code 100/33 ya da 190). Kod hatası değil. Instagram "
                      "uygulamasında doğrulama isteği, inceleme ya da kısıtlama olabilir; Facebook sayfası bağı kopmuş ya da token "
                      "geçersiz olmuş olabilir. Bot paylaşım denemiyor, en sık saatte bir erişimi yokluyor ve düzelince kendiliğinden "
                      "dönüyor. Doğrulama bittiği halde dönmezse IG_ACCESS_TOKEN'ı yenileyin. Bu uyarı bir kez gönderilir.")


def object_missing_error(body: str) -> bool:
    """Meta 'Object with ID ... does not exist / missing permissions' yanıtı (code 100 + subcode 33) mı?"""
    body = body or ""
    return "100" in _CODE_RE.findall(body) and "33" in _SUBCODE_RE.findall(body)


def account_access_lost_error(body: str, ig_user_id: str) -> bool:
    """Token hesaba erişemiyor mu? 100/33 yanıtındaki nesne IG hesabının kendisiyse ya da token geçersizse (code 190; ör.
    Instagram kimlik doğrulaması isterken). Medya konteyneri için gelen 100/33 hesap sorunu değildir."""
    if "190" in _CODE_RE.findall(body or ""):
        return True
    return bool(ig_user_id) and object_missing_error(body) and str(ig_user_id) in (body or "")


def access_lost() -> bool:
    return bool((_state().get("access_lost") or {}).get("active"))


def record_access_lost(now: float | None = None) -> None:
    """Hesap erişimi kesildi: sonraki turlar içerik üretmeden önce erişimi yoklar. Soğuma başlatmaz (süreye değil erişime bağlı)."""
    now = time.time() if now is None else now
    al = _state().setdefault("access_lost", {})
    if not al.get("active"):
        al["active"] = True
        al["since"] = round(now, 1)
        al["notified"] = False
    al["probed_at"] = round(now, 1)
    _persist()


def access_lost_should_notify() -> bool:
    """Her kesinti için tek bildirim. True dönerse bildirildi olarak işaretler."""
    al = _state().get("access_lost") or {}
    if not al.get("active") or al.get("notified"):
        return False
    al["notified"] = True
    _persist()
    return True


def access_probe_due(now: float | None = None) -> bool:
    now = time.time() if now is None else now
    return now - float((_state().get("access_lost") or {}).get("probed_at", 0) or 0) >= ACCESS_PROBE_GAP_MIN * 60


def access_restored(graph_base: str, ig_user_id: str, token: str, requests_mod) -> bool:
    """Erişim kesintisi kaydı varken tek hafif GET ile yoklar (yayın kotası ucu: yayın izni de gerekir). Hesap yeniden okunabiliyorsa kaydı kapatır ve True döner."""
    _state()["access_lost"]["probed_at"] = round(time.time(), 1)
    _persist()
    try:
        r = requests_mod.get(f"{graph_base}/{ig_user_id}/content_publishing_limit",
                             params={"fields": "quota_usage", "access_token": token}, timeout=15)
        if r.status_code != 200 or not (r.json() or {}).get("data"):
            return False
    except Exception:
        return False
    _state()["access_lost"]["active"] = False
    _persist()
    return True


def fetch_meta_quota(graph_base: str, ig_user_id: str, token: str, requests_mod) -> tuple[int, int] | None:
    """Meta'nın resmi yayın kotası: (son 24 saatte kullanılan, toplam). Hata olursa None (tur engellenmez)."""
    try:
        r = requests_mod.get(
            f"{graph_base}/{ig_user_id}/content_publishing_limit",
            params={"fields": "quota_usage,config", "access_token": token},
            timeout=15,
        )
        if getattr(r, "status_code", 0) != 200:
            if account_access_lost_error(getattr(r, "text", ""), ig_user_id):
                record_access_lost()  # içerik üretmeden, tur başında yakalanır
            return None
        rows = (r.json() or {}).get("data") or []
        if not rows:
            return None
        usage = int(rows[0].get("quota_usage", 0) or 0)
        total = int(((rows[0].get("config") or {}).get("quota_total")) or 100)
        return usage, total
    except Exception:
        return None


QUOTA_CACHE_TTL_SEC = 3600       # content_publishing_limit sorgusu en çok saatte bir
QUOTA_CACHE_HOT_RATIO = 0.70     # kota bu orana yaklaştıysa önbellek kullanılmaz (güncel değer gerekir)


def fetch_meta_quota_cached(graph_base: str, ig_user_id: str, token: str, requests_mod, now: float | None = None):
    """fetch_meta_quota + saatlik önbellek (posted.json > account_guard > quota_cache). Her turda bir Graph çağrısı
    harcamaz; kota yüksekse (>=%70) ya da önbellek eskiyse yeniden sorar. Hata olursa None (tur engellenmez)."""
    now = time.time() if now is None else now
    st = _state()
    qc = st.get("quota_cache") or {}
    try:
        age = now - float(qc.get("ts", 0) or 0)
        usage, total = int(qc.get("usage", 0)), int(qc.get("total", 0))
        if qc and -60 <= age < QUOTA_CACHE_TTL_SEC and total and usage < int(total * QUOTA_CACHE_HOT_RATIO):
            return usage, total
    except Exception:
        pass
    q = fetch_meta_quota(graph_base, ig_user_id, token, requests_mod)
    if q:
        st["quota_cache"] = {"ts": round(now, 1), "usage": q[0], "total": q[1]}
        _persist()
    return q


def check_turn(mode: str, now_tr: datetime | None = None, meta_quota: tuple[int, int] | None = None) -> tuple[bool, int, str]:
    """Zamanlanmış tur başında çağrılır.
    Döner: (devam_et, en_az_bekleme_sn, açıklama). devam_et False ise tur güvenle atlanır."""
    now_tr = now_tr or datetime.now(TR_TZ)
    now = now_tr.timestamp()
    st = _state()
    _prune(st, now)

    until = float(st.get("cooldown_until", 0) or 0)
    if until > now:
        return False, 0, f"Hesap soğumada ({st.get('cooldown_reason', 'Meta engeli')}); {_fmt_tr(until)} TSİ'ye kadar paylaşım yok"

    # Akış duraklatması: Post/Carousel turları atlanır (Story/Reels etkilenmez)
    if mode in FEED_PAUSE_MODES and feed_paused(now):
        return False, 0, feed_pause_message(now)

    # Engel bittikten sonraki gece (23:00-07:00) paylaşım yapılmaz: hesap sabahki normal akışla geri döner
    if (now_tr.hour >= 23 or now_tr.hour < 7) and cooldown_ended_within(8, now):
        return False, 0, "Meta soğuması yeni bitti; gece paylaşımı yapılmıyor, hesap sabah turlarıyla dönecek"

    if in_quiet_hours(now_tr):
        return False, 0, f"Gece sessiz saatleri ({QUIET_START[0]:02d}:{QUIET_START[1]:02d}-{QUIET_END[0]:02d}:{QUIET_END[1]:02d} TSİ)"

    day_count = sum(1 for e in st["log"] if now - float(e[0]) < 86400)
    if day_count >= DAILY_SOFT_CAP:
        return False, 0, f"Son 24 saatte {day_count} yayın yapıldı (koruma sınırı {DAILY_SOFT_CAP})"

    if meta_quota:
        usage, total = meta_quota
        if total and usage >= int(total * META_QUOTA_STOP_RATIO):
            return False, 0, f"Meta yayın kotası dolmak üzere ({usage}/{total}, son 24 saat)"

    kind = "story" if mode == "story" else "feed"
    hour = sorted(float(e[0]) for e in st["log"] if now - float(e[0]) < 3600)
    feed_hour = sorted(float(e[0]) for e in st["log"] if e[1] == "feed" and now - float(e[0]) < 3600)
    waits = [0.0]
    if st["log"]:
        # Story dahil herhangi iki yayın arası en az MIN_ANY_GAP_MIN (tur başında; tur içi Post+Story eşi etkilenmez)
        waits.append(max(float(e[0]) for e in st["log"]) + MIN_ANY_GAP_MIN * 60 - now)
    if len(hour) >= MAX_TOTAL_PER_HOUR:
        waits.append(hour[-MAX_TOTAL_PER_HOUR] + 3600 - now)
    if kind == "feed":
        if feed_hour:
            waits.append(feed_hour[-1] + MIN_FEED_GAP_MIN * 60 - now)
        if len(feed_hour) >= MAX_FEED_PER_HOUR:
            waits.append(feed_hour[-MAX_FEED_PER_HOUR] + 3600 - now)
    why_warm = ""
    if in_warmup(now):
        # Soğuma sonrası ısınma: ilk tur bitişten >=15 dk sonra, yayınlar arası >=25 dk
        waits.append(until + WARMUP_FIRST_TURN_DELAY_MIN * 60 - now)
        if st["log"]:
            waits.append(_last_publish_ts() + WARMUP_MIN_GAP_MIN * 60 - now)
        why_warm = " (soğuma sonrası ısınma)"
    wait = max(waits)
    if wait <= 0:
        return True, 0, ""
    wait = int(wait) + random.randint(15, 60)
    return True, wait, f"Son 60 dakikada {len(hour)} yayın ({len(feed_hour)} akış); yığılmamak için {wait // 60} dk {wait % 60} sn ertelenmeli{why_warm}"



# ---------------------------------------------------------------------------
# Meta API istek ölçümü ve yayın dışı çağrı kısma (classify_error / soğuma kademelerinden bağımsız)
# ---------------------------------------------------------------------------
API_CALLS_KEY = "meta_api_calls"       # posted.json > meta_api_calls[gün] = {publish, other, limit}
API_CALLS_KEEP_DAYS = 14
NONESSENTIAL_QUOTA_RATIO = 0.70        # Meta yayın kotası bu orana ulaştıysa yayın dışı çağrılar atlanır
NONESSENTIAL_QUIET_AFTER_LIMIT_H = 3   # uygulama limiti vurduktan sonra bu kadar saat yayın dışı çağrı yok
_GRAPH_HOSTS = ("graph.facebook.com", "graph.instagram.com")
_LIMIT_BODY_RE = re.compile(r'"code"\s*:\s*(4|17|32|613)\b|2207051|Application request limit reached')

_api_delta: dict = {"publish": 0, "other": 0, "limit": 0}
_api_total: dict = {"publish": 0, "other": 0}
_last_quota: dict = {"usage": None, "total": None}
_counter_installed: dict = {"on": False}


def _api_kind(method: str, url: str, params=None) -> str:
    """Yayın zinciri (konteyner oluştur, durum sorgula, media_publish) 'publish'; geri kalanı 'other'."""
    u = str(url).split("?", 1)[0].rstrip("/")
    last = u.rsplit("/", 1)[-1]
    if method == "POST" and last in ("media", "media_publish"):
        return "publish"
    if method == "GET" and isinstance(params, dict) and params.get("fields") == "status_code":
        return "publish"
    return "other"


def count_api_call(method: str, url: str, params=None, resp=None) -> None:
    """Graph API çağrısını sayar; uygulama limiti yanıtını (code 4/17/32/613, 2207051) işaretler."""
    if not any(h in str(url) for h in _GRAPH_HOSTS):
        return
    kind = _api_kind(method, url, params)
    _api_delta[kind] += 1
    _api_total[kind] += 1
    try:
        if resp is not None and int(getattr(resp, "status_code", 0) or 0) >= 400:
            if _LIMIT_BODY_RE.search(getattr(resp, "text", "") or ""):
                _api_delta["limit"] += 1
                st = _state()
                st["last_limit_hit"] = round(time.time(), 1)
    except Exception:
        pass


def install_api_counter(requests_mod) -> None:
    """requests.get/post'u sarar; Graph adresine giden her çağrı sayılır. DRY_RUN sahtesinden SONRA çağrılmalı
    (böylece deneme modunda da sayaç çalışır). Aynı modüle ikinci kez kurulmaz."""
    if getattr(requests_mod, "_api_counter_installed", False):
        return
    real_get, real_post = requests_mod.get, requests_mod.post

    def get(url, *args, **kwargs):
        resp = real_get(url, *args, **kwargs)
        try:
            count_api_call("GET", url, kwargs.get("params"), resp)
        except Exception:
            pass  # sayaç hatası yayını asla durdurmasın
        return resp

    def post(url, *args, **kwargs):
        resp = real_post(url, *args, **kwargs)
        try:
            count_api_call("POST", url, kwargs.get("data") or kwargs.get("params"), resp)
        except Exception:
            pass  # sayaç hatası yayını asla durdurmasın
        return resp

    requests_mod.get = get
    requests_mod.post = post
    requests_mod._api_counter_installed = True
    _counter_installed["on"] = True


def api_call_totals() -> tuple[int, int]:
    """Bu süreçte şimdiye dek sayılan (yayın, diğer) çağrılar."""
    return _api_total["publish"], _api_total["other"]


def flush_api_calls(data: dict | None = None, now_tr: datetime | None = None) -> None:
    """Henüz yazılmamış sayaç farkını data['meta_api_calls'][gün] içine ekler (son 14 gün tutulur)."""
    data = _bound["data"] if data is None else data
    if data is None or not any(_api_delta.values()):
        return
    day = (now_tr or datetime.now(TR_TZ)).strftime("%Y-%m-%d")
    calls = data.setdefault(API_CALLS_KEY, {})
    rec = calls.setdefault(day, {"publish": 0, "other": 0})
    for k in ("publish", "other", "limit"):
        if _api_delta[k]:
            rec[k] = int(rec.get(k, 0)) + _api_delta[k]
            _api_delta[k] = 0
    for d in sorted(calls.keys())[:-API_CALLS_KEEP_DAYS]:
        calls.pop(d, None)


def persist_api_calls() -> None:
    """Sayaç farkını bellekteki duruma işler ve yalnızca meta_api_calls anahtarını diske yazar."""
    flush_api_calls()
    path, data = _bound["path"], _bound["data"]
    if not path or data is None or API_CALLS_KEY not in data:
        return
    try:
        disk = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        disk[API_CALLS_KEY] = data[API_CALLS_KEY]
        path.write_text(json.dumps(disk, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"Meta API sayacı yazılamadı: {e}")


def log_api_summary(persist: bool = True) -> str:
    """Tur sonu özeti: 'Meta API çağrısı: N (yayın: x, diğer: y)'. İsteğe bağlı olarak posted.json'a işler."""
    pub, oth = api_call_totals()
    line = f"Meta API çağrısı: {pub + oth} (yayın: {pub}, diğer: {oth})"
    print(line)
    if persist:
        persist_api_calls()
    return line


def api_report_line(data: dict, now_tr: datetime) -> str:
    """Günlük rapor satırı: dünkü toplam çağrı ve son 7 günde uygulama limiti vuruşu."""
    calls = data.get(API_CALLS_KEY) or {}
    y = (now_tr - timedelta(days=1)).strftime("%Y-%m-%d")
    rec = calls.get(y) or {}
    total = int(rec.get("publish", 0)) + int(rec.get("other", 0))
    days7 = [(now_tr - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, 8)]
    limit7 = sum(int((calls.get(d) or {}).get("limit", 0)) for d in days7)
    return f"Dün Meta API çağrısı: {total}, son 7 günde uygulama limiti: {limit7}"


def note_quota(usage: int, total: int) -> None:
    """Tur başında okunan Meta yayın kotası (nonessential_api_allowed bunu kullanır)."""
    _last_quota["usage"], _last_quota["total"] = usage, total


def nonessential_api_allowed(now: float | None = None) -> bool:
    """Yorum temizliği, yayın sonrası canlı doğrulama, token/istatistik gibi YAYIN DIŞI Graph çağrıları için.
    Soğuma sürerken, son birkaç saatte uygulama limiti vurduysa ya da Meta kotası yüksekse False."""
    now = time.time() if now is None else now
    st = _state()
    if (st.get("access_lost") or {}).get("active"):
        return False
    if float(st.get("cooldown_until", 0) or 0) > now:
        return False
    if now - float(st.get("last_limit_hit", 0) or 0) < NONESSENTIAL_QUIET_AFTER_LIMIT_H * 3600:
        return False
    u, t = _last_quota["usage"], _last_quota["total"]
    if u is not None and t and u >= int(t * NONESSENTIAL_QUOTA_RATIO):
        return False
    return True


meta_quiet = lambda now=None: not nonessential_api_allowed(now)  # noqa: E731


def note_token(token: str, unknown_means_changed: bool = False, now: float | None = None) -> bool:
    """Token'ın parmak izini saklar. Token değiştiyse (ör. yeni Meta uygulaması) yalnızca SAF uygulama istek limiti
    soğumasını (17/32/613, subcode'suz code 4) kaldırır. Code 4 + 2207051 (hesap yayın kısıtı, app_block) ve hesap
    engeli (blocks) hesaba bağlıdır; token değişince kalkmaz.
    Parmak izi tokenın sha256 özetinin ilk 12 karakteridir; token'ın kendisi saklanmaz. Soğuma kaldırıldıysa True."""
    if not token:
        return False
    now = time.time() if now is None else now
    st = _state()
    fp = hashlib.sha256(token.encode("utf-8")).hexdigest()[:12]
    old = st.get("token_fp")
    st["token_fp"] = fp
    changed = (old != fp) if old else unknown_means_changed
    if not changed:
        return False
    if (st.get("access_lost") or {}).get("active"):
        st["access_lost"]["probed_at"] = 0  # yeni token: erişim bu turda hemen yoklanır
    reason = str(st.get("cooldown_reason", ""))
    if reason == API_BLOCKED_REASON and float(st.get("cooldown_until", 0) or 0) > now:
        # Yeni token/uygulama API erişim engelini aşabilir (2207051'in aksine): soğumayı kaldır, bildirim sayacını sıfırla
        st["cooldown_until"] = 0
        st["cooldown_reason"] = "token değişti: API erişim engeli soğuması kaldırıldı"
        st.pop("api_blocked_notified_at", None)
        print("Hesap koruma: yeni token algılandı, API erişim engeli soğuması kaldırıldı.")
        _persist()
        return True
    # Saf uygulama limiti nedeni "(istek limiti)"; hesap yayın kısıtı "(hesap yayın kısıtı)" (eski kayıt: "uygulama istek limiti")
    app_cooldown = "(istek limiti)" in reason
    if app_cooldown and float(st.get("cooldown_until", 0) or 0) > now and not st.get("blocks"):
        st["cooldown_until"] = 0
        st["app_blocks"] = []
        st["cooldown_reason"] = "token değişti: uygulama limiti soğuması kaldırıldı"
        print("Hesap koruma: yeni token algılandı, eski uygulamanın istek limiti soğuması kaldırıldı.")
        _persist()
        return True
    return False
