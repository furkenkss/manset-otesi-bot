"""Ekonomi son dakika hızlı yolu (kullanıcı isteği 22.12.2026: "bu tip haberlerde tetikte ol, anında paylaş").

Hafif tarayıcı (`econ_flash_scan.yml`, 5 dakikada bir, 07:00–02:00 TSİ): yalnız RSS başlıklarını okur, pillow/ffmpeg
kurmaz. Kesinleşmiş büyük ekonomi haberi bulursa ana bot workflow'unu `workflow_dispatch` ile hemen tetikler:
  - asgari ücret: en az 2 farklı kaynak (biri 1. kademe) aynı NET tutarı yazıyorsa `mode=asgari_ucret asgari_net=...`
    (asgari_ucret.py'deki hazır sonuç Reels'i)
  - TCMB faiz kararı, TÜİK enflasyonu, emekli/memur zammı: en az 2 kaynak (biri 1. kademe) aynı konuyu kesin dille
    yazıyorsa `mode=econ_flash flash_topic=<anahtar>` (bot.run_econ_flash: SON DAKİKA Story + çok büyük haber Post'u)
Tahmin, talep, beklenti, soru başlıkları ve yabancı ülke haberleri sayılmaz. Tekrar kilidi: `posted.json` >
`econ_flash[anahtar]` (bot yayınlayınca yazar) ve `asgari_ucret.sonuc`; tarayıcı ayrıca son 45 dakikada kendi
tetiklediği tur varsa yeniden tetiklemez.

Bu modül bot.py'yi import etmez (tarayıcı hafif kalsın): RSS listesi ve 2026 net asgari ücret ast ile okunur.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import acil_tarama
import kar_tatili

ROOT = Path(__file__).resolve().parent
TR_TZ = timezone(timedelta(hours=3))
STATE_KEY = "econ_flash"
TOPICS = ("asgari", "faiz", "enflasyon", "maas")
TOPIC_LABELS = {"asgari": "asgari ücret", "faiz": "TCMB faiz kararı", "enflasyon": "TÜİK enflasyon", "maas": "emekli/memur zammı"}
FRESH_MINUTES = 120          # faiz/enflasyon/maaş: haber en çok bu kadar eski olabilir
FUTURE_MINUTES = 190         # CNN Türk RSS saati TSİ'yi UTC diye yazıyor: yeni haber ~3 saat "gelecekte" görünür
ASGARI_FRESH_MINUTES = 360   # asgari ücret: tutar zaten aralık kontrolünden geçiyor
ENTRIES_PER_FEED = 15
DISPATCH_GAP_MIN = 45        # tarayıcının tetiklediği iki tur arası en az
MAX_DISPATCH_6H = 4          # 6 saatte en çok bu kadar tetik (art arda başarısız turlara karşı)
WORKFLOW_FILE = "instagram_news_bot.yml"
BOT_ACTOR = "github-actions[bot]"

_Q_RE = r"\?|\bm[ıiuü](?:dır|dir|sun|yım)?\b"
_COMMENT_RE = re.compile(
    _Q_RE + r"|tahmin|talep|senaryo|kulis|iddia|ne kadar|ne zaman|ne olacak|olacak\b|olabilir|bekleniyor|beklenen|"
    r"anket|öncesi|sinyal|yorum|uzman|ekonomist|hesapla|masada|istedi|teklif|öneri|kesinleşiyor|açıklanacak")
_FOREIGN_RE = re.compile(
    r"\b(?:fed\b|ecb\b|boe\b|boj\b|abd|amerika|avrupa merkez|euro bölgesi|avro bölgesi|almanya|ingiltere|japonya|çin|rusya|"
    r"kanada|avustralya|hindistan|brezilya|arjantin|ito\b|istanbul ticaret|enag)")
_ASGARI_FIRM = re.compile(r"belli oldu|açıklandı|açıkladı|duyurdu|kesinleşti|olarak belirlendi|\boldu\b|yeni asgari ücret|\bnet\s*\d")
_FAIZ_SUBJ = re.compile(r"politika faiz|merkez bankası|\btcmb\b|\bppk\b")
_FAIZ_FIRM = re.compile(
    r"sabit tuttu|sabit bıraktı|değiştirmedi|indirdi|düşürdü|artırdı|yükseltti|indirime gitti|artışa gitti|"
    r"faiz kararı(?:nı)? açıkla|faiz kararı belli oldu|faizi yüzde")
_ENF_FIRM = re.compile(r"açıklandı|belli oldu|yüzde\s*\d|%\s*\d")
_ENF_SUBJ = re.compile(r"tüik|aylık|yıllık|ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık")
_MAAS_SUBJ = re.compile(r"emekli|memur|ssk|bağ-?kur")
_MAAS_FIRM = re.compile(r"belli oldu|kesinleşti|açıklandı")
_PCT_RE = re.compile(r"(?:yüzde|%)\s*\d")
_AMOUNT_RE = re.compile(
    r"(?<![\d.,])(\d{2}\.\d{3}(?:,\d{1,2})?|\d{5}(?:,\d{1,2})?)\s*(?:tl|lira|₺)"
    r"|(?<![\d.,])(\d{2})\s*bin(?:\s+(\d{1,3}))?\s*(?:tl|lira|₺)")


def tr_lower(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").replace("’", "'").lower()


def topic_of(title: str) -> str | None:
    """Başlık kesinleşmiş büyük ekonomi haberiyse konu anahtarı, değilse None. Yalnız başlığa bakılır."""
    t = tr_lower(title)
    if _COMMENT_RE.search(t) or _FOREIGN_RE.search(t):
        return None
    if "asgari ücret" in t and _ASGARI_FIRM.search(t):
        return "asgari"
    if "faiz" in t and _FAIZ_SUBJ.search(t) and _FAIZ_FIRM.search(t):
        return "faiz"
    if "enflasyon" in t and _ENF_FIRM.search(t) and _ENF_SUBJ.search(t):
        return "enflasyon"
    if _MAAS_SUBJ.search(t) and re.search(r"zam|maaş|aylık", t) and _MAAS_FIRM.search(t) and _PCT_RE.search(t):
        return "maas"
    return None


def _amounts(text: str) -> list[tuple[int, float]]:
    out = []
    for m in _AMOUNT_RE.finditer(text):
        if m.group(1):
            v = float(m.group(1).replace(".", "").replace(",", "."))
        else:
            v = float(m.group(2)) * 1000 + float(m.group(3) or 0)
        out.append((m.start(), v))
    return out


_AMOUNT_CTX_BAD = re.compile(r"sınır|talep|teklif|istedi|istiyor|beklen|tahmin|olmalı|öner|hesap|kulis|iddia|maliyet|işveren|"
                             r"senaryo|olabilir|olacak|mı\b|mi\b|\?")


def net_amount(title: str, summary: str, net_now: float) -> float | None:
    """Asgari ücret haberinde açıklanan NET tutar. 'net' sözcüğünden hemen sonra gelen tutar ya da (brüt geçmiyorsa)
    başlıktaki tek tutar. Geçerli aralık dışı (eski yılın ücreti) ya da çevresinde talep/teklif/tahmin/açlık sınırı
    geçen tutar sayılmaz (TÜRK-İŞ'in 46 bin TL talebi karar sanılmasın)."""
    def ok(text, pos, v):
        a, b = max(0, pos - 45), pos + 40
        cut = [m.end() for m in re.finditer(r"[.!?:;]\s", text[a:pos])]  # yalnız aynı cümle
        a += cut[-1] if cut else 0
        m = re.search(r"[.!?;]\s", text[pos:b])
        ctx = text[a:pos + m.start() + 1 if m else b]
        return net_now < v < net_now * 2 and not _AMOUNT_CTX_BAD.search(ctx)

    for text in (tr_lower(title), tr_lower(summary)):
        for pos, v in _amounts(text):
            before = text[max(0, pos - 25):pos]
            if re.search(r"\bnet\b", before) and "brüt" not in before.split("net")[-1] and ok(text, pos, v):
                return round(v, 2)
    t = tr_lower(title)
    vals = {v for pos, v in _amounts(t) if ok(t, pos, v)}
    if len(vals) == 1 and "brüt" not in t and len(_amounts(t)) == 1:
        return round(vals.pop(), 2)
    return None


def fmt_amount(v: float) -> str:
    """35094.38 -> '35.094,38' (asgari_ucret.parse_amount biçimi)."""
    whole, frac = f"{v:.2f}".split(".")
    s = f"{int(whole):,}".replace(",", ".")
    return s if frac == "00" else f"{s},{frac}"


def period_key(topic: str, now_tr: datetime) -> str:
    if topic == "faiz":
        return f"faiz-{now_tr:%Y-%m-%d}"
    if topic == "enflasyon":
        return f"enflasyon-{now_tr:%Y-%m}"
    if topic == "maas":
        return f"maas-{now_tr.year}-{1 if now_tr.month <= 6 else 2}"
    return f"asgari-{now_tr.year + (1 if now_tr.month == 12 else 0)}"


def topic_from_key(key: str) -> str | None:
    t = (key or "").split("-", 1)[0]
    return t if t in TOPICS else None


def find_hits(items: list[dict], now_ts: float, net_now: float) -> list[dict]:
    """items: {source, tier, title, summary, pub_ts}. Konu başına en az 2 farklı kaynak, en az biri 1. kademe."""
    groups: dict = {}
    for it in items:
        topic = topic_of(it["title"])
        if not topic:
            continue
        age = (now_ts - it["pub_ts"]) / 60.0 if it.get("pub_ts") else None
        if topic == "asgari":
            if age is not None and not -FUTURE_MINUTES <= age <= ASGARI_FRESH_MINUTES:
                continue
            v = net_amount(it["title"], it.get("summary", ""), net_now)
            if v is None:
                continue
            it = dict(it, amount=v)
            gk = ("asgari", int(v))  # "35 bin 94 lira" ile "35.094,38 TL" aynı tutar
        else:
            if age is None or not -FUTURE_MINUTES <= age <= FRESH_MINUTES:
                continue
            gk = (topic, None)
        groups.setdefault(gk, []).append(it)
    hits = []
    for (topic, _), its in groups.items():
        sources = {i["source"] for i in its}
        if len(sources) < 2 or not any(i.get("tier") == 1 for i in its):
            continue
        amount = None
        if topic == "asgari":  # kuruşlu tutar, önce 1. kademe kaynaktan
            amount = sorted(its, key=lambda i: (i["amount"] == int(i["amount"]), i.get("tier", 2)))[0]["amount"]
        hits.append({"topic": topic, "amount": amount, "sources": sorted(sources),
                     "titles": [i["title"] for i in its][:4]})
    # aynı konuda iki farklı tutar çıkarsa (biri yanlış okunmuş olabilir) asgari ücret tetiklenmez
    asg = [h for h in hits if h["topic"] == "asgari"]
    if len(asg) > 1:
        print(f"::warning::Asgari ücret için kaynaklar farklı tutar yazıyor {[h['amount'] for h in asg]}; tetiklenmiyor.")
        hits = [h for h in hits if h["topic"] != "asgari"]
    return hits


def pick_article(candidates: list, topic: str, is_commentary=None, max_age: float = FRESH_MINUTES + 60) -> dict | None:
    """bot.fetch_candidate_news adaylarından konuya uyan, çapraz doğrulanmış (≥2 kaynak, ≥1 üst kademe) en taze haber."""
    ok = []
    for c in candidates:
        if topic_of(c.get("title", "")) != topic or c.get("age_minutes", 999) > max_age:
            continue
        if is_commentary and is_commentary(c["title"]):
            continue
        trusted = c.get("trusted_corroborations", 0) or (1 if c.get("tier") == 1 else 0)
        if c.get("corroborations", 1) >= 2 and trusted >= 1:
            ok.append(c)
    ok.sort(key=lambda c: (c.get("tier", 2), c.get("age_minutes", 999)))
    return ok[0] if ok else None


def already_done(posted: dict, topic: str, key: str, now_tr: datetime) -> bool:
    if topic == "asgari":
        done = (posted.get("asgari_ucret") or {}).get("sonuc")
        if not done:
            return False
        try:
            return (now_tr - datetime.fromisoformat(done)).days < 300
        except ValueError:
            return True
    return key in (posted.get(STATE_KEY) or {})


def prune_state(data: dict, now_tr: datetime, days: int = 400) -> None:
    st = data.get(STATE_KEY) or {}
    for k in list(st):
        try:
            if (now_tr - datetime.fromisoformat(st[k])).days > days:
                st.pop(k)
        except (TypeError, ValueError):
            st.pop(k)


# --- Tarayıcı (yalnız econ_flash_scan.yml) -------------------------------------------------------------------------

def _read_const(path: Path, name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == name:
                    return ast.literal_eval(node.value)
                if isinstance(tgt, ast.Tuple) and name in [getattr(e, "id", None) for e in tgt.elts]:
                    return ast.literal_eval(node.value)[[e.id for e in tgt.elts].index(name)]
    raise KeyError(name)


def rss_sources() -> list[dict]:
    """bot.RSS_SOURCES içinden ekonomi/gündem akışları (spor, teknoloji, ilginç akışları gereksiz)."""
    return [s for s in _read_const(ROOT / "bot.py", "RSS_SOURCES")
            if s.get("category") in ("EKONOMİ", "GÜNDEM") and not s.get("odd_only")]


def fetch_items(sources: list[dict]) -> list[dict]:
    import calendar
    import socket
    import feedparser
    import html as _html
    socket.setdefaulttimeout(12)
    items = []
    for src in sources:
        try:
            feed = feedparser.parse(src["url"])
        except Exception as exc:  # noqa: BLE001
            print(f"RSS hatası ({src['source']}): {exc}")
            continue
        stamps = [e.get("published_parsed") or e.get("updated_parsed") for e in feed.entries]
        stamps = acil_tarama.fix_clock([float(calendar.timegm(p)) if p else 0.0 for p in stamps], time.time())
        for e, pub_ts in zip(feed.entries[:ENTRIES_PER_FEED], stamps):
            title = _html.unescape(re.sub(r"<[^>]+>", " ", e.get("title", ""))).strip()
            summ = _html.unescape(re.sub(r"<[^>]+>", " ", e.get("summary") or e.get("description") or "")).strip()
            if title:
                items.append({"source": src["source"], "tier": src.get("tier", 2), "title": title,
                              "summary": summ[:600], "pub_ts": pub_ts, "link": e.get("link", "")})
    return items


def _gh(method: str, url: str, token: str, **kw):
    import requests
    return requests.request(method, url, headers={"Authorization": f"Bearer {token}",
                                                  "Accept": "application/vnd.github+json"}, timeout=20, **kw)


def recent_bot_dispatches(repo: str, token: str, now_ts: float) -> list[float]:
    r = _gh("GET", f"https://api.github.com/repos/{repo}/actions/workflows/{WORKFLOW_FILE}/runs"
                   "?event=workflow_dispatch&per_page=30", token)
    r.raise_for_status()
    out = []
    for run in r.json().get("workflow_runs", []):
        if (run.get("triggering_actor") or {}).get("login") != BOT_ACTOR or run.get("display_title") in (acil_tarama.TITLE_BREAKING, kar_tatili.TITLE):
            continue
        ts = datetime.fromisoformat(run["created_at"].replace("Z", "+00:00")).timestamp()
        if now_ts - ts < 6 * 3600:
            out.append(ts)
    return out


def dispatch(repo: str, token: str, ref: str, inputs: dict) -> None:
    r = _gh("POST", f"https://api.github.com/repos/{repo}/actions/workflows/{WORKFLOW_FILE}/dispatches", token,
            json={"ref": ref, "inputs": inputs})
    if r.status_code not in (200, 204):
        raise RuntimeError(f"workflow_dispatch başarısız: {r.status_code} {r.text[:200]}")


def notify(text: str) -> None:
    print(text)


def scan(dry: bool = False) -> int:
    now_ts = time.time()
    now_tr = datetime.now(TR_TZ)
    net_now = _read_const(ROOT / "asgari_ucret.py", "NET_2026")
    try:
        posted = json.loads((ROOT / "posted.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        posted = {}
    items = fetch_items(rss_sources())
    print(f"{len(items)} başlık okundu.")
    try:  # kar tatili (kar_tatili.py): kendi turunu başlatır; hata ekonomi taramasını ve işi düşürmez
        kar_tatili.scan(items, posted, dry)
    except Exception as exc:  # noqa: BLE001
        print(f"::warning::Kar tatili taraması atlandı: {str(exc)[:200]}")
    # kar tatili açıklaması genel "son dakika" turunu ayrıca başlatmasın
    other = [i for i in items if not kar_tatili.blocks_normal_flow(i["title"], i.get("summary", ""), i.get("pub_ts"), posted)]
    if dry:  # deneme: konuyla ilgili taze başlıklar ve nasıl sınıflandıkları (gözle kontrol)
        for i in items:
            tl = tr_lower(i["title"])
            if any(k in tl for k in ("asgari ücret", "faiz", "enflasyon", "emekli", "memur")) and \
                    (not i["pub_ts"] or now_ts - i["pub_ts"] < 12 * 3600):
                v = net_amount(i["title"], i["summary"], net_now) if topic_of(i["title"]) == "asgari" else None
                age = f"{(now_ts - i['pub_ts']) / 60:.0f} dk" if i["pub_ts"] else "tarihsiz"
                print(f"  [{topic_of(i['title']) or '-'}{f' {v}' if v else ''}] {i['source']} ({age}): {i['title']}")
    hits = find_hits(items, now_ts, net_now)
    if not hits:
        print("Kesinleşmiş büyük ekonomi haberi yok.")
        acil_tarama.scan_news("haber", other, posted, dry)
        return 0
    order = {t: i for i, t in enumerate(TOPICS)}
    hits.sort(key=lambda h: order[h["topic"]])
    for h in hits:
        h["key"] = period_key(h["topic"], now_tr)
        print(f"BULUNDU [{h['key']}] tutar={h['amount']} kaynaklar={h['sources']}: {h['titles']}")
    todo = [h for h in hits if not already_done(posted, h["topic"], h["key"], now_tr)]
    if not todo:
        print("Bulunanlar zaten paylaşılmış.")
        acil_tarama.scan_news("haber", other, posted, dry)
        return 0
    h = todo[0]  # bir taramada tek tetik; diğeri sonraki taramada
    inputs = ({"mode": "asgari_ucret", "asgari_net": fmt_amount(h["amount"])} if h["topic"] == "asgari"
              else {"mode": "econ_flash", "flash_topic": h["key"]})
    if dry:
        print(f"DENEME: tetiklenecekti -> {inputs}")
        return 0
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", "")
    recent = recent_bot_dispatches(repo, token, now_ts)
    if any(now_ts - ts < DISPATCH_GAP_MIN * 60 for ts in recent):
        print(f"Son {DISPATCH_GAP_MIN} dk içinde zaten tetiklendi; tur bekleniyor.")
        return 0
    if len(recent) >= MAX_DISPATCH_6H:
        print(f"::warning::6 saatte {len(recent)} tetik; daha fazlası yapılmıyor.")
        return 0
    dispatch(repo, token, os.environ.get("DISPATCH_REF", "main"), inputs)
    print(f"Tetiklendi: {inputs}")
    detail = f"net {inputs['asgari_net']} TL" if h["topic"] == "asgari" else h["key"]
    notify(f"Son dakika yakalandı ({TOPIC_LABELS[h['topic']]}, {detail}). Kaynaklar: {', '.join(h['sources'][:4])}. "
           f"Paylaşım turu başlatıldı.\n- " + "\n- ".join(h["titles"][:3]))
    return 0


if __name__ == "__main__":
    sys.exit(scan(dry="--dry" in sys.argv or os.environ.get("DRY_RUN") == "1"))
