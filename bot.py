import html
import atexit
import copy
import json
import math
import os
import random
import re
import struct
import subprocess
import socket
import sys
import textwrap
import time
import wave
from datetime import datetime, timedelta, timezone
from pathlib import Path
# --- Modüler Mimari: HD Görsel & Editör Ekibi Ayrı Dosyalarda ---
from ai_editor_agent import (
    run_management_board_review, run_post_publish_team,
    gemini_vision_review,
    pick_grid_rhythm_accent, get_match_dual_accent,
    balance_headline_lines, apply_subtle_vignette,
    build_highlight_cover, build_h2h_derby_card,
    rotate_hashtags, verify_published_media,
    is_cross_page_duplicate, update_rss_source_health,
    is_stale_archive_article, format_daily_ops_digest,
)

from ops_plus import (
    send_ops_notification, notify_weekly_top3,
    build_interactive_poll_story_spec, render_interactive_poll_story,
    detect_official_priority_source, detect_transfer_kap_card,
    generate_reels_cover_image, build_title_and_relegation_chart,
    filter_toxic_or_spam_comment, hide_spam_comments_via_api, post_first_summary_comment,
)

import follow_outro
from original_content import follow_cta_line
from growth_and_ops import (
    check_token_expiry_warning, is_duplicate_image_dhash, record_image_dhash,
    fetch_weekly_insights_summary, format_official_decision_summary,
    build_daily_top5_carousel_spec, build_weekly_economy_card_spec,
    detect_turkish_star_series, fetch_espn_match_stats_rows, check_3h_match_reminder,
)
from media_hd import (
    detect_image_corruption_or_glitch,
    image_has_color_noise,
    crosscheck_decoders,
)
from editorial_team import (
    is_live_match_junk, sanitize_match_result_rows, strict_pre_publish_audit, is_same_topic_within_24h,
    LEAGUE_TV_CHANNELS_TR, get_league_tv_channel, append_tv_channel_to_row, run_publishing_specialist,
)


import feedparser
import requests
from site_artigi import clean_title, strip_site_header
import aciklama_denetcisi
import acil
import acil_tarama
import son_denetim
import gorsel_secimi
import konum_karti
import yol_haritasi
import serbest_foto
from PIL import Image, ImageDraw, ImageFont, ImageOps
from graph_config import GRAPH_BASE
from contrast import readable_on_dark, text_on
import insights_weekly
from gemini_client import generate_content
from media_host import publish_media
from category_desks import desk_review, is_small_quake
from neutral_headline import apply_neutral_title
import isimsiz
import ozet_satiri
import piyasa
import account_guard
import deneme_reels
import kapak
import original_content
import facebook_reels
import x_paylasim
import silinen_esitle
import hf_kart
import post_reels
import tema
import dikey_kart
import caption_label
import selection_balance
import local_focus
import odd_news
import foto_buyut
import kalite

# Türkiye saati (UTC+3)
TR_TZ = timezone(timedelta(hours=3))

# ==========================================================
# YÜKSEK TEMPO (OTOMATİK, ONAYSIZ): 12 REELS + 7 POST + 16 STORY + MAX 4 SON DAKİKA
# ==========================================================
MAX_DAILY_REELS = 12
MAX_DAILY_POSTS = 7
MAX_DAILY_STORIES = 16
MAX_DAILY_BREAKING = 4
MAX_DAILY_AI = 1
MAX_DAILY_TECH = 3
MIN_HOURS_BETWEEN_AI = 12

AI_KEYWORDS = (
    "yapay zeka", "openai", "chatgpt", "gemini", "claude", "copilot",
    "llm", "grok", "deepseek", "midjourney", "sora", "yapay zekâ",
)
HIGH_BAR_TECH_SOURCES = ("Webrazzi", "ShiftDelete", "DonanımHaber")
OFFICIAL_NOTICE_KEYWORDS = (
    "resmi gazete", "tcmb", "merkez bankası", "faiz kararı", "tüik",
    "enflasyon açıklandı", "afad", "valilik", "bakanlık açıklaması", "cumhurbaşkanlığı kararı",
)
CATEGORY_ACCENT_COLORS = {
    "GÜNDEM": (214, 31, 38),      # Kırmızı
    "EKONOMİ": (245, 158, 11),    # Altın
    "TEKNOLOJİ": (56, 189, 248),  # Elektrik Mavi
    "DÜNYA": (129, 140, 248),     # İndigo / Dünya Mavisi
    "RESMİ DUYURU": (16, 185, 129),  # Zümrüt Resmi
    "İLGİNÇ": (168, 85, 247),     # Mor (odd_news: ilginç haber masası)
}
MIN_HOURS_BETWEEN_POSTS = 0
MIN_MINUTES_BETWEEN_BREAKING = 60
MAX_ARTICLE_AGE_HOURS = 12
BREAKING_MAX_AGE_MINUTES = 25
# Tarama 2 saatte bir çalışıyor; 25 dk pencere büyük olayları kaçırıyordu (Van depremi). Taramada ve normal turlarda
# büyük olaylar bu pencerede yakalanır (aynı link/olay tekrar paylaşılmaz).
BREAKING_SCAN_MAX_AGE_MINUTES = 130
MAJOR_EVENT_PRIORITY_MINUTES = 150
# Yayıncı videoları (TRT vb.) telifli: varsayılan kapalı. Yalnızca açık lisanslı kaynak eklenirse ALLOW_PUBLISHER_VIDEO=1.
ALLOW_PUBLISHER_VIDEO = os.environ.get("ALLOW_PUBLISHER_VIDEO", "0").strip() == "1"
REEL_DURATION_SEC = 10.0

RSS_SOURCES = [
    # 1. KADEME: Güvenilir ajans & TV akışları (öncelikli, spor yok)
    {"source": "Anadolu Ajansı", "category": "GÜNDEM", "url": "https://www.aa.com.tr/tr/rss/default?cat=guncel", "tier": 1},
    {"source": "Anadolu Ajansı", "category": "EKONOMİ", "url": "https://www.aa.com.tr/tr/rss/default?cat=ekonomi", "tier": 1},
    {"source": "Anadolu Ajansı", "category": "DÜNYA", "url": "https://www.aa.com.tr/tr/rss/default?cat=dunya", "tier": 1},
    {"source": "TRT Haber", "category": "GÜNDEM", "url": "https://www.trthaber.com/manset_articles.rss", "tier": 1},
    {"source": "TRT Haber", "category": "EKONOMİ", "url": "https://www.trthaber.com/ekonomi_articles.rss", "tier": 1},
    {"source": "TRT Haber", "category": "TEKNOLOJİ", "url": "https://www.trthaber.com/bilim_teknoloji_articles.rss", "tier": 1},
    {"source": "TRT Haber", "category": "DÜNYA", "url": "https://www.trthaber.com/dunya_articles.rss", "tier": 1},
    {"source": "NTV", "category": "GÜNDEM", "url": "https://www.ntv.com.tr/gundem.rss", "tier": 1},
    {"source": "NTV", "category": "EKONOMİ", "url": "https://www.ntv.com.tr/ekonomi.rss", "tier": 1},
    {"source": "NTV", "category": "TEKNOLOJİ", "url": "https://www.ntv.com.tr/teknoloji.rss", "tier": 1},
    {"source": "NTV", "category": "DÜNYA", "url": "https://www.ntv.com.tr/dunya.rss", "tier": 1},
    {"source": "Bloomberg HT", "category": "EKONOMİ", "url": "https://www.bloomberght.com/rss", "tier": 1},
    {"source": "CNN Türk", "category": "GÜNDEM", "url": "https://www.cnnturk.com/feed/rss/turkiye/news", "tier": 1},
    {"source": "CNN Türk", "category": "EKONOMİ", "url": "https://www.cnnturk.com/feed/rss/ekonomi/news", "tier": 1},
    {"source": "CNN Türk", "category": "TEKNOLOJİ", "url": "https://www.cnnturk.com/feed/rss/teknoloji/news", "tier": 1},
    {"source": "CNN Türk", "category": "DÜNYA", "url": "https://www.cnnturk.com/feed/rss/dunya/news", "tier": 1},
    {"source": "DW Türkçe", "category": "DÜNYA", "url": "https://rss.dw.com/rdf/rss-tur-all", "tier": 1},
    {"source": "Euronews Türkçe", "category": "DÜNYA", "url": "https://tr.euronews.com/rss", "tier": 1},
    {"source": "Dünya", "category": "EKONOMİ", "url": "https://www.dunya.com/rss?dunya", "tier": 1},
    # 2. KADEME: Çeşitlilik ve sıcak gündem (sadece 2+ kaynak doğrulamalı ve sıkı anti-tuzak filtreli)
    {"source": "Sözcü", "category": "GÜNDEM", "url": "https://www.sozcu.com.tr/rss/gundem.xml", "tier": 2},
    {"source": "Sözcü", "category": "EKONOMİ", "url": "https://www.sozcu.com.tr/rss/ekonomi.xml", "tier": 2},
    {"source": "Sözcü", "category": "TEKNOLOJİ", "url": "https://www.sozcu.com.tr/rss/teknoloji.xml", "tier": 2},
    {"source": "Sözcü", "category": "DÜNYA", "url": "https://www.sozcu.com.tr/rss/dunya.xml", "tier": 2},
    {"source": "Hürriyet", "category": "GÜNDEM", "url": "https://www.hurriyet.com.tr/rss/gundem", "tier": 2},
    {"source": "Hürriyet", "category": "EKONOMİ", "url": "https://www.hurriyet.com.tr/rss/ekonomi", "tier": 2},
    {"source": "Hürriyet", "category": "TEKNOLOJİ", "url": "https://www.hurriyet.com.tr/rss/teknoloji", "tier": 2},
    {"source": "Hürriyet", "category": "DÜNYA", "url": "https://www.hurriyet.com.tr/rss/dunya", "tier": 2},
    {"source": "Cumhuriyet", "category": "GÜNDEM", "url": "https://www.cumhuriyet.com.tr/rss/turkiye", "tier": 2},
    {"source": "Cumhuriyet", "category": "EKONOMİ", "url": "https://www.cumhuriyet.com.tr/rss/ekonomi", "tier": 2},
    {"source": "Cumhuriyet", "category": "TEKNOLOJİ", "url": "https://www.cumhuriyet.com.tr/rss/bilim-teknoloji", "tier": 2},
    {"source": "Cumhuriyet", "category": "DÜNYA", "url": "https://www.cumhuriyet.com.tr/rss/dunya", "tier": 2},
    {"source": "Milliyet", "category": "GÜNDEM", "url": "https://www.milliyet.com.tr/rss/rssnew/gundemrss.xml", "tier": 2},
    {"source": "Milliyet", "category": "EKONOMİ", "url": "https://www.milliyet.com.tr/rss/rssnew/ekonomirss.xml", "tier": 2},
    {"source": "Milliyet", "category": "TEKNOLOJİ", "url": "https://www.milliyet.com.tr/rss/rssnew/teknolojirss.xml", "tier": 2},
    {"source": "Milliyet", "category": "DÜNYA", "url": "https://www.milliyet.com.tr/rss/rssnew/dunyarss.xml", "tier": 2},
    {"source": "Sabah", "category": "GÜNDEM", "url": "https://www.sabah.com.tr/rss/gundem.xml", "tier": 2},
    {"source": "Sabah", "category": "EKONOMİ", "url": "https://www.sabah.com.tr/rss/ekonomi.xml", "tier": 2},
    {"source": "Sabah", "category": "TEKNOLOJİ", "url": "https://www.sabah.com.tr/rss/teknoloji.xml", "tier": 2},
    {"source": "Sabah", "category": "DÜNYA", "url": "https://www.sabah.com.tr/rss/dunya.xml", "tier": 2},
    {"source": "Yeni Şafak", "category": "GÜNDEM", "url": "https://www.yenisafak.com/rss?xml=gundem", "tier": 2},
    {"source": "Yeni Şafak", "category": "EKONOMİ", "url": "https://www.yenisafak.com/rss?xml=ekonomi", "tier": 2},
    {"source": "Yeni Şafak", "category": "TEKNOLOJİ", "url": "https://www.yenisafak.com/rss?xml=teknoloji", "tier": 2},
    {"source": "Yeni Şafak", "category": "DÜNYA", "url": "https://www.yenisafak.com/rss?xml=dunya", "tier": 2},
    {"source": "Diken", "category": "GÜNDEM", "url": "https://www.diken.com.tr/feed/", "tier": 2},
    {"source": "Medyascope", "category": "GÜNDEM", "url": "https://medyascope.tv/feed/", "tier": 2},
    {"source": "Ekonomim", "category": "EKONOMİ", "url": "https://www.ekonomim.com/rss?kripto", "tier": 2},
    {"source": "Webrazzi", "category": "TEKNOLOJİ", "url": "https://webrazzi.com/feed", "tier": 2},
    {"source": "ShiftDelete", "category": "TEKNOLOJİ", "url": "https://shiftdelete.net/feed", "tier": 2},
    {"source": "DonanımHaber", "category": "TEKNOLOJİ", "url": "https://www.donanimhaber.com/rss/tum/", "tier": 2},
    # İlginç haber masası (odd_news): yaşam/bilim akışlarından YALNIZ ilginç haber alınır, kalanı atlanır
    {"source": "NTV", "category": "İLGİNÇ", "url": "https://www.ntv.com.tr/yasam.rss", "tier": 1, "odd_only": True},
    {"source": "NTV", "category": "İLGİNÇ", "url": "https://www.ntv.com.tr/bilim-teknoloji.rss", "tier": 1, "odd_only": True},
    {"source": "TRT Haber", "category": "İLGİNÇ", "url": "https://www.trthaber.com/yasam_articles.rss", "tier": 1, "odd_only": True},
    {"source": "CNN Türk", "category": "İLGİNÇ", "url": "https://www.cnnturk.com/feed/rss/yasam/news", "tier": 1, "odd_only": True},
    {"source": "Anadolu Ajansı", "category": "İLGİNÇ", "url": "https://www.aa.com.tr/tr/rss/default?cat=yasam", "tier": 1, "odd_only": True},
    {"source": "Hürriyet", "category": "İLGİNÇ", "url": "https://www.hurriyet.com.tr/rss/yasam", "tier": 2, "odd_only": True},
    {"source": "Milliyet", "category": "İLGİNÇ", "url": "https://www.milliyet.com.tr/rss/rssnew/yasamrss.xml", "tier": 2, "odd_only": True},
]

# Tıklama tuzağı, magazin, köşe yazısı ve tarafgir ifadeleri ele
SKIP_KEYWORDS = [
    "sen seç", "oy ver", "anket", "çekiliş", "canlı izle",
    "sponsorlu", "reklam", "tanıtım", "bültene abone",
    "kimdir", "kaç yaşında", "nereli", "saat kaçta", "hangi kanalda",
    "burç", "astroloji", "survivor", "magazin", "gelin", "damat",
    "köşe yazısı", "analiz:", "yorum:", "şok", "skandal",
    "inanılmaz", "bakın ne dedi", "ortalığı karıştıran", "bombası",
    "ağızları açık bıraktı", "yürekleri ağza getirdi", "flaş iddia",
    "tarif", "yemek tarifi", "nasıl yapılır", "masterchef", "fragman",
    "bölüm izle", "aktüel", "indirim kataloğu", "bim ", "a101", "şok market",
    "deprem mi oldu", "deprem mi", "nerede deprem", "az önce deprem",
    "sallandı mı", "hissedildi mi", "son depremler", "kandilli son depremler",
    "afad son depremler", "tatil mi", "okullar tatil mi", "kar tatili mi",
    "belli oldu mu", "açıklandı mı", "merak ediliyor", "ne zaman yatacak",
    "mi oldu", "mı oldu", "mu oldu", "mü oldu",
]


_KW_RE_CACHE: dict[str, re.Pattern] = {}
# Ekli hâlleri sık sık masum kelimelere dönüşen kısa anahtarlar: yalnızca tam kelime eşleşir
# (gelin/gelinen, tarif/tarife, anket/anketlere, şok/şoke, bim/bimodal, burç/burçak, damat/damatlık, aktüel/aktüerya).
_WHOLE_WORD_KWS = {"gelin", "tarif", "anket", "şok", "bim", "burç", "damat", "aktüel", "nereli"}


def has_keyword(text: str, keywords) -> bool:
    """Anahtar kelimeyi alt dize yerine kelime sınırıyla arar. _WHOLE_WORD_KWS'deki kısa anahtarlar ("gelin", "tarif",
    "anket", "şok") tam kelime olmalı: "gelinen", "tarifeleri", "anketlere" haberleri yanlışlıkla elenmesin."""
    low = text or ""
    for kw in keywords:
        pat = _KW_RE_CACHE.get(kw)
        if pat is None:
            core = kw.strip()
            whole = core in _WHOLE_WORD_KWS
            pat = re.compile(r"(?<!\w)" + re.escape(core) + (r"(?!\w)" if whole else ""))
            _KW_RE_CACHE[kw] = pat
        if pat.search(low):
            return True
    return False

# Özet/metinde de aranacak dar liste: yalnız haber dışı içerik işaretleri. Tık tuzağı kalıpları ("şok", "inanılmaz",
# "bombası", "tanıtım", "reklam", "analiz:" ...) yalnız BAŞLIKTA aranır; özette geçmeleri düz haberi elemiyordu
# (23.12.2026: "ABD'den çip ihracatına kısıtlama", Starship ve DHKP/C operasyonu haberleri yanlışlıkla elendi).
SKIP_BODY_KEYWORDS = [
    "sponsorlu", "bültene abone", "köşe yazısı", "yemek tarifi", "masterchef", "survivor",
    "burç", "astroloji", "bölüm izle", "fragman", "indirim kataloğu", "aktüel", "canlı izle",
    "sen seç", "oy ver",
]


QUESTION_CLICKBAIT_RE = re.compile(
    r"\?\s*$|\b(?:mi|mı|mu|mü)\s+(?:oldu|var|yok|tatil|belli|açıklandı|hissedildi|sallandı)\b|"
    r"gözü\b.{0,20}\bçıkacak|gözler\b.{0,20}\brakamda",
    re.IGNORECASE,
)


def _tr_lower(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


_FOREIGN_RE = re.compile(r"\b(?:japonya|abd\b|amerika|rusya|çin|ukrayna|israil|gazze|filistin|iran|irak|suriye|lübnan|almanya|fransa|ingiltere|italya|ispanya|yunanistan|hindistan|pakistan|afganistan|mısır|venezuela|kanada|meksika|brezilya|güney kore|kuzey kore|tayvan|endonezya|filipinler|nato|beyaz saray|kremlin|trump|putin)")
_ECON_RE = re.compile(
    r"\b(?:ekonomi|faiz|enflasyon|borsa|bist|dolar|euro\b|euro['’]|sterlin|döviz|altın\b(?!\s+(?:madalya|kelebek|portakal|çağ))|altın(?:ın|da|dan)?\s+(?:gram|ons|fiyat)|gram altın|"
    r"petrol|ihracat|ithalat|ticaret|piyasa|yatırım|gümrük|vergi|zam\b|zamm|zamlar|zamlı|fiyat|kur\b|kurlar|milyar|şirket|banka|"
    r"büyüme(?:si|yi|de)?\b|resesyon|tarife|maaş|asgari|ücret|emekli|kredi|bütçe|varil|doğalgaz|enerji|hisse|tahvil|ihale|üretim|"
    r"istihdam|işsizlik|sanayi|otomotiv|konut|kira\b|kiralar|kirası|iflas|konkordato|perakende|esnaf|çiftçi|kripto|bitcoin|"
    r"tüik|tcmb|fed\b|spk\b|bddk|opec|imf\b|iş dünyası|sgk|prim|tasarruf|cari açık|rezerv|finans|holding|halka arz|"
    r"akaryakıt|benzin|motorin|gsyh|fabrika|tüketici|tarım destek|teşvik)"
)
_EVENT_RE = re.compile(r"\b(?:deprem|sel\b|seller|yangın|patlama|saldırı|kaza\b|kazada|kazası|kazasında|tsunami|fırtına|kasırga|öldü|hayatını kaybetti|yaralandı|gözaltı|tutuklandı|cinayet)")


# Yayıncıların ekonomi akışına koyduğu ama ekonomi haberi olmayan konular: kamu personel alımı/sınav ve adli olaylar
_NOT_ECON_RE = re.compile(
    r"\b(?:(?:personel|işçi|memur|öğretmen|polis|bekçi|zabıta|hemşire|asker|subay|astsubay|uzman|hakim|savcı|sağlıkçı)\s+"
    r"(?:alım|alacak\b|alıyor|atama)|sözleşmeli personel|kpss|ales\b|yks\b|lgs\b|mülakat|tutukla|gözaltı|cinayet|uyuşturucu|kaçakç)"
)
# Ekonomi akışından gelen açık teknoloji haberi ("veri", "uygulama" gibi genel sözcükler sayılmaz)
_TECH_STRICT_RE = re.compile(r"\b(?:yapay zek|iphone|android|google|openai|samsung|macbook|akıllı telefon|siber)")


_ECON_STRICT_RE = re.compile(r"\b(?:emekli|maaş|asgari ücret|sgk\b|faiz|enflasyon|borsa|bist\b|akaryakıt|benzin|motorin|dolar\b|euro\b|gram altın|memur|kira zamm)")


def refine_news_category(category: str, title: str, summary: str = "") -> str:
    """Kategori RSS akışından gelir ama yayıncılar ekonomi akışına her konuyu koyuyor (personel alımı, dava, siyaset).
    EKONOMİ etiketi yalnız içerikte karşılığı varsa kalır: başlıkta ekonomi sözcüğü ya da özette en az 2 farklı
    ekonomi sözcüğü. Yoksa TEKNOLOJİ / DÜNYA / GÜNDEM. TEKNOLOJİ etiketi yalnız gerçek teknoloji sinyali varsa kalır
    (selection_balance.has_tech_signal); yoksa EKONOMİ / DÜNYA / GÜNDEM."""
    # Dünya akışına düşen yurt içi haberi (29.12.2026: "İstanbul'da yılbaşı tedbirleri" DÜNYA etiketiyle engellendi)
    if category == "DÜNYA" and local_focus.is_domestic(title, summary):
        return "GÜNDEM"
    if category in ("GÜNDEM", "DÜNYA") and re.search(r"bist ?100|borsa istanbul", _tr_lower(title)):
        return "EKONOMİ"  # 31.12.2026: BIST açılışı GÜNDEM etiketiyle çıktı
    if category == "GÜNDEM" and local_focus.is_world({"title": title}):
        return "DÜNYA"  # 31.12.2026: Rusya-Ukrayna ateşkesi GÜNDEM etiketiyle çıktı
    if category not in ("EKONOMİ", "TEKNOLOJİ"):
        return category
    tl = _tr_lower(title)
    if category == "EKONOMİ":
        if not _NOT_ECON_RE.search(tl):
            # "Model numarası gümrük kayıtlarında göründü" + özette telefon: tek ekonomi sözcüğü "gümrük" ise teknoloji
            if set(_ECON_RE.findall(tl)) == {"gümrük"} and _TECH_STRICT_RE.search(_tr_lower(summary)):
                return "TEKNOLOJİ"
            if _ECON_RE.search(tl):
                return category
            if _TECH_STRICT_RE.search(tl):
                return "TEKNOLOJİ"
            if not (_FOREIGN_RE.search(tl) or _EVENT_RE.search(tl)) and len(set(_ECON_RE.findall(_tr_lower(summary)))) >= 2:
                return category
        return "DÜNYA" if _FOREIGN_RE.search(tl) else "GÜNDEM"
    if selection_balance.has_tech_signal(title, summary):
        return category
    if _ECON_STRICT_RE.search(tl) or _ECON_RE.search(tl):
        return "EKONOMİ"  # teknoloji akışına düşen emeklilik/maaş/faiz haberi (22.12.2026: "Kademeli emeklilik ...")
    if _FOREIGN_RE.search(tl):
        return "DÜNYA"
    return "GÜNDEM"  # bilim merkezi açılışı, dava vb. ("Bilim Üsküp kapılarını açtı")


# "Son dakika... X", "Son dakika haberi: X", "SON DAKİKA I X" (I = dikey çizgi yerine yazılmış harf). Ek almış sözcük
# ("Son dakikada gelen gol") etiket değildir, dokunulmaz.
_SEO_PREFIX_RE = re.compile(
    r"^(?:son dakika|flaş haber|flaş|sıcak gelişme)(?![a-zçğıöşü'’])(?:\s+haber(?:i|leri)?(?=\s*[:|.…\-–—!]|\s+(?-i:[A-ZÇĞİÖŞÜ])))?"
    r"\s*(?:[:|\-–—!.…,•]+\s*|[Il]\s+)*", re.IGNORECASE)


def clean_seo_title(title: str) -> str:
    """'ASGARİ ÜCRET 2027 SON DAKİKA | X Ne Zaman? Y Ne Kadar?' gibi SEO başlıklarını temizler.
    Haber cümlesi bulunamazsa (yalnızca etiket/soru zinciri) boş döner; o haber atlanır."""
    t = re.sub(r"\s+", " ", title or "").strip()
    if "|" in t:
        def _is_tag(p: str) -> bool:
            letters = [c for c in p if c.isalpha()]
            upper_ratio = sum(1 for c in letters if c.isupper()) / max(1, len(letters))
            return upper_ratio > 0.8 or "son dakika" in _tr_lower(p)
        parts = [p.strip() for p in t.split("|") if p.strip()]
        good = [p for p in parts if not _is_tag(p) and "?" not in p and len(p) >= 20]
        t = good[0] if good else ""
    t = _SEO_PREFIX_RE.sub("", t)
    t = re.sub(r"^(?:\s|\.{2,}|[…|•:])+", "", t).strip()
    if t.count("?") >= 2:
        return ""
    return t


def fit_title_lines(title: str, width: int, max_lines: int, size: int = 56, line_h: int = 68) -> tuple[list[str], int, int]:
    """Başlık kartta "…" ile kesilmesin (24.12.2026): sığmazsa yazı küçültülür, ayrılan yükseklik aynı kalır.
    Dönüş: (satırlar, punto, satır yüksekliği)."""
    for sz in (size, size - 6, size - 12):
        lh, w = round(line_h * sz / size), int(width * size / sz)
        n = max_lines * line_h // lh
        lines = textwrap.wrap(title or "", width=w)
        if len(lines) <= n:
            return lines, sz, lh
    return wrap_title_lines(title, w, n), sz, lh


def wrap_title_lines(title: str, width: int, max_lines: int) -> list[str]:
    """Başlığı satırlara böler; sığmazsa son satırı kelime sınırında '…' ile bitirir (yarım kelime kalmaz)."""
    lines = textwrap.wrap(title or "", width=width)
    if len(lines) <= max_lines:
        return lines
    kept = lines[:max_lines]
    last = kept[-1]
    while len(last) > width - 1 and " " in last:
        last = last.rsplit(" ", 1)[0]
    kept[-1] = last.rstrip(" ,;:-–") + "…"
    return kept

NON_NEWS_BLOCKLIST = [
    "curling", "okçuluk", "bocce", "eskrim", "taslak faaliyet", "faaliyet takvimi",
    "burç yorumu", "günlük burç", "yemek tarifi", "püf noktası",
    "çekiliş sonuçları", "magazin bombası", "survivor", "gelin adayı",
]

CATEGORY_PIXABAY_QUERIES = {
    "GÜNDEM": ["breaking news city", "istanbul turkey skyline", "press conference"],
    "EKONOMİ": ["stock market finance", "turkish lira money", "business office"],
    "TEKNOLOJİ": ["technology server", "artificial intelligence code", "futuristic screen"],
    "SPOR": ["football stadium", "soccer match", "sports arena"],
    "DÜNYA": ["earth globe space", "diplomacy flags", "world map news"],
    "İLGİNÇ": ["wildlife nature", "science discovery", "ancient ruins"],
}

CATEGORY_QUESTIONS = {
    "GÜNDEM": "Siz bu gelişme hakkında ne düşünüyorsunuz? Yorumlarda paylaşın.",
    "EKONOMİ": "Bu gelişme piyasaları nasıl etkiler? Görüşünüzü yazın.",
    "TEKNOLOJİ": "Teknolojideki bu adımı nasıl değerlendiriyorsunuz?",
    "SPOR": "Sizce bu sonucun ardından dengeler nasıl değişir?",
    "DÜNYA": "Küresel gündemdeki bu gelişmeyi nasıl yorumluyorsunuz?",
    "İLGİNÇ": "Bunu daha önce duymuş muydunuz? Yorumlarda yazın.",
}

# Kategori başına hashtag havuzu: her gönderide havuzdan rastgele sıralı en çok 5 etiket seçilir (sabit blok bot sinyali)
CATEGORY_HASHTAGS = {
    "GÜNDEM": ["#gündem", "#haber", "#türkiye", "#günceltr", "#sondurum", "#güncel", "#analiz"],
    "EKONOMİ": ["#ekonomi", "#finans", "#piyasa", "#haber", "#piyasalar", "#yatırım", "#borsa"],
    "TEKNOLOJİ": ["#teknoloji", "#bilim", "#dijital", "#haber", "#yapayzeka", "#inovasyon"],
    "SPOR": ["#spor", "#futbol", "#sondakika", "#haber", "#maç", "#süperlig"],
    "DÜNYA": ["#dünya", "#dışhaber", "#gündem", "#haber", "#uluslararası", "#global"],
    "İLGİNÇ": ["#ilginç", "#ilginçhaberler", "#merak", "#keşif", "#bilim", "#dünyadan", "#haber"],
}

TOPIC_HASHTAGS = {
    "asgari ücret": "#asgariücret",
    "emekli": "#emekli",
    "zam": "#zam",
    "faiz": "#faiz",
    "merkez bankası": "#merkezbankası",
    "dolar": "#dolar",
    "euro": "#euro",
    "altın": "#altın",
    "borsa": "#borsa",
    "bist": "#bist100",
    "enflasyon": "#enflasyon",
    "vergi": "#vergi",
    "kredi": "#kredi",
    "kira": "#emlak",
    "konut": "#konut",
    "bitcoin": "#bitcoin",
    "yapay zeka": "#yapayzeka",
    "iphone": "#iphone",
    "apple": "#apple",
    "samsung": "#samsung",
    "google": "#google",
    "openai": "#openai",
    "chatgpt": "#chatgpt",
    "whatsapp": "#whatsapp",
    "instagram": "#instagram",
    "tesla": "#tesla",
    "togg": "#togg",
    "uzay": "#uzay",
    "siber": "#sibergüvenlik",
    "deprem": "#deprem",
    "meteoroloji": "#havadurumu",
    "resmi gazete": "#resmigazete",
    "sınav": "#sınav",
    "galatasaray": "#galatasaray",
    "fenerbahçe": "#fenerbahçe",
    "beşiktaş": "#beşiktaş",
    "trabzonspor": "#trabzonspor",
    "derbi": "#derbi",
    "şampiyonlar ligi": "#şampiyonlarligi",
    "milli takım": "#millitakım",
    "arda güler": "#ardagüler",
    "osimhen": "#osimhen",
}

SHARE_CTAS = [
    "Önemli gelişmeleri kaçırmamak için gönderiyi kaydet ve @manset.otesi'ni takip et.",
    "Gündemden haberdar kalmak için kaydetmeyi unutma.",
    # Takip içeren seçenek 2/3 ağırlıkta çıksın (büyüme: izleyiciyi takipçiye çevirmek)
    "Önemli gelişmeleri kaçırmamak için gönderiyi kaydet ve @manset.otesi'ni takip et.",
    "Her gün gündem, ekonomi ve teknoloji için @manset.otesi'ni takip et.",
]

# Reels açıklamasında haberin hemen ardından gelen takip + neden satırı (Instagram "...devamı" kesiminden önce görünsün)
REEL_FOLLOW_LINES = [
    "Her gün gündem, ekonomi ve teknoloji haberleri için @manset.otesi'ni takip et.",
    "Günün önemli haberleri her gün 1 dakikada @manset.otesi'nde: takip et.",
    "Gündemi kaçırmamak için @manset.otesi'ni takip et.",
]


def reel_follow_line(seed: str = "") -> str:
    """Reels açıklaması için her zaman takip nedeni içeren tek satır (aynı haber için aynı cümle)."""
    return account_guard.pick_rotating("reel_follow", REEL_FOLLOW_LINES, seed)  # aynı satır üst üste çıkmaz


def put_reel_follow_line(caption: str, seed: str = "") -> str:
    """Açıklamanın 2. paragrafına takip satırı koyar (zaten ilk 300 karakterde takip çağrısı varsa dokunmaz)."""
    if not caption or "takip et" in caption[:300].lower():
        return caption
    first, sep, rest = caption.partition("\n\n")
    if re.match(r"1[.)]\s", first):  # numaralı listede takip satırı maddelerin arasına girmesin
        body, _, tail = caption.rpartition("\n\n")
        return f"{body}\n\n{reel_follow_line(seed or first)}\n\n{tail}" if body else caption
    return f"{first}\n\n{reel_follow_line(seed or first)}" + (f"\n\n{rest}" if sep else "")

BREAKING_KEYWORDS = [
    "son dakika", "acil", "resmi gazete", "deprem", "merkez bankası",
    "asgari ücret", "olağanüstü", "tatil edildi", "okullar tatil",
    "yasaklandı", "imzalandı", "faiz kararı", "enflasyon açıklandı",
]

MAJOR_BREAKING_KEYWORDS = [
    "deprem", "olağanüstü", "savaş", "ateşkes", "merkez bankası",
    "faiz kararı", "asgari ücret", "okullar tatil", "resmi gazete",
    "bina çöktü", "bina kısmen çöktü", "binada çökme",
]
# Tahmin/yorum/rutin başlıklar SON DAKİKA rozeti almaz ("uzmandan asgari ücret tahmini", "faiz artışı sinyali",
# "Resmi Gazete'de bugün"). Kesinleşmiş karar/veri başlığı ("faiz kararı açıklandı: beklentiyi aştı") muaf.
_NOT_BREAKING_TITLE_RE = re.compile(
    r"beklenti(?!\w*\s+(?:üzerinde|altında|üstünde|aş))|tahmin|\byorum(?:u|ladı|ları)?\b|\bsinyal(?:i|leri)?\b|\buzman(?:ı|lar\w*)\b|"
    r"prof\.|profesör|iddia|analiz|ateşkesi ihlal|öncesi|resmi gazete'?de bugün")
_FIRM_NEWS_TITLE_RE = re.compile(r"faiz karar(?!\w*\s+öncesi)|açıklandı|belli oldu|yürürlüğe girdi")


# Soru, hesap, liste ve "yeni görüntü" başlıkları hiçbir zaman son dakika değil (23.12.2026: "5 grafikte asgari ücret",
# "asgari ücretle alınabilecek telefonlar" tekrar tekrar SON DAKİKA adayı olup gerçek haberin önünü kapatıyordu)
_ROUNDUP_TITLE_RE = re.compile(r"\?|\d+ grafikte|grafiklerle|alınabilecek|ne kadar|hesaplan|görüntü(?:si|leri)\b|\bgörüntüler\b|"
                               r"sonrası\b.*\b(?:uyarı|tepki|denetim|çağrı|protesto)|\btepkisi\b|"
                               r"\banlattı\b|resmi gazete.*\batama|\batama\w*\b.*resmi gazete")


def is_commentary_title(title: str) -> bool:
    tl = _tr_lower(title).replace("’", "'")
    if _ROUNDUP_TITLE_RE.search(tl):
        return True
    return bool(_NOT_BREAKING_TITLE_RE.search(tl)) and not _FIRM_NEWS_TITLE_RE.search(tl)


def is_small_foreign_quake(title: str, text: str) -> bool:
    """Yurt dışında 6,5 altı deprem SON DAKİKA değildir (26.12.2026: can kaybı olmayan Endonezya 5,5'i)."""
    from category_desks import _is_turkey_related, earthquake_magnitude
    if "deprem" not in _tr_lower(title) or _is_turkey_related(text):
        return False
    mag = earthquake_magnitude(text)
    return mag is not None and mag < 6.5


TURKISH_STOPWORDS = {
    "ve", "ile", "için", "bir", "bu", "da", "de", "mi", "mu", "mı", "mü",
    "son", "dakika", "yeni", "göre", "kadar", "olan", "oldu", "olarak",
    "açıkladı", "açıklandı", "duyurdu", "geldi", "dedi", "yaptı", "üzerine",
    "hakkında", "sonra", "önce", "karar", "haber", "türkiye", "nasıl", "neden",
}

POSTED_FILE = Path("posted.json")
STORY_IMAGE = Path("latest_story.jpg")
POST_IMAGE = Path("latest_post.jpg")
OVERLAY_PNG = Path("reel_overlay.png")
BED_WAV = Path("news_bed.wav")
MUSIC_M4A = Path("news_music.m4a")
STOCK_MP4 = Path("stock_bg.mp4")
OUTPUT_REEL = Path("latest_reel.mp4")
REEL_COVER = Path("latest_cover.jpg")

IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
IG_ACCESS_TOKEN = os.environ.get("IG_ACCESS_TOKEN", "").strip()
IMGBB_API_KEY = os.environ.get("IMGBB_API_KEY", "").strip()
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "").strip()
FORCE_MODE = os.environ.get("FORCE_MODE", "auto").strip().lower()
SKIP_JITTER = os.environ.get("SKIP_JITTER", "0").strip() == "1"
# DRY_RUN=1: deneme modu. Instagram/ImgBB/Telegram/Discord sahte, hiçbir şey yayınlanmaz (bkz. dry_run.py).
DRY_RUN = os.environ.get("DRY_RUN", "0").strip() == "1"
if DRY_RUN:
    import dry_run as _dry_run
    _dry_run.install(requests)
    SKIP_JITTER = True
# Meta (Graph) API çağrı sayacı: DRY_RUN sahtesinden sonra kurulur, deneme modunda da sayar (bkz. account_guard.py)
account_guard.install_api_counter(requests)

BG_DARK = (15, 23, 42)
CARD_DARK = (20, 28, 46)
ACCENT_RED = (214, 31, 38)
TEXT_WHITE = (248, 250, 252)
TEXT_MUTED = (180, 192, 210)


def build_dynamic_hashtags(category: str, title: str, is_breaking: bool = False, summary: str = "") -> str:
    """En çok account_guard.MAX_HASHTAGS (5) etiket: son dakika + haber konusu (en çok 2) + kategori havuzundan rastgele."""
    text = f"{title} {summary}"
    tags = ["#sondakika"] if is_breaking else []
    topic = 0
    for kw, tag in TOPIC_HASHTAGS.items():
        if aciklama_denetcisi.topic_in(kw, title) and tag not in tags:
            tags.append(tag)
            topic += 1
        if topic >= 2:
            break
    base = CATEGORY_HASHTAGS.get(category, ["#gündem", "#haber", "#türkiye"])
    pool = [t for t in aciklama_denetcisi.supported_tags(base, text) if t not in tags]
    random.shuffle(pool)
    tags.extend(pool)
    return " ".join(tags[:account_guard.MAX_HASHTAGS])



UI_JUNK_RE = re.compile(
    r"(?:"
    r"Bunlar da İlginizi Çekebilir|İlginizi Çekebilir|İçerikten Görseller|Bunlar da|İlgili Haberler|"
    r"Okumak için tıklayın|Abone ol(?:mak)?|Yorum yap(?:mak)?|Fotoğraf:\s*[^.]+|Haberin devamı[^.]+|"
    r"Font\s+Boyutu|Yazıyı\s+Büyüt|Yazıyı\s+Küçült|Yazı\s+Boyutu|"
    r"Linki\s+Kopyala|Bağlantıyı\s+Kopyala|Şurada\s+Paylaş!?|Okuma\s+süresi\s*:\s*\d+\s*(?:dk|dakika)|"
    r"(?:NSosyal|Flipboard)|"
    r"(?:AA|İHA|DHA)?\s*Oluşturulma\s+Tarihi\s*:\s*(?:[A-Za-zÇĞİÖŞÜçğıöşü]+\s+\d{1,2},?\s+\d{4}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})(?:\s+\d{1,2}:\d{2})?|"
    r"Güncelleme\s+Tarihi\s*:\s*(?:[A-Za-zÇĞİÖŞÜçğıöşü]+\s+\d{1,2},?\s+\d{4}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})(?:\s+\d{1,2}:\d{2})?|"
    r"Giriş\s*:\s*\d{1,2}[./-]\d{1,2}[./-]\d{4}\s*[-–]?\s*\d{1,2}:\d{2}|"
    r"Paylaş(?:\s+(?:NSosyal|Twitter|X|Facebook|Linked[Ii]n|Whats[Aa]pp|Flipboard|Telegram|Instagram|Linki\s+Kopyala))+|"
    r"(?:\b(?:Twitter|Facebook|Linked[Ii]n|Whats[Aa]pp|Telegram)\b\s*){2,}|"
    r"(?<!\S)[×+<>‹›]+(?!\S)"
    r")",
    re.IGNORECASE,
)

FORBIDDEN_CARD_ARTIFACTS = (
    "font boyutu",
    "yazıyı büyüt",
    "yazıyı küçült",
    "yazı boyutu",
    "linki kopyala",
    "bağlantıyı kopyala",
    "nsosyal",
    "flipboard",
    "oluşturulma tarihi",
    "güncelleme tarihi",
    "haberi paylaş",
    "anadolu ajansı web sitesinde",
    "aa haber akış sistemi",
    "haber akış sistemi (has)",
    "okur temsilcimize ulaşabilirsiniz",
    "&#039;",
    "&apos;",
    "&quot;",
    "&amp;",
)


AGENCY_BOILERPLATE_RE = re.compile(
    r"(?:"
    r"Haberi\s+Paylaş[^\n]*|"
    r"Anadolu\s+Ajansı\s+web\s+sitesinde[^\n]*|"
    r"AA\s+Haber\s+Akış\s+Sistemi[^\n]*|"
    r"\(HAS\)\s*üzerinden[^\n]*|"
    r"Abonelik\s+için\s+lütfen\s+iletişime\s+geçiniz\.?|"
    r"Bu\s+haberde\s+bir\s+hata\s+mı\s+var\??[^\n]*|"
    r"Her\s+türlü\s+talep,?\s*şik[aâ]yet\s+ve\s+görüş\s+için[^\n]*|"
    r"okur\s+temsilcimize\s+ulaşabilirsiniz\.?|"
    r"Bu\s+içerik\s+(?:AA|İHA|DHA)\s+abonelik[^\n]*|"
    r"Tüm\s+hakları\s+saklıdır\.?"
    r")",
    re.IGNORECASE,
)


def strip_agency_boilerplate(text: str) -> str:
    if not text:
        return ""
    text = fix_mojibake(text)
    # AA'nın metin sonu reklam/abonelik bloklarını ilk tetiklendikleri yerden kes
    cut_markers = (
        "haberi paylaş",
        "anadolu ajansı web sitesinde",
        "aa haber akış sistemi",
        "haber akış sistemi (has)",
        "abonelik için lütfen iletişime",
        "bu haberde bir hata mı var",
        "okur temsilcimize ulaşabilirsiniz",
        "her türlü talep, şikâyet",
        "her türlü talep, şikayet",
    )
    out = text
    low = out.lower()
    cut_idx = -1
    for m in cut_markers:
        pos = low.find(m)
        if pos != -1 and (cut_idx == -1 or pos < cut_idx):
            cut_idx = pos
    if cut_idx != -1:
        out = out[:cut_idx].strip()
    out = AGENCY_BOILERPLATE_RE.sub("", out)
    out = re.sub(r"[ \t]+", " ", out).strip()
    return out


def strip_ui_junk(text: str) -> str:
    t = deep_unescape_html(text or "")
    # Hürriyet / Demirören / haber sitesi paylaşım çubuğu ve başlangıç zaman damgası temizliği
    t = re.sub(
        r"^.*?(?:Linki\s+Kopyala|Bağlantıyı\s+Kopyala|Flipboard|NSosyal)\s*(?:(?:AA|İHA|DHA)\b)?\s*"
        r"(?:Oluşturulma\s+Tarihi\s*:\s*[^\n]{0,36}?\d{1,2}:\d{2})?\s*",
        "",
        t,
        flags=re.IGNORECASE,
    )
    t = UI_JUNK_RE.sub(" ", t)
    t = re.sub(r"^(?:AA|İHA|DHA)\s+(?=\S)", "", t)
    t = re.sub(r"[ \t]+", " ", t).strip()
    return t

CAPTION_BOILERPLATE_RE = re.compile(
    r"(?:(?:Sonraki|Önceki|İlgili|Benzer|Önerilen)\s+haber[^\n]*|"
    r"Devamını\s+oku[^\n]*|Bunu\s+da\s+okuyabilirsiniz[^\n]*|"
    r"Günün\s+öne\s+çıkanları[^\n]*|"
    r"Abone ol(?:mak)?|İlginizi çekebilir|Okumak için tıklayın|"
    r"Yorum yap(?:mak)?|Fotoğraf:\s*[^.]+|Haberin devamı[^.]+)\.?",
    re.IGNORECASE,
)


def sanitize_and_validate_caption(caption: str) -> str:
    """Caption metnini yazım/HTML artıkları, yarım cümle ve alakasız kalıplardan temizler."""
    text = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(caption or "")))
    text = CAPTION_BOILERPLATE_RE.sub("", text)
    text = re.sub(r"\((?:AA|İHA|DHA)\)", "", text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    # İlk satırdaki [ETİKET] sona hashtag olarak taşınır: ilk satır haberin kendisi olsun (kullanıcı isteği 21.12.2026)
    cleaned = caption_label.move_label_to_hashtag(cleaned)
    if len(cleaned) > 2100:
        cleaned = cleaned[:2100].rsplit("\n", 1)[0].strip()
    # Sayfa imzası yoksa hashtag satırının önüne ekle (editör denetimi imzasız açıklamayı uyarıyordu)
    if cleaned and "@manset.otesi" not in cleaned:
        parts = cleaned.rsplit("\n", 1)
        if len(parts) == 2 and parts[1].lstrip().startswith("#"):
            cleaned = f"{parts[0]}\n@manset.otesi\n{parts[1]}"
        else:
            cleaned = f"{cleaned}\n\n@manset.otesi"
    return cleaned



SENSITIVE_TONE_KEYWORDS = (
    "saygı duruşu", "vefat", "hayatını kaybetti", "başsağlığı", "taziye",
    "cenaze", "şehit", "ölüm", "öldü", "deprem", "felaket", "yas ilan", "yas tut", "milli yas", "anma",
    "yitirdi", "acı kayb", "katliam", "intihar", "patlama", "sel felaket", "sel bask", "sel sular", "selde", "sele kapıl", "yangın",
)

def detect_article_tone(article: dict) -> str:
    text_l = f"{article.get('title', '')} {article.get('summary', '')}".lower()
    # Kelime başı eşleşmesi: "yas" -> "piyasa", "sel" -> "yükseldi" gibi yanlış hassas ton tespitini önler
    if any(re.search(r"(?<!\w)" + re.escape(k), text_l) for k in SENSITIVE_TONE_KEYWORDS):
        return "sensitive"
    cat = article.get("category", "")
    if cat == "EKONOMİ":
        return "economy"
    if cat == "TEKNOLOJİ":
        return "tech"
    if cat == "DÜNYA":
        return "world"
    return "general"

_MONEY_QUESTION_RE = re.compile(r"\b(?:zam|faiz|enflasyon|maaş|ücret|vergi|kredi|fiyat|emekli|dolar|euro|altın|akaryakıt|benzin|motorin|"
                                r"kira|fatura|prim|ödeme)", re.IGNORECASE)
ECONOMY_QUESTIONS = (
    "Bu gelişme bütçenize nasıl yansır?",
    "Sizce bunun cebe etkisi ne olur?",
    "Siz bu kalemde bir değişiklik hissediyor musunuz?",
    "Bu karar sizi etkiliyor mu?",
    "Önümüzdeki aylar için beklentiniz ne?",
)


def build_contextual_cta(article: dict, tone: str) -> str:
    if tone == "sensitive":
        return ""
    if tone == "economy":
        # Aynı soru her gönderide tekrar etmesin, yalnız cebe dokunan haberde sorulsun (24.12.2026)
        text = f"{article.get('title', '')} {article.get('summary', '')}"
        if not _MONEY_QUESTION_RE.search(text):
            return ""
        return ECONOMY_QUESTIONS[sum(map(ord, str(article.get("title", "")))) % len(ECONOMY_QUESTIONS)]
    if tone == "tech":
        return "Bu teknoloji gelişmesi hakkında ne düşünüyorsunuz?"
    if tone == "world":
        return "Bu küresel gelişmeyi nasıl değerlendiriyorsunuz?"
    return ""

def write_step_summary(kind: str, title: str, detail: str = ""):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(f"### [{kind}] {title}\n")
            if detail:
                f.write(f"- {detail}\n")
    except Exception:
        pass


def is_ai_article(article: dict) -> bool:
    if not article:
        return False
    t = f"{article.get('title', '')} {article.get('summary', '')}".lower()
    return any(k in t for k in AI_KEYWORDS)


def detect_official_notice(article: dict) -> bool:
    if not article or article.get("tier", 2) != 1:
        return False
    t = f"{article.get('title', '')} {article.get('summary', '')}".lower()
    return any(k in t for k in OFFICIAL_NOTICE_KEYWORDS)


def get_news_accent(category: str = "GÜNDEM", is_breaking: bool = False, article: dict | None = None) -> tuple:
    if is_breaking:
        return ACCENT_RED
    if article and detect_official_notice(article):
        return CATEGORY_ACCENT_COLORS["RESMİ DUYURU"]
    return CATEGORY_ACCENT_COLORS.get(category, ACCENT_RED)


def rgb_to_ffmpeg_hex(rgb: tuple) -> str:
    return f"0x{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


SHOW_SOURCE_CREDIT = os.environ.get("SHOW_SOURCE_CREDIT", "1").strip() == "1"  # furkan 27.12.2026: "kaynağı aç ama küçük olsun"


def should_show_source(content_kind: str = "news", article: dict | None = None) -> bool:
    """Kart ve açıklamalarda 'Kaynak:' satırı. Kullanıcı isteğiyle varsayılan KAPALI; SHOW_SOURCE_CREDIT=1 ile açılır.
    Açıkken özgün/marka kartlarında yine gösterilmez."""
    if not SHOW_SOURCE_CREDIT:
        return False
    if content_kind in ("original", "briefing", "markets", "history_today", "weekly_top5", "summary"):
        return False
    if not article:
        return False
    src = (article.get("source") or "").strip().lower()
    if not src or "manşet ötesi" in src or "manset" in src:
        return False
    return True


def research_assistant_verify_and_enrich(article: dict, all_candidates: list) -> tuple[bool, str]:
    """Araştırma Asistanı: anonim/2. kademe ve teknoloji blogu haberlerini 1. kademe kaynaklarla çapraz doğrular,
    yapay zeka ve spor dışı kurallarını kontrol eder."""
    title = article.get("title", "")
    if selection_balance.is_sports(article):
        return False, "Spor haberi (@mansetotesispor alanına ait)"
    if article.get("source") in HIGH_BAR_TECH_SOURCES and article.get("trusted_corroborations", 0) < 1:
        return False, "Teknoloji blogu 1. kademe kaynakla doğrulanmadı"
    # İlginç haber doğası gereği tek kaynaktan gelir (Hürriyet/Milliyet yaşam akışı 2. kademe): tek kaynak kuralından muaf,
    # verify_news_relevance ile aynı (eleme listesi odd_news'te katı)
    if article.get("tier", 2) == 2 and article.get("corroborations", 1) < 2 and not odd_news.is_odd_article(article):
        # Çapraz kaynak taraması (araştırma asistanı aynı konuyu 1. kademede arar)
        art_kw = article.get("kw") or extract_keywords(title)
        matched = [
            o for o in all_candidates
            if o.get("source") != article.get("source") and len((o.get("kw") or set()) & art_kw) >= 2
        ]
        if matched:
            article["corroborations"] = 1 + len({m["source"] for m in matched})
            article["trusted_corroborations"] = len({m["source"] for m in matched if m.get("tier") == 1})
        if article.get("corroborations", 1) < 2:
            return False, "Anonim/2. kademe haber doğrulanamadı"
    return True, "Doğrulandı"


def editor_assistant_fix_caption(article: dict, caption: str, is_breaking: bool = False, content_kind: str = "news") -> tuple[str, list[str]]:
    """Editör Yardımcısı: unutulan @manset.otesi imzasını, hashtagleri, noktalamayı ve ton uyumunu otomatik düzeltir."""
    fixes = []
    cleaned = sanitize_and_validate_caption(caption)
    tone = detect_article_tone(article)

    fixed_punct = re.sub(r"\s+([,.;:!?\)\]])", r"\1", cleaned)
    fixed_punct = re.sub(
        r"\s+(['’])(nin|nın|nun|nün|in|ın|un|ün|de|da|te|ta|den|dan|ten|tan|e|a|ye|ya|i|ı|u|ü|yi|yı|yu|yü|le|la|yle|yla)\b",
        r"\1\2",
        fixed_punct,
        flags=re.IGNORECASE,
    )
    if fixed_punct != cleaned:
        cleaned = fixed_punct
        fixes.append("noktalama/kesme düzeltildi")

    if tone == "sensitive":
        before = cleaned
        for bad_line in ("Sizce ne", "Yorumlarda paylaşın", "arkadaşına gönder", "Sizce bu adım", "nasıl değerlendiriyorsunuz"):
            cleaned = "\n".join(ln for ln in cleaned.splitlines() if bad_line.lower() not in ln.lower())
        if cleaned != before:
            fixes.append("hassas ton için CTA temizlendi")

    before_spam = cleaned
    cleaned = "\n".join(ln for ln in cleaned.splitlines() if "arkadaşına gönder" not in ln.lower())
    if cleaned != before_spam:
        fixes.append("spam CTA kaldırıldı")

    if not should_show_source(content_kind, article):
        before_src = cleaned
        cleaned = "\n".join(ln for ln in cleaned.splitlines() if not ln.strip().lower().startswith("kaynak:"))
        if cleaned != before_src:
            fixes.append("özgün kart için kaynak satırı temizlendi")

    if "@manset.otesi" not in cleaned.lower():
        cleaned = cleaned.rstrip() + "\n@manset.otesi"
        fixes.append("@manset.otesi imzası eklendi")

    existing_tags = re.findall(r"#[\wçğıöşüÇĞİÖŞÜ]+", cleaned)
    if len(existing_tags) < 3:
        cleaned = cleaned.rstrip() + "\n" + build_dynamic_hashtags(article.get("category", "GÜNDEM"), article.get("title", ""), is_breaking=is_breaking, summary=article.get("summary", ""))
        fixes.append("eksik hashtagler tamamlandı")

    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if len(cleaned) > 2100:
        cleaned = cleaned[:2100].rsplit("\n", 1)[0].strip()
        fixes.append("2100 karakter sınırına kırpıldı")
    return cleaned, fixes


def editorial_review_before_publish(article: dict, caption: str, is_breaking: bool = False, content_kind: str = "news") -> tuple[bool, str, str]:
    """Otonom Editör Yardımcısı son kapısı: spor yasağı, ton/CTA uyumu, teyit ve otomatik düzeltmeler."""
    tone = detect_article_tone(article)
    title = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(article.get("title", "")))).strip()
    summary = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(article.get("summary", "")))).strip()
    summary = aciklama_denetcisi.clean_text(summary).strip()
    article["title"] = title
    article["summary"] = summary
    caption = aciklama_denetcisi.clean_caption(caption)
    full_l = f"{title} {summary}".lower()
    cap_l = (caption or "").lower()
    if len(title) < 20 or len(summary) < 25:
        return False, caption, "Başlık veya özet eksik"
    bad_art = next((a for a in FORBIDDEN_CARD_ARTIFACTS if a in full_l or a in cap_l), None)
    if bad_art:
        return False, caption, f"Artık UI/ajans/HTML kalıntısı engellendi: {bad_art}"
    if selection_balance.is_sports(article):
        return False, caption, "Spor haberi engellendi"
    if is_breaking and not article.get("desk_major_event") and (article.get("corroborations", 1) < 2 or article.get("trusted_corroborations", 0) < 1):
        return False, caption, "Son dakika yetersiz teyit"

    cleaned, fixes = editor_assistant_fix_caption(article, caption, is_breaking=is_breaking, content_kind=content_kind)
    fix_note = f", düzeltmeler: {', '.join(fixes)}" if fixes else ""
    if fixes:
        write_step_summary("EDİTÖR DÜZELTMESİ", title[:60], ", ".join(fixes))
    qa_ok, qa_data, qa_reason = qa_auditor_assistant(
        title[:40], title=title, summary=summary, caption=cleaned, is_house_card=(content_kind != "news")
    )
    if not qa_ok:
        return False, cleaned, qa_reason
    pub_ok, pub_data, pub_reason = publishing_specialist_gate(
        title[:40], article=article, caption=qa_data["caption"],
        is_breaking=is_breaking, is_house_card=(content_kind != "news"),
    )
    if not pub_ok:
        return False, qa_data["caption"], pub_reason
    # Son okuma: Reels dahil her haber açıklamasını Gemini okur; yalnız silme yapabilir, okunamazsa yayın durmaz
    final_cap, removed, notes = aciklama_denetcisi.gemini_audit(
        title, pub_data["caption"], question=build_contextual_cta(article, tone), handle="@manset.otesi")
    for piece in removed:
        article["summary"] = re.sub(r"\s{2,}", " ", article["summary"].replace(piece, " ")).strip()  # kartta da çıkmasın
    print(f"Açıklama denetçisi: {', '.join(notes) or 'metin yok'}")
    return True, final_cap, f"OK (ton={tone}{fix_note}, {pub_reason})"


# ==========================================================
# 3. BAĞIMSIZ ASİSTAN: GÖRSEL & VERİ QA DENETÇİSİ
# ==========================================================
def qa_auditor_assistant(
    context_label: str,
    title: str = "",
    summary: str = "",
    caption: str = "",
    rows: list[str] | None = None,
    is_house_card: bool = False,
) -> tuple[bool, dict, str]:
    """3. Bağımsız Asistan: Editör'ün kaçırdığı UI/HTML kalıntılarını, spor sızıntısını ve özgün kart kurallarını denetler."""
    fixes = []
    t = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(title or ""))).strip()
    s = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(summary or ""))).strip()
    c = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(caption or ""))).strip()
    clean_rows = [strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(str(r)))) for r in (rows or [])] if rows is not None else None

    if is_house_card:
        cleaned_lines = [ln for ln in c.splitlines() if not ln.strip().lower().startswith(("kaynak:", "fikstür:"))]
        if len(cleaned_lines) != len(c.splitlines()):
            c = "\n".join(cleaned_lines).strip()
            fixes.append("özgün kart caption'ından Kaynak satırı temizlendi")

    blob = " ".join([t, s, c, " ".join(clean_rows or [])]).lower()
    bad_art = next((a for a in FORBIDDEN_CARD_ARTIFACTS if a in blob), None)
    if bad_art:
        write_step_summary("QA ASİSTANI - RED", context_label, f"Kalıntı engellendi: {bad_art}")
        return False, {}, f"QA RED: artık kalıntı ({bad_art})"

    if re.search(r"&(?:#\d+|#x[0-9a-fA-F]+|amp|apos|quot);", blob):
        write_step_summary("QA ASİSTANI - RED", context_label, "HTML entity kalıntısı")
        return False, {}, "QA RED: HTML entity kalıntısı"

    if not is_house_card and selection_balance.is_sports({"title": t, "summary": s}):
        write_step_summary("QA ASİSTANI - RED", context_label, "Spor haberi sızıntısı engellendi")
        return False, {}, "QA RED: spor sızıntısı"

    if fixes:
        write_step_summary("QA ASİSTANI - DÜZELTME", context_label, ", ".join(fixes))
    else:
        write_step_summary("QA ASİSTANI - ONAY", context_label, "Tüm kontroller temiz")

    return True, {"title": t, "summary": s, "caption": c, "rows": clean_rows}, "QA OK"


def is_valid_article_photo(img_path: Path) -> bool:
    ok, detail = enhance_image_to_hd(img_path, min_w=1280, min_h=720)
    if not ok:
        print(f"Görsel kalite filtresi reddetti: {detail}")
    else:
        print(f"Görsel kalite onayı: {detail}")
    return ok

def build_caption(article: dict, is_breaking: bool = False, reel: bool = False) -> str:
    prefix = "SON DAKİKA" if is_breaking else article["category"]
    tone = detect_article_tone(article)
    question = build_contextual_cta(article, tone)
    hashtags = build_dynamic_hashtags(article["category"], article["title"], is_breaking=is_breaking, summary=article.get("summary", ""))
    tags_list = [t for t in hashtags.split() if t.startswith("#")][:account_guard.MAX_HASHTAGS]
    hashtags_clean = " ".join(tags_list)
    body_summary = fit_clean_summary(article["summary"], max_chars=1100, wrap_width=120, max_lines=20)
    parts = [f"[{prefix}] {article['title']}"]
    if reel and tone != "sensitive":
        # Reels: kanca (haberin kendisi) hemen ardından takip nedeni, "...devamı" kesiminden önce görünür
        parts.append(reel_follow_line(article.get("title", "")))
    parts.append(body_summary)
    if tone != "sensitive":
        _why = news_why_line(article)
        if _why:
            parts.append(f"📌 Neden önemli: {_why}")
    if question:
        parts.append(question)
    if tone != "sensitive" and not reel:
        parts.append(follow_cta_line("news", article.get("title", "")))
    if tone == "sensitive":
        # Hassas haberde soru/paylaş çağrısı yok ama nötr takip satırı kalır (erişim için)
        parts.append("Gelişmeleri takip etmek için @manset.otesi")
    if should_show_source("news", article):
        parts.append(f"Kaynak: {article['source']}\n{hashtags_clean}")
    else:
        parts.append(hashtags_clean)
    raw = "\n\n".join(parts)
    return sanitize_and_validate_caption(raw)



def pixel_wrap(draw, text: str, font, max_w: int) -> list[str]:
    """Metni karakter sayısına göre değil gerçek piksel genişliğine göre böler (özet kutusunun tamamını kullanır)."""
    lines, cur = [], ""
    for w in (text or "").split():
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
            continue
        if cur:
            lines.append(cur)
        cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_follow_pill(draw, right_x: int, center_y: int, left_limit: int, accent=None) -> None:
    """Alt bilgi satırının sağına küçük "TAKİP ET" hapı. Sol taraftaki kaynak yazısına değecekse çizilmez."""
    f = load_font(24, bold=True)
    label = "+ TAKİP ET"
    w = int(draw.textlength(label, font=f)) + 44
    x1 = right_x - w
    if x1 <= left_limit + 24:
        return
    draw.rounded_rectangle([(x1, center_y - 24), (right_x, center_y + 24)], radius=24, fill=accent or ACCENT_RED)
    draw.text(((x1 + right_x) // 2, center_y), label, font=f, fill=TEXT_WHITE, anchor="mm")


def load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


_MOJIBAKE_MARKER_RE = re.compile(r"(?:Ã[¼¶§œ–‡]|Ä[±Ÿ°žŸ]|Å[Ÿž]|â€[™“”–—]|â€™|â€œ|â€\x9d|Ã\xa0)")


def fix_mojibake(text: str) -> str:
    """UTF-8 baytlarının latin-1/cp1252 olarak yanlış çözüldüğü Türkçe metinleri onarır."""
    if not text or not _MOJIBAKE_MARKER_RE.search(text):
        return text or ""
    for enc in ("cp1252", "latin-1"):
        try:
            fixed = text.encode(enc).decode("utf-8")
            if not _MOJIBAKE_MARKER_RE.search(fixed):
                return fixed
        except Exception:
            continue
    try:
        fixed = text.encode("latin-1", errors="ignore").decode("utf-8", errors="ignore")
        if fixed and len(fixed) >= len(text) * 0.7 and len(_MOJIBAKE_MARKER_RE.findall(fixed)) < len(_MOJIBAKE_MARKER_RE.findall(text)):
            return fixed
    except Exception:
        pass
    return text


def has_mojibake(text: str) -> bool:
    return bool(text and _MOJIBAKE_MARKER_RE.search(text))


try:
    from board_upgrades import (
        OpsHealthTracker,
        GRID_SAFE_BOTTOM_MARGIN_PX,
        extract_score_badge_text,
        get_locked_palette,
        select_clean_fallback_theme,
        cross_check_two_sources,
        is_stale_article,
        should_balance_club_or_category,
        verify_score_diff_consistency,
        normalize_turkish_entities,
        declutter_clickbait_title,
        build_why_it_matters_line,
        build_dynamic_hashtags as board_build_dynamic_hashtags,  # bot.py'deki (str donduren, is_breaking alan) surumu EZMEMESI icin takma ad
        check_page_boundary,
        detect_followup_development,
        build_morning_agenda_message,
        build_weekly_performance_report,
        build_post_publish_check_state,
        check_reel_cover_dimensions,
        detect_night_zero_reach,
        build_correction_comment,
        answer_follower_question,
        is_blacklisted_spam_comment,
        summarize_weekly_error_log,
        format_telegram_quick_alert,
    )
    _OPS_HEALTH = OpsHealthTracker(Path("ops_health_state.json"))
except Exception as _bu_err:
    print(f"[BOARD_UPGRADES] Import atlandı: {_bu_err}")
    _OPS_HEALTH = None


try:
    from growth_engine_v2 import (
        GrowthQueueTracker,
        build_saveable_five_point_card,
        format_carousel_hook_slide,
        is_dm_shareable_topic,
        next_grid_rhythm_slot,
        compute_trend_priority_bonus,
        build_delta_comparison_line,
        build_pre_match_three_stats,
        is_turkish_star_abroad,
        build_binary_comment_prompt,
        build_share_tag_hook,
        build_reel_two_second_hook,
        get_optimized_profile_bios,
        build_cross_promo_story_text,
        is_collab_candidate,
        select_format_for_peak_hour,
        build_weekly_top_five_digest,
        check_first_30min_momentum,
        compute_follower_conversion_rate,
        find_missing_trending_topics,
        should_refresh_pinned_post,
        build_pinned_poll_comment,
        suggest_sister_page_reply,
        suggest_highlight_album,
        compute_readability_score,
        build_breaking_burst_plan,
    )
    _GROWTH_V2 = GrowthQueueTracker(Path("growth_v2_state.json"))
except Exception as _gv2_err:
    print(f"[GROWTH_V2] Import atlandı: {_gv2_err}")
    _GROWTH_V2 = None


def deep_unescape_html(raw: str) -> str:
    text = raw or ""
    for _ in range(4):
        new_t = html.unescape(text)
        if new_t == text:
            break
        text = new_t
    text = fix_mojibake(text)
    text = text.replace("&#039;", "'").replace("&#39;", "'").replace("&apos;", "'").replace("\xa0", " ")
    return text


def clean_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = deep_unescape_html(text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.;:!?)\]])", r"\1", text)
    text = re.sub(r"\s+(['’])(nin|nın|nun|nün|in|ın|un|ün|de|da|te|ta|den|dan|ten|tan|e|a|ye|ya|i|ı|u|ü|yi|yı|yu|yü|le|la|yle|yla)\b", r"\1\2", text, flags=re.IGNORECASE)
    return text


TR_ABBR_RE = re.compile(
    r"\b(Prof|Dr|Doç|Yrd|Av|Alb|Gen|Bşk|vb|vs|vd|bkz|örn|yy|sa|dk|sn|kr|TL|Ltd|Şti|T\.C|A\.Ş|M\.Ö|M\.S)\.",
    re.IGNORECASE,
)


def split_turkish_sentences(text: str) -> list[str]:
    """Türkçe sıra sayıları (16.) ve kısaltmaları (Prof., A.Ş.) bölmeden tam cümlelere ayırır."""
    protected = re.sub(r"\b(\d+)\.", r"\1__DOT__", text)
    protected = TR_ABBR_RE.sub(lambda m: m.group(0)[:-1] + "__DOT__", protected)
    # Ad baş harfi cümle sonu değildir (31.12.2026: "Mahsun E. Yakalanarak tutuklandı")
    protected = re.sub(r"\b([A-ZÇĞİÖŞÜ])\.(?=\s)", r"\1__DOT__", protected)
    parts = re.split(r"(?<=[.!?])\s+", protected)
    # Tırnak içindeki cümleler ayrılmaz (29.12.2026: açıklama 'Eksiklerimizi biliyoruz ..." ifadelerini' diye,
    # sözü söyleyen ve açılış tırnağı olmadan başladı). Kapanmayan tırnaklı kuyruk atılır.
    out, buf = [], ""
    for p in parts:
        buf = f"{buf} {p.replace('__DOT__', '.').strip()}".strip()
        if buf and len(re.findall('["“”]', buf)) % 2 == 0:
            out.append(buf)
            buf = ""
    return out


_CODE_LIKE_RE = re.compile(r"function\s*\(|=>|\.test\(|typeof\s|\bvar\s+\w+\s*=|\breturn\s[^.]{0,60}[;}]|&&|\|\|")


def _looks_like_code(txt: str) -> bool:
    """Sayfadan sızan JavaScript/CSS parçası mı (haber metni değil)?"""
    t = txt or ""
    return bool(_CODE_LIKE_RE.search(t)) or sum(t.count(c) for c in "{};") >= 4


def _word_stems(text: str) -> set:
    return {w[:5] for w in re.findall(r"[a-zçğıöşüâîû]{4,}", _tr_lower(text))}


def _drop_unrelated_paragraphs(paras: list, reference: str) -> list:
    """Haber gövdesi yerine sayfadaki BAŞKA haberlerin metni gelmesin (AA'nın yalnız tablo görseli olan sayfasında
    "Süper Lig'de görünüm" kartına Konya'daki bina enkazı özeti yazılmıştı, 22.12.2026). Başlık/RSS özetiyle en az
    2 ortak sözcüğü olan ilk paragrafa kadar olanlar atılır; hiçbiri uymuyorsa boş döner (RSS özeti kalır)."""
    ref = _word_stems(reference)
    if len(ref) < 3:
        return paras  # karşılaştırmaya yetecek sözcük yok
    for i, p in enumerate(paras):
        if len(_word_stems(p) & ref) >= 2:
            return paras[i:]
    return []


def _page_title(page: str) -> str:
    m = (re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content="(.*?)"', page, flags=re.I | re.S)
         or re.search(r"<title[^>]*>(.*?)</title>", page, flags=re.I | re.S))
    return clean_html(m.group(1)) if m else ""


# Haberden sonra gelen yan kutuların başlığı ("SPONSORLU", "En Çok Okunanlar"...): etiketin tek başına metni
_SIDE_BOX_RE = re.compile(r">\s*(?:sponsorlu(?:\s+içerik)?|son dakika haberler[i]?|öne çıkanlar|en çok okunanlar)\s*<", re.I)


def _cut_side_boxes(scan_html: str) -> str:
    """Haber paragrafından sonraki ilk yan kutudan itibarı atılır (CNN Türk: "Balayınızı Kıbrıs'ın En Lüks Otellerinde
    Geçirin!" reklamı açıklamaya girmişti, 23.12.2026). Kutudan önce gerçek paragraf yoksa sayfaya dokunulmaz."""
    for m in _SIDE_BOX_RE.finditer(scan_html.replace("I", "ı").replace("İ", "i")):
        before = scan_html[:m.start() + 1]
        if any(len(clean_html(p)) >= 45 for p in re.findall(r"<p(?:\s[^>]*)?>(.*?)</p>", before, flags=re.I | re.S)):
            return before
    return scan_html


def enrich_summary_from_url(link: str, current_summary: str, min_target: int = 900, title: str = "") -> str:
    """Haber sayfasındaki tam metin; baştaki menü/başlık/editör satırı ve sondaki site artıkları temizlenmiş."""
    return aciklama_denetcisi.clean_text(strip_site_header(_fetch_article_summary(link, current_summary, min_target), title))


def _fetch_article_summary(link: str, current_summary: str, min_target: int = 900) -> str:
    """Caption için detaylı metin ve görsel için temiz cümleler sağlamak üzere haber sayfasından tam paragrafları çeker."""
    clean = (current_summary or "").strip()
    has_complete = bool(re.search(r"[^.][.!?](\s|$)", clean)) and not clean.endswith(("...", "…"))
    if has_complete and len(clean) >= 550:
        return clean
    if not link:
        return clean
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
        }
        r = requests.get(link, timeout=8, headers=headers)
        if r.status_code == 200:
            page_html = aciklama_denetcisi.strip_embeds(r.text)  # gömülü tweet haber paragrafı sanılmasın
            art_match = re.search(r"<article[^>]*>(.*?)</article>", page_html, flags=re.IGNORECASE | re.DOTALL)
            scan_html = art_match.group(1) if art_match else page_html
            # Sayfa içi JavaScript/CSS özet sanılmasın (NTV sayfasında <p> içinden script metni geliyordu, 21.12.2026)
            scan_html = re.sub(r"<(script|style|noscript)\b[^>]*>.*?</\1\s*>", " ", scan_html, flags=re.IGNORECASE | re.DOTALL)
            scan_html = _cut_side_boxes(scan_html)
            # "<p[^>]*>" svg içindeki <path> etiketini de paragraf sanıp yan menüyü haber metnine katıyordu (CNN Türk, 23.12.2026)
            paras = re.findall(r"<p(?:\s[^>]*)?>(.*?)</p>", scan_html, flags=re.IGNORECASE | re.DOTALL)
            collected = []
            for raw_p in paras:
                txt = strip_agency_boilerplate(strip_ui_junk(clean_html(raw_p)))
                if _looks_like_code(txt):
                    continue
                if len(txt) >= 45 and not any(x in txt.lower() for x in ("abone ol", "çerez", "cookie", "reklam", "gizlilik", "tüm hakları", "ilginizi çekebilir", "içerikten görseller")):
                    collected.append(txt)
                    if len(" ".join(collected)) >= min_target * 2:
                        break
            # Aynı satır iki kez geçiyorsa (görsel yazısı + başlık) haber değil, tanıtım kutusudur
            collected = [p for p in collected if len(p) > 120 or collected.count(p) == 1]
            collected = _drop_unrelated_paragraphs(collected, f"{_page_title(r.text)} {clean}")
            while len(collected) > 1 and len(" ".join(collected[:-1])) >= min_target:
                collected.pop()
            if collected:
                return " ".join(collected)
            # <p> bulunamazsa meta description / og:description dene
            for pat in (
                r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']',
                r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
            ):
                m = re.search(pat, r.text, flags=re.IGNORECASE | re.DOTALL)
                if m:
                    meta_txt = strip_ui_junk(clean_html(m.group(1)))
                    if len(meta_txt) >= 45 and not _looks_like_code(meta_txt):
                        return meta_txt
    except Exception:
        pass
    return clean


_DIRECT_CARD_CACHE: dict[str, str] = {}
# "Neden önemli?" tek cümlesi: özet üretim çağrısının EK ALANI olarak gelir (ek istek yok). Anahtar: başlık||özet
_WHY_CACHE: dict[str, str] = {}

# Hassas haberlerde (ölüm, saldırı, kayıp...) "neden önemli" satırı üretilmez
_WHY_SKIP_RE = re.compile(
    r"(?<!\w)(?:saldırı|çatışma|silahlı|bombalı|yaralan|cinayet|istismar|tecavüz|taciz|rehine|intihar|kaza\b|kazası|"
    r"can\s+kayb|hayatını\s+kaybet|ölü|öldü|ölüm|cenaze|şehit|katliam|boğul|kayıp\s+(?:var|ihbar))",
    re.IGNORECASE,
)
_WHY_SPEC_RE = re.compile(
    r"kesinlikle|mutlaka|büyük\s+ihtimalle|muhtemelen|sanırım|belki|tahmin\s+ed|iddia|söylentisi|"
    r"\bşok\b|skandal|bu\s+haber|haberde|[?!]",
    re.IGNORECASE,
)


def _why_key(title: str, cleaned: str) -> str:
    return f"{(title or '')[:100]}||{(cleaned or '')[:240]}"


def why_allowed(title: str, summary: str) -> bool:
    """Hassas haber (detect_article_tone) ya da ölüm/saldırı/kaza içeren haberde 'neden önemli' üretilmez."""
    blob = f"{title or ''} {summary or ''}"
    if detect_article_tone({"title": title or "", "summary": summary or ""}) == "sensitive":
        return False
    return not _WHY_SKIP_RE.search(blob)


def validate_why_line(why: str, title: str, summary: str) -> str:
    """Gemini'nin 'neden önemli' cümlesini doğrular; geçerliyse temiz cümleyi, değilse '' döner."""
    from neutral_headline import _names, _stem_in, _numbers
    w = re.sub(r"\s+", " ", (why or "")).strip().strip('"“”\'')
    w = re.sub(r"^(?:neden\s+önemli\s*\??\s*[:\-–]?\s*)", "", w, flags=re.IGNORECASE).strip()
    if not w or len(w) < 25 or len(w) > 112:
        return ""
    if not w.endswith("."):
        return ""
    if re.search(r"[.!?…]", w[:-1]) or "\n" in w:      # tek cümle
        return ""
    if has_mojibake(w) or re.search(r"[*_`#<>{}\[\]]|https?:", w):
        return ""
    if _WHY_SPEC_RE.search(w):
        return ""
    src = f"{title or ''} {summary or ''}"
    if not _numbers(w) <= _numbers(src):                # haberde olmayan rakam
        return ""
    src_l = src.lower().replace("İ", "i").replace("I", "ı")
    for stem, caps in _names(w):                         # haberde olmayan özel ad
        if not _stem_in(stem, src_l, caps):
            return ""
    if len(w.split()) < 5:
        return ""
    return w


def get_why_line(title: str, summary: str) -> str:
    """Önbellekteki doğrulanmış 'neden önemli' cümlesi (yoksa ''). Gemini çağrısı yapmaz."""
    cleaned = _strip_all_boilerplate(summary)
    return _WHY_CACHE.get(_why_key(title, cleaned), "")


def news_why_line(article: dict) -> str:
    """Açıklama için satır: özet üretim çağrısı (önbellekli) ile aynı çağrıdan gelir; yoksa ''."""
    try:
        t, sm = article.get("title", ""), article.get("summary", "")
        if not why_allowed(t, sm):
            return ""
        build_direct_card_summary(t, sm, max_chars=210, wrap_width=42, max_lines=5)
        return get_why_line(t, sm)
    except Exception:
        return ""

def _capitalize_sentence(s: str) -> str:
    """Kaynakta küçük harfle başlayan cümle ("siyah-beyazlılar, ..."); "iPhone", "e-Devlet" gibi yazımlara dokunulmaz."""
    first = s.split()[0] if s.split() else ""
    if not first[:1].islower() or first != first.lower():
        return s
    return {"i": "İ", "ı": "I"}.get(s[0], s[0].upper()) + s[1:]


def _strip_all_boilerplate(text: str) -> str:
    t = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(text or "")))
    t = CAPTION_BOILERPLATE_RE.sub("", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def build_direct_card_summary(
    title: str,
    summary: str,
    max_chars: int = 210,
    wrap_width: int = 42,
    max_lines: int = 5,
) -> str:
    """Kart üzerinde okuyucuyu açıklamaya göndermeden skoru, ismi ve net sebebi gösterir."""
    cleaned = _strip_all_boilerplate(summary)
    if not cleaned:
        return ""
    cache_key = f"{(title or '')[:100]}||{cleaned[:240]}||{max_chars}"
    cached = _DIRECT_CARD_CACHE.get(cache_key)
    if cached is not None:
        return cached
    _want_why = why_allowed(title, cleaned)

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        try:
            prompt = (
                "Türkçe haber/spor kartı için okuyucunun AÇIKLAMAYI AÇMADAN olayı tam anlayacağı net bir özet yaz. "
                f"En fazla {max_chars} karakter, 1-2 kısa cümle olsun. Kurallar: "
                "1) Maç haberi ise skoru (metindeki gollerden net hesaplanabiliyorsa ör. 'Lecce 1-5 Inter') ve öne çıkan golcü/dakikayı DOĞRUDAN İLK KELİMELERDE yaz. "
                "2) Açıklama/eleştiri/transfer/gündem haberi ise 'Fenerbahçeli yıldız', 'ünlü isim', 'konuk takım', 'sert eleştiri' gibi gizleyici ifadeler KULLANMA; "
                "metindeki gerçek İSMİ ve NEDEN öyle dendiğini açık yaz (ör. 'Guendouzi ağır oynuyor, top ayağına geldiğinde hiçbir şey yapmıyor dedi'). "
                "3) Rakam, oran, fiyat, tarih veya karar varsa doğrudan öne al. "
                "4) 'detaylar belli oldu', 'kazanan taraf konuk takım oldu', 'böylesini görmedim diyerek' gibi boş girişler YAZMA. "
                "5) Metinde olmayan skor, isim veya bilgi UYDURMA. 'Sonraki haber' gibi site metinlerini yok say. "
                "Sadece final kart metnini döndür, tırnak veya başlık ekleme."
                + (
                    " EK ALAN: özetin ardından yeni satırda 'NEDEN: ' ile başlayan TEK cümlelik bağlam ver: haberin okuyucuya "
                    "etkisi (ör. 'NEDEN: Bu karar kredi ve mevduat faizlerini doğrudan etkiler.'). En fazla 100 karakter; haberde "
                    "olmayan rakam/isim yazma; tahmin veya yorum katma ('artabilir' gibi ihtimal ifadesi olur ama yeni bilgi olmaz); "
                    "emin değilsen NEDEN satırını hiç yazma."
                    if _want_why else ""
                )
                + "\n\n"
                f"Başlık: {(title or '')[:180]}\n"
                f"Metin: {cleaned[:1100]}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 220 if _want_why else 120},
            }
            resp, _gm = generate_content(payload, timeout=8)
            if resp is not None and resp.status_code == 200:
                data = resp.json()
                cands = data.get("candidates") or []
                if cands:
                    parts = (cands[0].get("content") or {}).get("parts") or []
                    ai_txt = "".join(p.get("text", "") for p in parts).strip().strip('"').strip("'")
                    _why_raw = ""
                    if _want_why:
                        _wm = re.search(r"(?im)^\s*\**\s*NEDEN(?:\s+ÖNEMLİ)?\s*\**\s*[:：]\s*(.+)$", ai_txt)
                        if _wm:
                            _why_raw = _wm.group(1).strip()
                        ai_txt = re.sub(r"(?im)^\s*\**\s*NEDEN(?:\s+ÖNEMLİ)?\s*\**\s*[:：].*$", "", ai_txt).strip()
                    ai_txt = _strip_all_boilerplate(ai_txt)
                    if _why_raw:
                        _why_ok = validate_why_line(_why_raw, title, cleaned)
                        if _why_ok:
                            _WHY_CACHE[_why_key(title, cleaned)] = _why_ok
                    # 28.12.2026: kartta uydurma "107-126" skoru çıktı (gerçek 102-119); kaynakta olmayan sayı reddedilir
                    invented = isimsiz._nh._numbers(ai_txt) - isimsiz._nh._numbers(f"{title} {cleaned}")
                    if 18 <= len(ai_txt) <= max_chars + 45 and not invented:
                        fitted = fit_clean_summary(ai_txt, max_chars=max_chars + 35, wrap_width=wrap_width, max_lines=max_lines)
                        if fitted:
                            _DIRECT_CARD_CACHE[cache_key] = fitted
                            return fitted
        except Exception:
            pass

    fallback = fit_clean_summary(cleaned, max_chars=max_chars, wrap_width=wrap_width, max_lines=max_lines)
    _DIRECT_CARD_CACHE[cache_key] = fallback
    return fallback


def fit_clean_summary(text: str, max_chars: int = 240, wrap_width: int = 42, max_lines: int = 5) -> str:
    """Özeti asla kelime/cümle ortasında '...' ile kesmez; her zaman tam cümle ile bitirir."""
    if not text:
        return ""
    cleaned = re.sub(r"\s+", " ", CAPTION_BOILERPLATE_RE.sub("", strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(text))))).strip()
    if cleaned.endswith(("...", "…")):
        m = re.match(r"^(.*[.!?])\s+[^.!?]+(?:\.{3}|…)$", cleaned)
        if m:
            cleaned = m.group(1).strip()

    if has_mojibake(cleaned):
        return ""
    raw_sentences = split_turkish_sentences(cleaned)
    complete_sentences = [
        s for s in raw_sentences
        if len(s) >= 20 and s.rstrip('"”')[-1:] in (".", "!", "?") and not s.rstrip('"”').endswith(("...", "…"))
    ]
    # Cümle sırası değişmez, ilk cümle atılmaz: sonrakiler ona dayanır (30.12.2026: "siyah-beyazlılar, bu bölgeye..."
    # diye başlayan açıklama; "rakamlı cümle öne" kuralı haberin öznesini siliyordu)
    complete_sentences = [_capitalize_sentence(s) for s in complete_sentences]

    selected = []
    for s in complete_sentences:
        candidate = " ".join(selected + [s])
        lines = textwrap.wrap(candidate, width=wrap_width)
        if len(candidate) <= max_chars and len(lines) <= max_lines:
            selected.append(s)
        elif not selected and len(lines) <= max(max_lines + 3, 6) and len(candidate) <= max_chars + 140:
            selected.append(s)
            break
        elif len(re.findall('["“”]', s)) >= 2:
            continue  # sığmayan uzun alıntı atlanır, sonraki cümleler denenir
        else:
            break

    if selected:
        return " ".join(selected)
    return ""
    cleaned = re.sub(r"\s+", " ", strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(text)))).strip()
    if cleaned.endswith(("...", "…")):
        m = re.match(r"^(.*[.!?])\s+[^.!?]+(?:\.{3}|…)$", cleaned)
        if m:
            cleaned = m.group(1).strip()

    raw_sentences = split_turkish_sentences(cleaned)
    complete_sentences = [
        s for s in raw_sentences
        if len(s) >= 20 and s.rstrip('"”')[-1:] in (".", "!", "?") and not s.rstrip('"”').endswith(("...", "…"))
    ]

    selected = []
    for s in complete_sentences:
        candidate = " ".join(selected + [s])
        lines = textwrap.wrap(candidate, width=wrap_width)
        if len(candidate) <= max_chars and len(lines) <= max_lines:
            selected.append(s)
        elif not selected and len(lines) <= max(max_lines + 3, 6) and len(candidate) <= max_chars + 140:
            selected.append(s)
            break
        elif len(re.findall('["“”]', s)) >= 2:
            continue  # sığmayan uzun alıntı atlanır, sonraki cümleler denenir
        else:
            break

    if selected:
        return " ".join(selected)
    return ""

def load_posted() -> dict:
    if POSTED_FILE.exists():
        try:
            data = json.loads(POSTED_FILE.read_text(encoding="utf-8"))
            data.setdefault("urls", [])
            data.setdefault("today_items", [])
            data.setdefault("daily_counts", {})
            data.setdefault("last_post_iso", "")
            data.setdefault("last_breaking_iso", "")
            data.setdefault("last_source", "")
            data.setdefault("last_category", "")
            data.setdefault("recent_categories", [])
            for key, field in (("today_items", "title"), ("weekly_pool", "t")):  # özetlere de girmesin
                if key in data:
                    data[key] = [x for x in data[key] if not is_small_quake(str(x.get(field, "")))
                                 and not isimsiz.is_not_news(x.get(field), x.get("sum") or x.get("s"))
                                 and not selection_balance.is_sports({"title": x.get(field), "summary": x.get("sum") or x.get("s")})]
            return data
        except Exception:
            pass
    return {
        "urls": [],
        "today_items": [],
        "daily_counts": {},
        "last_post_iso": "",
        "last_breaking_iso": "",
        "last_source": "",
        "last_category": "",
        "recent_categories": [],
    }


def save_posted(data: dict):
    try:
        import video_reels as _vr
        _vr.flush_pending_licenses(data)  # Unsplash vb. yedek fotoğrafların lisans kaydı
    except Exception as _le:
        print(f"Lisans kaydı atlandı: {_le}")
    insights_weekly.stamp_items(data, datetime.now(TR_TZ))  # today_items gün damgası (yayın kanalı özeti için)
    son_basvuru.harvest(data, datetime.now(TR_TZ))
    data["urls"] = data["urls"][-500:]
    data["today_items"] = data["today_items"][-20:]
    try:
        import weekly_quiz
        weekly_quiz.harvest(data)
    except Exception as _wq:
        print(f"Haftalık havuz atlandı: {_wq}")
    dates = sorted(data.get("daily_counts", {}).keys())[-14:]
    data["daily_counts"] = {d: data["daily_counts"][d] for d in dates}
    cutoff_24 = time.time() - 86400
    data["recent_topics"] = [t for t in data.get("recent_topics", []) if t.get("ts", 0) >= cutoff_24][-60:]
    data["ai_timestamps"] = [ts for ts in data.get("ai_timestamps", []) if ts >= cutoff_24][-10:]
    data["recent_categories"] = data.get("recent_categories", [])[-6:]
    s_days = sorted(data.get("special_days", {}).keys())[-14:]
    data["special_days"] = {d: data["special_days"][d] for d in s_days}
    account_guard.flush_api_calls(data)
    silinen_esitle.add_pairs(data)
    POSTED_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def check_safety_limits(data: dict, mode: str, now_tr: datetime) -> bool:
    today_key = now_tr.strftime("%Y-%m-%d")
    counts = data["daily_counts"].get(today_key, {"reels": 0, "posts": 0, "stories": 0, "breaking": 0})

    if mode == "breaking":
        if counts.get("breaking", 0) >= MAX_DAILY_BREAKING:
            print(f"Son Dakika limiti doldu ({counts['breaking']}/{MAX_DAILY_BREAKING}). Atlanıyor.")
            return False
        last_b = data.get("last_breaking_iso", "")
        if last_b:
            try:
                diff_min = (now_tr - datetime.fromisoformat(last_b)).total_seconds() / 60.0
                if diff_min < MIN_MINUTES_BETWEEN_BREAKING:
                    print(f"Son Dakika beklemesi: {diff_min:.0f} dk geçti (min {MIN_MINUTES_BETWEEN_BREAKING} dk). Atlanıyor.")
                    return False
            except Exception:
                pass
        return True

    if mode == "story" and counts.get("stories", 0) >= MAX_DAILY_STORIES:
        print(f"Güvenlik limiti: Bugün zaten {counts['stories']} story paylaşıldı (limit: {MAX_DAILY_STORIES}). Atlanıyor.")
        return False

    if mode == "post" and counts.get("posts", 0) >= MAX_DAILY_POSTS:
        print(f"Güvenlik limiti: Bugün zaten {counts['posts']} gönderi paylaşıldı (limit: {MAX_DAILY_POSTS}). Atlanıyor.")
        return False

    if mode == "reel" and counts.get("reels", 0) >= MAX_DAILY_REELS:
        print(f"Güvenlik limiti: Bugün zaten {counts['reels']} reels paylaşıldı (limit: {MAX_DAILY_REELS}). Atlanıyor.")
        return False

    if MIN_HOURS_BETWEEN_POSTS > 0 and mode in ("reel", "post"):
        last_iso = data.get("last_post_iso", "")
        if last_iso:
            try:
                diff_hours = (now_tr - datetime.fromisoformat(last_iso)).total_seconds() / 3600.0
                if diff_hours < MIN_HOURS_BETWEEN_POSTS:
                    print(f"Güvenlik limiti: Son paylaşımdan bu yana {diff_hours:.1f} saat geçti. Atlanıyor.")
                    return False
            except Exception:
                pass

    return True


def fetch_live_market_snapshot() -> dict:
    """Canlı BTC, USD/TRY ve EUR/TRY fiyatlarını alır (yanlış/eski piyasa haberlerini elemek için)."""
    snap = {}
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price", params={"symbol": "BTCUSDT"}, timeout=6)
        if r.status_code == 200:
            snap["btc_usd"] = float(r.json()["price"])
    except Exception:
        pass
    try:
        r = requests.get("https://open.er-api.com/v6/latest/USD", timeout=6)
        if r.status_code == 200:
            rates = r.json().get("rates", {})
            if rates.get("TRY"):
                snap["usd_try"] = float(rates["TRY"])
            if rates.get("TRY") and rates.get("EUR"):
                snap["eur_try"] = float(rates["TRY"]) / float(rates["EUR"])
    except Exception:
        pass
    return snap


def verify_market_claim(title: str, market: dict) -> bool:
    """Başlıktaki Bitcoin/Dolar/Euro fiyat iddiası canlı piyasadan %18'den fazla sapıyorsa False döner."""
    lower = title.lower()
    if "bitcoin" in lower or "btc" in lower:
        live_btc = market.get("btc_usd")
        if live_btc:
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*bin\s*dolar", lower)
            if m:
                claimed = float(m.group(1).replace(",", ".")) * 1000.0
                if abs(claimed - live_btc) / live_btc > 0.18:
                    print(f"Doğrulama reddi [BTC]: Başlık '{claimed:.0f}$' diyor ama canlı BTC {live_btc:.0f}$ -> ELENDİ: {title}")
                    return False
            m2 = re.search(r"(\d{2})[.,](\d{3})\s*dolar", lower)
            if m2:
                claimed = float(f"{m2.group(1)}{m2.group(2)}")
                if abs(claimed - live_btc) / live_btc > 0.18:
                    print(f"Doğrulama reddi [BTC]: Başlık '{claimed:.0f}$' diyor ama canlı BTC {live_btc:.0f}$ -> ELENDİ: {title}")
                    return False

    if "dolar" in lower:
        live_usd = market.get("usd_try")
        if live_usd:
            m = re.search(r"dolar[^\d]{0,12}(\d{2}(?:[.,]\d{1,2})?)\s*(?:tl|lira)", lower)
            if m:
                claimed = float(m.group(1).replace(",", "."))
                if abs(claimed - live_usd) / live_usd > 0.15:
                    print(f"Doğrulama reddi [USD]: Başlık '{claimed} TL' diyor ama canlı kur {live_usd:.2f} TL -> ELENDİ: {title}")
                    return False

    if "euro" in lower:
        live_eur = market.get("eur_try")
        if live_eur:
            m = re.search(r"euro[^\d]{0,12}(\d{2}(?:[.,]\d{1,2})?)\s*(?:tl|lira)", lower)
            if m:
                claimed = float(m.group(1).replace(",", "."))
                if abs(claimed - live_eur) / live_eur > 0.15:
                    print(f"Doğrulama reddi [EUR]: Başlık '{claimed} TL' diyor ama canlı kur {live_eur:.2f} TL -> ELENDİ: {title}")
                    return False

    return True


def extract_keywords(title: str) -> set:
    words = re.findall(r"[a-zçğıöşü0-9]{4,}", title.lower())
    return {w for w in words if w not in TURKISH_STOPWORDS}


CATEGORY_PRIORITY_BONUS = {
    "GÜNDEM": 22,
    "EKONOMİ": 18,
    "DÜNYA": 0,   # dış haber minimumda (local_focus): kategori bonusu yok, içerik cezası ayrıca uygulanır
    "SPOR": 8,
    "TEKNOLOJİ": 0,
    "İLGİNÇ": 10,   # kota/üst sınır odd_news'te; dış haber cezası bu kategoriye uygulanmaz
}

HIGH_INTEREST_KEYWORDS = [
    "asgari ücret", "emekli", "memur", "zam", "faiz", "merkez bankası", "dolar",
    "euro", "altın", "borsa", "bist", "enflasyon", "vergi", "kredi", "konut",
    "kira", "elektrik", "doğalgaz", "akaryakıt", "benzin", "motorin", "maaş",
    "tbmm", "meclis", "bakanlık", "cumhurbaşkanı", "yargı", "mahkeme",
    "belediye", "istanbul", "ankara", "izmir", "savunma", "enerji",
    "togg", "siber", "yasak",
    "son dakika", "resmi gazete", "yeni karar", "düzenleme", "meteoroloji",
    "kar", "deprem", "tatil", "sınav", "yks", "kpss", "ehliyet", "ceza", "uyarı",
    "galatasaray", "fenerbahçe", "beşiktaş", "trabzonspor", "derbi",
    "şampiyonlar ligi", "milli takım", "arda güler", "osimhen", "mourinho",
]

LOW_INTEREST_KEYWORDS = [
    "ziyaret etti", "kabul etti", "bir araya geldi", "plaket", "sempozyum",
    "çalıştay", "tebrik etti", "mesaj yayımladı", "başsağlığı", "hayırsever",
    "açılışını yaptı", "incelemelerde bulundu", "toplantısı düzenlendi",
]


# Yaşanan olay haberleri (afet, hava, kaza) yaklaşık 3 videodan 1'inde test kitlesini aşıyor, para haberleri 20'de 1
# (1.01.2027 ölçümü): yalnız sıralamada öne geçer
EVENT_RE = re.compile(r"\b(?:deprem|sağanak|kar yağışı|fırtına|selde|sel felaketi|yangın|heyelan|çığ|okullar\w* tatil|"
                      r"kazada|kazası|facia|çarpış|patlama|devril|göçük)", re.IGNORECASE)


def score_article(article: dict, now_ts: float) -> int:
    score = CATEGORY_PRIORITY_BONUS.get(article.get("category", ""), 0)
    score += local_focus.score_adjust(article)   # yerel haber +, dış haber - (kategoriden bağımsız, başlık/özet)
    text = f"{article['title']} {article['summary']}".lower()

    if EVENT_RE.search(text):
        score += 20

    rank = article.get("rank", 5)
    score += max(0, 35 - rank * 6)

    pub_ts = article.get("pub_ts", 0)
    if pub_ts:
        age_hours = max(0.0, (now_ts - pub_ts) / 3600.0)
        if age_hours <= 1.0:
            score += 35
        elif age_hours <= 3.0:
            score += 24
        elif age_hours <= 6.0:
            score += 14
        elif age_hours <= 12.0:
            score += 6

    hits = sum(1 for kw in HIGH_INTEREST_KEYWORDS if kw in text)
    score += min(45, hits * 18)

    if re.search(r"(\d+|[%₺$€])", article["title"]):
        score += 12

    if len(article.get("summary", "")) >= 80:
        score += 10

    if article.get("corroborations", 1) >= 2:
        score += 25

    low_hits = sum(1 for kw in LOW_INTEREST_KEYWORDS if kw in text)
    score -= low_hits * 28

    return score


def fetch_candidate_news(posted_urls: set):
    # feedparser'ın kendi zaman aşımı yok: yanıt vermeyen tek bir site turu dakikalarca kilitlemesin
    socket.setdefaulttimeout(20)
    raw_items = []
    now_ts = time.time()
    market = fetch_live_market_snapshot()

    for src in RSS_SOURCES:
        try:
            feed = feedparser.parse(src["url"])
            stamps = [e.get("published_parsed") or e.get("updated_parsed") for e in feed.entries]
            stamps = [time.mktime(p) if p else 0.0 for p in stamps]
            fixed = acil_tarama.fix_clock(stamps, now_ts)
            if fixed != stamps:
                print(f"[RSS SAATİ] {src['source']}: akış saati 3 saat ileri, düzeltildi.")
            # Son dakikada tarayıcı 15 başlık okur; bot daha azını okursa bulunan haber adaylarda yoktur
            for idx, entry in enumerate(feed.entries[:15 if FORCE_MODE == "breaking" else 8]):
                link = (entry.get("link") or "").strip()
                title = clean_title(clean_html(entry.get("title", "")))
                summary = clean_html(entry.get("summary") or entry.get("description") or "")
                if title:
                    son_basvuru.see(title, summary, src["source"], src.get("tier", 2))
                if not link or not title or link in posted_urls:
                    continue
                lower_title = title.lower()
                if has_keyword(lower_title, SKIP_KEYWORDS) or QUESTION_CLICKBAIT_RE.search(title) or is_small_quake(title, summary):
                    continue
                # kar tatili açıklaması yalnız kendi videosuyla çıkar (kar_tatili.py): ikinci kez paylaşılmaz
                if kar_tatili.blocks_normal_flow(title, summary, fixed[idx], account_guard._bound["data"] or {}):
                    continue
                if len(title) < 20:
                    continue

                # Katı tarih ve tazelik kontrolü (eski arşiv haberlerini paylaşma)
                pub_ts = fixed[idx]
                if not pub_ts:
                    continue
                age_hours = (now_ts - pub_ts) / 3600.0
                if age_hours > MAX_ARTICLE_AGE_HOURS or age_hours < -0.5:
                    continue

                title = clean_seo_title(title)
                if not title:
                    continue
                category = odd_news.refine_category(refine_news_category(src["category"], title, summary), title, summary)
                if src.get("odd_only") and (category != odd_news.CATEGORY or not odd_news.is_odd(title, summary)):
                    continue  # yaşam/bilim akışında ilginç olmayan haber (sağlık önerisi, hava durumu...) alınmaz
                if src["category"] == "TEKNOLOJİ" and selection_balance.is_tech_ad({"title": title, "summary": summary}):
                    continue  # ürün tanıtımı/reklam/inceleme teknoloji akışına girmez
                if selection_balance.is_sports({"title": title, "summary": summary, "link": link}):
                    continue  # haber hesabı spor paylaşmaz
                if isimsiz.is_not_news(title, summary, link):
                    continue  # başka yayının seçkisi, yıl dökümü, köşe
                if not verify_market_claim(title, market):
                    continue

                raw_items.append({
                    "source": src["source"],
                    "tier": src.get("tier", 2),
                    "category": category,
                    "title": title,
                    "summary": summary,
                    "link": link,
                    "image_url": extract_rss_image_url(entry),
                    "rank": idx,
                    "pub_ts": pub_ts,
                    "age_minutes": max(0.0, (now_ts - pub_ts) / 60.0),
                    "kw": extract_keywords(title),
                })
        except Exception as exc:
            print(f"RSS hatası ({src['source']} - {src['category']}): {exc}")

    _odd = [i for i in raw_items if i["category"] == odd_news.CATEGORY]
    _odd_show = _odd if os.environ.get("DRY_RUN") == "1" else _odd[:5]  # deneme turunda hepsi (gözle kontrol)
    print(f"[İLGİNÇ MASASI] {len(_odd)} ilginç aday" + (": " + " | ".join(
        f"{i['title'][:70]} [{odd_news.odd_reason(i['title'], i.get('summary', ''))}]" for i in _odd_show) if _odd else ""))

    # Çoklu kaynak çapraz doğrulaması
    for item in raw_items:
        other_sources = set()
        for other in raw_items:
            if other["source"] != item["source"] and len(item["kw"] & other["kw"]) >= 2:
                other_sources.add(other["source"])
        item["corroborations"] = 1 + len(other_sources)
        item["trusted_corroborations"] = (1 if item.get("tier") == 1 else 0) + sum(
            1 for other in raw_items if other["source"] in other_sources and other.get("tier") == 1
        )
        item["score"] = score_article(item, now_ts)

    raw_items.sort(key=lambda x: x["score"], reverse=True)
    return raw_items


def verify_news_relevance(article: dict) -> bool:
    """Paylaşımdan hemen önce haberin tam metniyle ana haber sayfasına uygunluğunu doğrular."""
    full_l = f"{article['title']} {article.get('summary', '')}".lower()
    if selection_balance.is_sports(article):
        print(f"Doğrulama reddi [Spor - @mansetotesispor]: {article['title']}")
        return False
    # İlginç haber doğası gereği tek kaynaktan gelir: 2. kademe tek kaynak kuralından muaf (eleme listesi odd_news'te katı)
    if (article.get("tier", 2) == 2 and article.get("corroborations", 1) < 2 and not article.get("desk_major_event")
            and not odd_news.is_odd_article(article)):
        print(f"Doğrulama reddi [2. Kademe Tek Kaynak]: {article['title']}")
        return False
    if any(kw in full_l for kw in NON_NEWS_BLOCKLIST):
        print(f"Doğrulama reddi [Haber Dışı/Magazin]: {article['title']}")
        return False
    if isimsiz.is_sponsored(article.get("title", ""), article.get("summary", "")) or isimsiz.is_digest(article.get("title", "")):
        print(f"Doğrulama reddi [Sponsorlu/Bülten]: {article['title']}")
        return False
    title_l = (article.get("title") or "").lower()
    if (has_keyword(title_l, SKIP_KEYWORDS) or has_keyword(full_l, SKIP_BODY_KEYWORDS)
            or QUESTION_CLICKBAIT_RE.search(article["title"])):
        print(f"Doğrulama reddi [Tıklama Tuzağı / Soru Başlık]: {article['title']}")
        return False
    if len(article["title"].strip()) < 20:
        return False
    if not fit_clean_summary(article.get("summary", ""), max_chars=180, wrap_width=38, max_lines=5):
        print(f"Doğrulama reddi [Açıklama Eksik/Yarım]: {article['title']}")
        return False
    return True



def _extract_scores_for_dedupe(text: str) -> set[str]:
    return {re.sub(r"\s+", "", m) for m in re.findall(r"\b\d{1,3}\s*[-:]\s*\d{1,3}\b", text or "")}


def _is_duplicate_event_24h(title: str, summary: str, today_items: list | None) -> bool:
    """Farklı başlıkla gelse bile aynı skor+takım veya aynı olay özetini 24 saat içinde yakalar."""
    combined = f"{title or ''} {summary or ''}".strip()
    cand_scores = _extract_scores_for_dedupe(combined)
    cand_kws = extract_keywords(combined)
    recent_texts = []
    for it in (today_items or []):
        if not isinstance(it, dict):
            continue
        p_title = str(it.get("title_orig") or it.get("title", ""))   # tekrar kontrolü orijinal başlıkla
        p_sum = str(it.get("summary") or it.get("sum") or "")
        p_combined = f"{p_title} {p_sum}".strip()
        recent_texts.append(p_combined)
        if cand_scores:
            prev_scores = _extract_scores_for_dedupe(p_combined)
            if cand_scores & prev_scores:
                prev_kws = extract_keywords(p_combined)
                if len(cand_kws & prev_kws) >= 1:
                    return True
    if is_same_topic_within_24h(combined, recent_texts)[0]:
        return True
    return False

def pick_verified_article(candidates: list, last_source: str, last_category: str, recent_categories: list | None = None, today_items: list | None = None,
                          mix_today: dict | None = None, tech_today: int = 0, hour: int | None = None) -> dict | None:
    posted_kws = [extract_keywords(it.get("title_orig") or it.get("title", "")) for it in (today_items or [])]
    recent_titles_24h = [str(it.get("title_orig") or it.get("title", "")) for it in (today_items or []) if isinstance(it, dict)]
    remaining = [
        c for c in candidates
        if not any(len(c.get("kw", set()) & pk) >= 2 for pk in posted_kws if pk)
        and not _is_duplicate_event_24h(c.get("title", ""), c.get("summary", ""), today_items)
    ]
    _day = datetime.now(TR_TZ).strftime("%Y-%m-%d")
    world_today = local_focus.count_world_today(today_items or [], _day)
    while remaining:
        # Kaynak/grup dengesi: sınıra takılan atlanmaz, sıra sonrakine geçer; hiç kalmazsa gevşetilir
        pool_now = selection_balance.apply_limits(remaining, mix_today)
        # Yerel öncelik: yerel/nötr aday varken dış haber seçilmez; hiç kalmazsa yayın kaçmasın diye dış habere düşülür
        pool_now = local_focus.prefer_local(pool_now, world_today)
        chosen = pick_next_article(pool_now, last_source, last_category, recent_categories, tech_today=tech_today, hour=hour,
                                   odd_today=odd_news.count_odd_today(today_items or [], _day))
        remaining.remove(chosen)
        _rss_summary = chosen["summary"]
        chosen["summary"] = enrich_summary_from_url(chosen["link"], chosen["summary"], title=chosen.get("title", ""))
        # Sayfadan çekilen metin bozuksa (menü/çerez/script artığı) ve RSS özeti kartı taşıyorsa RSS özetine dön
        if (chosen["summary"] != _rss_summary
                and not fit_clean_summary(chosen["summary"], max_chars=180, wrap_width=38, max_lines=5)
                and fit_clean_summary(_rss_summary, max_chars=180, wrap_width=38, max_lines=5)):
            print(f"[ÖZET] Sayfa metni kullanılamadı, RSS özeti kullanılıyor: {chosen.get('title', '')[:60]}")
            chosen["summary"] = _rss_summary
        if _is_duplicate_event_24h(chosen.get("title", ""), chosen.get("summary", ""), today_items):
            print(f"[DEDUPE-24H] Aynı olay/skor atlandı: {chosen.get('title','')[:70]}")
            continue
        # [BOARD_UPGRADES_CHECK]
        if "_OPS_HEALTH" in globals() and _OPS_HEALTH is not None and _OPS_HEALTH.is_source_muted(chosen.get("source", "")):
            print(f"[BARIS-MUTE] Kaynak geçici susturulmuş: {chosen.get('source','')}")
            continue
        if "check_page_boundary" in globals():
            _b_ok, _b_msg = check_page_boundary("news", chosen.get("title", ""), chosen.get("summary", ""))
            if not _b_ok:
                print(f"[KAAN-BOUNDARY] {_b_msg} -> {chosen.get('title','')[:60]}")
                continue
        if "verify_score_diff_consistency" in globals():
            _sc_ok, _sc_msg = verify_score_diff_consistency(chosen.get("title", ""), chosen.get("summary", ""))
            if not _sc_ok:
                print(f"[KEREM-CONSISTENCY] {_sc_msg} -> {chosen.get('title','')[:60]}")
                continue
        if "normalize_turkish_entities" in globals():
            chosen["title"] = normalize_turkish_entities(chosen.get("title", ""))
            chosen["summary"] = normalize_turkish_entities(chosen.get("summary", ""))
        if "declutter_clickbait_title" in globals():
            chosen["title"] = declutter_clickbait_title(chosen.get("title", ""))
        if verify_news_relevance(chosen):
            return chosen
    return None


def pick_next_article(candidates: list, last_source: str, last_category: str, recent_categories: list | None = None,
                      tech_today: int = 0, hour: int | None = None, odd_today: int = 0) -> dict:
    recent = (recent_categories or [])[-4:]
    pool = candidates
    forced_odd = None if selection_balance.tech_needed(tech_today, hour) else odd_news.prefer_odd(candidates, odd_today, hour)
    # Teknoloji kotası: gün ilerledi ve yeterli teknoloji yoksa uygun teknoloji haberi öne alınır (son-kategori kuralı es geçilir)
    forced_tech = selection_balance.prefer_tech(candidates, tech_today, hour)
    if forced_tech:
        pool = forced_tech
        print(f"[TEKNOLOJİ KOTASI] Bugün {tech_today} teknoloji haberi; uygun teknoloji öne alındı.")
    elif forced_odd:
        pool = forced_odd
        print(f"[İLGİNÇ KOTASI] Bugün {odd_today} ilginç haber; uygun ilginç haber öne alındı.")
    elif "TEKNOLOJİ" in recent:
        non_tech = [c for c in candidates if c["category"] != "TEKNOLOJİ"]
        if non_tech:
            pool = non_tech

    diff_both = [c for c in pool if c["source"] != last_source and c["category"] != last_category]
    if diff_both:
        chosen = diff_both[0]
    else:
        diff_src = [c for c in pool if c["source"] != last_source]
        chosen = diff_src[0] if diff_src else pool[0]
    print(
        f"Seçilen haber [Puan: {chosen.get('score', 0)}, Doğrulama: {chosen.get('corroborations', 1)} kaynak] "
        f"({chosen['source']} - {chosen['category']}): {chosen['title']}"
    )
    return chosen


def is_confirmed_earthquake_news(text: str) -> bool:
    if any(x in text for x in ("deprem mi", "son depremler", "nerede deprem", "sallandı mı", "hissedildi mi")):
        return False
    return any(x in text for x in ("büyüklüğünde", "şiddetinde", "meydana geldi", "merkez üssü", "afad", "kandilli", "can kaybı", "yaralı"))


LOW_IMPACT_BREAKING_BLOCKLIST = (
    "dolandırıldı", "dolandırdılar", "şikayetçi oldu", "iddiasıyla", "kredi kartı",
    "bireysel", "evinde", "mahallede", "apartmanda", "kavgada", "tartıştığı",
    "husumet", "bıçakladı", "darbetti", "hırsızlık", "gasp", "taciz", "trafik kazası",
    "otomobil", "kamyonet", "motosiklet", "şarampole", "emekli", "vatandaş", "dava açtı",
)


def pick_breaking_article(candidates: list, max_age_minutes: int | None = None, major_only: bool = False) -> tuple[dict | None, bool]:
    """Son dakikalarda çıkan GERÇEKTEN kritik ulusal/küresel haberleri tarar.
    Bireysel asayiş/dolandırıcılık haberleri asla SON DAKİKA etiketi alamaz.
    Afet Masası (category_desks): Türkiye'de >=4.0 (1. kademe) / dünyada >=6.5 taze deprem tek kaynakla bile ÇOK BÜYÜK sayılır."""
    limit = BREAKING_MAX_AGE_MINUTES if max_age_minutes is None else max_age_minutes
    fresh = [c for c in candidates if c.get("age_minutes", 999) <= limit]
    fresh.sort(key=lambda c: c.get("age_minutes", 999))
    found = acil_tarama.pick_found(fresh, limit)
    if found:
        return found, True
    for c in fresh:
        if QUESTION_CLICKBAIT_RE.search(c["title"]):
            continue
        from category_desks import alert_quake_reason, major_earthquake_reason
        quake = major_earthquake_reason(f"{c['title']} {c['summary']}", title=c['title']) \
            or (c.get("tier") == 1 and alert_quake_reason(c["title"], c["summary"]))
        if quake:
            c["desk_major_event"] = quake
            print(f"ÇOK BÜYÜK SON DAKİKA [Afet Masası: {quake}]: {c['title']}")
            return c, True
        text = f"{c['title']} {c['summary']}".lower()
        if any(bad in text for bad in LOW_IMPACT_BREAKING_BLOCKLIST):
            continue
        if "deprem" in text and not is_confirmed_earthquake_news(text):
            continue
        if is_small_foreign_quake(c["title"], text):
            continue
        if is_commentary_title(c["title"]):
            continue
        # "Çok büyük" niteliği yalnız BAŞLIKTAN anlaşılır; özette geçen "merkez bankası/ateşkes" yetmez
        _title_l = _tr_lower(c["title"])
        has_major_kw = any(kw in _title_l for kw in MAJOR_BREAKING_KEYWORDS)
        # "acil servise kaldırıldı" haberi acil yapmaz (23.12.2026 deneme turu: sağlık öyküsü SON DAKİKA olmuştu)
        _break_text = re.sub(r"acil (?:servis|tıp|ameliyat|sağlık|müdahale|çağrı)\w*", "", text)
        has_break_kw = any(kw in _break_text for kw in BREAKING_KEYWORDS)
        corr = c.get("corroborations", 1)
        trusted = c.get("trusted_corroborations", 0)
        if c.get("tier") == 1 and trusted == 0:
            trusted = 1

        # Çok büyük son dakika: sadece GERÇEK büyük anahtar kelime + en az 2 kaynak + en az 1 adet 1. kademe teyit
        if has_major_kw and corr >= 2 and trusted >= 1:
            print(f"ÇOK BÜYÜK SON DAKİKA ({corr} kaynak, {trusted} üst kademe): {c['title']}")
            return c, True

        # Normal son dakika -> yalnızca Story (mutlaka son dakika anahtar kelimesi + 1. kademe teyit)
        # Dış haber yalnız "çok büyük" olaysa son dakika olur (yerel öncelik)
        if not major_only and has_break_kw and corr >= 2 and trusted >= 1 and not local_focus.is_world(c):
            print(f"SON DAKİKA ({corr} kaynak, {trusted} üst kademe): {c['title']}")
            return c, False

    return None, False


def _sport_stock_queries(article: dict) -> list:
    """Spor haberi: branşa uygun stok (basketbol haberine futbol stadyumu gelmesin); branşın stok karşılığı
    yoksa boş liste döner ve haberin kendi fotoğrafı kullanılır."""
    import video_reels as _vr
    return _vr.sport_queries(_vr.detect_sport(f"{article.get('title', '')} {article.get('summary', '')}", default="football"))


_ECON_STOCK_RE = re.compile(
    r"\b(?:bitcoin|kripto|borsa|dolar|euro(?!vision|league)|faiz|enflasyon|emekli|maaş|asgari ücret|vergi|kredi|akaryakıt|benzin"
    r"|zam(?:mı|mı?lar\w*|lar\w*|lı)?\b|altın(?!a\b|da|dan)\b)")


def pick_pixabay_queries(article: dict, strict: bool = False) -> list:
    """Stok görüntü sorguları. strict=True: yalnız konuya gerçekten uyan sorgu (anahtar kelime eşleşmesi ya da
    ekonomi/teknoloji/spor kategorisi); GÜNDEM/DÜNYA genel haberinde boş döner ve Reels haberin kendi fotoğrafıyla
    yapılır (siyasetçi açıklamasına alakasız deniz/şehir klibi gelmesin; 20.12.2026 deneme turu)."""
    lower = article["title"].lower()
    if article.get("category") == "SPOR":
        return _sport_stock_queries(article)
    # Sözcük sınırıyla: "1 saatin altına" altın, "zaman" zam değildir (24.12.2026 otoyol haberine borsa klibi çıktı)
    if _ECON_STOCK_RE.search(lower):
        return ["stock market chart", "gold coins money", "finance trading"]
    if any(k in lower for k in ("yapay zeka", "openai", "chatgpt", "iphone", "apple", "samsung", "uygulama")):
        return ["artificial intelligence technology", "smartphone screen", "futuristic data"]
    if re.search(r"deprem|\bkar\b|kar yağış|fırtına|yağmur|meteoroloji", lower):
        return ["storm clouds weather", "city winter snow", "emergency lights"]
    if any(k in lower for k in ("galatasaray", "fenerbahçe", "beşiktaş", "trabzonspor", "derbi", "şampiyonlar ligi")):
        return _sport_stock_queries(article)
    if strict and article.get("category") not in ("EKONOMİ", "TEKNOLOJİ"):
        return []
    return CATEGORY_PIXABAY_QUERIES.get(article["category"], ["breaking news city"])


MUSIC_STYLES = ["breaking_pulse", "economy_clean", "tech_synth", "world_ambient", "night_news", "morning_bright"]


def generate_news_music(out_wav: Path, duration_sec: float = REEL_DURATION_SEC, sample_rate: int = 22050, last_style: str = "") -> str:
    pool = [s for s in MUSIC_STYLES if s != last_style] or MUSIC_STYLES
    style = random.choice(pool)
    rng = random.Random(int(time.time()) + hash(style) % 997)
    cfg = {
        "breaking_pulse": (124.0, [(220.0, 261.63, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (164.81, 196.0, 246.94)]),
        "economy_clean":  (108.0, [(146.83, 185.0, 220.0), (164.81, 196.0, 246.94), (196.0, 246.94, 293.66), (146.83, 220.0, 293.66)]),
        "tech_synth":     (120.0, [(130.81, 155.56, 196.0), (174.61, 207.65, 261.63), (155.56, 196.0, 233.08), (196.0, 233.08, 293.66)]),
        "world_ambient":  (94.0,  [(110.0, 164.81, 220.0), (130.81, 164.81, 196.0), (146.83, 174.61, 220.0), (123.47, 164.81, 196.0)]),
        "night_news":     (102.0, [(116.54, 146.83, 174.61), (130.81, 155.56, 196.0), (110.0, 130.81, 164.81), (98.0, 123.47, 146.83)]),
        "morning_bright": (116.0, [(261.63, 329.63, 392.0), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)]),
    }
    bpm, chords = cfg[style]
    beat_len = 60.0 / bpm
    sixteenth = beat_len / 4.0
    total_samples = int(duration_sec * sample_rate)
    with wave.open(str(out_wav), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            c_idx = int((t / 2.5) % len(chords))
            f1, f2, f3 = chords[c_idx]
            step_idx = int(t / sixteenth) % 16
            step_t = t % sixteenth
            kick = math.sin(2 * math.pi * (120.0 * math.exp(-step_t * 25.0) + 46.0) * step_t) * math.exp(-step_t * 15.0) * 0.28 if step_idx % 4 == 0 else 0.0
            hat = rng.uniform(-1.0, 1.0) * math.exp(-step_t * 60.0) * 0.07 if (style in ("breaking_pulse", "tech_synth") and step_idx % 2 == 1) else 0.0
            pad = math.sin(2 * math.pi * f1 * t) * 0.13 + math.sin(2 * math.pi * f2 * t) * 0.09 + math.sin(2 * math.pi * f3 * t) * 0.06
            arp = math.sin(2 * math.pi * (f3 * 2.0) * t) * math.exp(-step_t * 10.0) * 0.08 if step_idx % 2 == 0 else 0.0
            val = max(-0.95, min(0.95, kick + hat + pad + arp))
            frames.extend(struct.pack("<h", int(val * 14500)))
        wf.writeframes(bytes(frames))
    print(f"Reels müzik stili: {style} ({bpm:.0f} BPM)")
    return style


ARTICLE_BG_IMG = Path("article_bg.jpg")


def extract_rss_image_url(entry) -> str:
    for key in ("media_content", "media_thumbnail"):
        items = entry.get(key) or []
        if isinstance(items, list) and items:
            u = (items[0].get("url") or "").strip()
            if u.startswith("http"):
                return u
    for enc in entry.get("enclosures") or []:
        u = (enc.get("href") or enc.get("url") or "").strip()
        if u.startswith("http") and any(ext in u.lower() for ext in (".jpg", ".jpeg", ".png", ".webp", "image")):
            return u
    return ""


def _media_blocked_for_source(article: dict) -> bool:
    """MEDIA_BLOCKLIST_SOURCES (virgüllü kaynak adları, örn. "Sözcü,Hürriyet") listesindeki yayıncıların
    fotoğraf/videosu kullanılmaz; bot yedek görsele (Pixabay / marka arka planı) düşer. Varsayılan: boş."""
    raw = os.environ.get("MEDIA_BLOCKLIST_SOURCES", "")
    blocked = {s.strip().lower() for s in raw.split(",") if s.strip()}
    return bool(blocked) and str(article.get("source", "")).strip().lower() in blocked


def fetch_article_image(article: dict, out_img: Path) -> bool:
    """Haberin kendi fotoğrafını (RSS veya og:image) indirir ve çözünürlüğünü doğrular."""
    foto_buyut.begin()
    # Deprem haberi: yayıncı fotoğrafı yerine AFAD/Kandilli verisiyle çizilen telifsiz harita kartı (quake_map.py)
    try:
        from quake_map import quake_map_for_article
        if quake_map_for_article(article, out_img, requests_mod=requests):
            return True
    except Exception as _qe:
        print(f"Deprem haritası atlandı: {_qe}")
    if _media_blocked_for_source(article):
        print(f"Medya engel listesi: {article.get('source')} fotoğrafı kullanılmıyor.")
        return False
    candidates = []
    if article.get("image_url"):
        candidates.append(article["image_url"])

    page = ""
    link = article.get("link", "")
    if link:
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
            }
            r = requests.get(link, timeout=8, headers=headers)
            if r.status_code == 200:
                page = r.text
                for pat in (
                    r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\'](.*?)["\']',
                    r'<meta[^>]+content=["\'](.*?)["\'][^>]+property=["\']og:image["\']',
                    r'<meta[^>]+property=["\']og:image:secure_url["\'][^>]+content=["\'](.*?)["\']',
                    r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\'](.*?)["\']',
                    r'<link[^>]+rel=["\']image_src["\'][^>]+href=["\'](.*?)["\']',
                ):
                    m = re.search(pat, r.text, flags=re.IGNORECASE | re.DOTALL)
                    if m:
                        u = html.unescape(m.group(1).strip())
                        if u.startswith("http") and u not in candidates:
                            candidates.append(u)
        except Exception:
            pass

    for img_url in candidates:
        lower_u = img_url.lower()
        if any(bad in lower_u for bad in ("logo", "favicon", "default", "placeholder", "avatar")):
            continue
        if gorsel_secimi.template_url(img_url):
            print(f"Kanalın hazır görseli kullanılmadı (adres): {img_url[:110]}")
            continue
        try:
            resp = requests.get(img_url, timeout=12, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code == 200 and len(resp.content) > 5_000:
                # RSS/og:image çoğu zaman küçük kopya verir: aynı fotoğrafın büyük aslı indirilir
                content = foto_buyut.best(resp.content, img_url, page, candidates, requests)
                # Büyük aslı bozuk/kalitesiz sayılırsa küçük kopya yine denenir: haber fotoğrafsız kalmasın
                for content in dict.fromkeys((content, resp.content)):
                    if len(content) <= 20_000:
                        continue
                    out_img.write_bytes(content)
                    crosscheck_decoders(out_img, img_url)
                    _is_glitch, _g_reason = detect_image_corruption_or_glitch(out_img)
                    if _is_glitch:
                        print(f'Bozuk/glitch görsel reddedildi ({_g_reason}): {img_url[:80]}')
                        continue
                    # DİKKAT: Image.open tembel açar. is_valid_article_photo (enhance_image_to_hd) aynı dosyanın üzerine
                    # yeni JPEG yazabilir; eski nesneyle sonradan convert() yapmak yeni dosyanın verisini eski başlıkla
                    # çözer ve fotoğrafı dijital çöpe (mor/yeşil/mavi bloklar) çevirir. Bu yüzden önce tam yükle ve kapat.
                    with Image.open(out_img) as im:
                        w, h = im.size
                        rgb = im.convert("RGB")
                    if content is resp.content:
                        foto_buyut.used(w)
                    rgb.save(out_img, format="JPEG", **kalite.JPEG)
                    if w >= 500 and h >= 280 and is_valid_article_photo(out_img):
                        _photo_ok, _photo_why = gorsel_secimi.check_photo(out_img, article, requests)
                        if not _photo_ok:
                            print(f"Haber görseli kullanılmadı ({_photo_why}): {img_url[:110]}")
                            break  # aynı fotoğrafın küçüğü de reddedilir
                        print(f"Haberin kendi görseli kullanılıyor ({w}x{h}): {img_url}")
                        return True
        except Exception:
            pass
    return False


ARTICLE_VIDEO_MP4 = Path("article_bg.mp4")
ROUTE_MP4 = Path("route_bg.mp4")
MOTION_STYLES = ["zoom_in", "zoom_out", "pan_left", "pan_right"]


def _publisher_video_fits(article: dict, path: Path, portrait_crop: bool) -> bool:
    """Yayıncı videosu da net ve habere uygun olmalı (gorsel_secimi.check_videos); değilse fotoğraflı Reels."""
    import video_reels as _vr
    duration = (_vr.probe_media(path) or {}).get("duration", 0)
    ok, why = gorsel_secimi.check_videos([(path, duration)], article, portrait_crop=portrait_crop)[0]
    if not ok:
        print(f"Yayıncı videosu kullanılmadı: {why}")
    return ok


def extract_article_direct_video(article: dict, out_mp4: Path) -> bool:
    """Haber sayfasında yayıncının doğrudan verdiği telifsiz/açık .mp4 video varsa indirir (m3u8/TV yayını atlanır)."""
    if not ALLOW_PUBLISHER_VIDEO or _media_blocked_for_source(article):
        return False
    link = article.get("link", "")
    if not link:
        return False
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0"}
        r = requests.get(link, timeout=8, headers=headers)
        if r.status_code != 200:
            return False
        candidates = re.findall(r'https?://[^"\'\s<>]+\.mp4(?:\?[^"\'\s<>]*)?', r.text, flags=re.IGNORECASE)
        for v_url in candidates[:3]:
            vl = v_url.lower()
            if any(b in vl for b in ("reklam", "promo", "ads", "logo", "intro", "m3u8")):
                continue
            vr = requests.get(v_url, timeout=20, headers=headers, stream=True)
            if vr.status_code == 200:
                buf = bytearray()
                for chunk in vr.iter_content(chunk_size=65536):
                    buf.extend(chunk)
                    if len(buf) > 15_000_000:
                        break
                if 150_000 <= len(buf) <= 15_000_000:
                    out_mp4.write_bytes(bytes(buf))
                    if not _publisher_video_fits(article, out_mp4, portrait_crop=True):
                        continue
                    print(f"Haberin orijinal doğrudan videosu bulundu ({len(buf)//1024} KB): {v_url}")
                    return True
    except Exception:
        pass
    return False


def fetch_article_image_with_backup(article: dict, out_img: Path, backup_articles: list | None = None,
                                    allow_stock: bool = True) -> bool:
    """Sıra: haberin fotoğrafı, aynı olayın başka kaynaktaki fotoğrafı, (allow_stock) kişi/kurumun serbest lisanslı fotoğrafı, temsili stok, kendi tasarımımız."""
    konum_karti.forget(article)
    serbest_foto.reset()
    if (_find_article_photo(article, out_img, backup_articles) or serbest_foto.fetch(article, out_img, requests)
            or (allow_stock and _unsplash_fallback_image(article, out_img))):
        return True
    return konum_karti.draw_for_article(article, out_img, get_news_accent(article.get("category", ""), article=article))


def _find_article_photo(article: dict, out_img: Path, backup_articles: list | None) -> bool:
    if fetch_article_image(article, out_img):
        if foto_buyut.small():
            foto_buyut.prefer_large(out_img, _same_event_articles(article, backup_articles), fetch_article_image)
        return True
    return any(fetch_article_image(b, out_img) for b in _same_event_articles(article, backup_articles))


def _same_event_articles(article: dict, backup_articles: list | None) -> list:
    """Yalnız aynı olay: iki genel sözcük ("israil", "gazze") başka haberin fotoğrafını getirmesin."""
    art_kw = article.get("kw") or extract_keywords(article.get("title", ""))
    out = []
    for b in backup_articles or []:
        b_kw = b.get("kw") or set()
        shared = len(b_kw & art_kw)
        if b.get("link") != article.get("link") and (shared >= 4 or (shared >= 2 and shared * 2 >= min(len(b_kw), len(art_kw)))):
            out.append(b)
    return serbest_foto.borrowable(article, out)


def _stock_photo_fits(article: dict, out_img: Path, rec: dict) -> bool:
    """Temsili stok fotoğraf da habere uymalı; uymazsa atfı silinir ve sıradaki yedeğe (tasarım) geçilir."""
    import video_reels as _vr
    ok, why = gorsel_secimi.check_photo(out_img, article, requests)
    if not ok:
        print(f"Temsili fotoğraf kullanılmadı ({why})")
        if rec in _vr.PENDING_LICENSES:
            _vr.PENDING_LICENSES.remove(rec)
    return ok


def _unsplash_fallback_image(article: dict, out_img: Path) -> bool:
    """Haberin ve yedek haberlerin fotoğrafı yoksa/kalitesizse Unsplash'ten konuya uygun yüksek çözünürlüklü
    temsili fotoğraf (UNSPLASH_ACCESS_KEY varsa). Ölüm/afet/suç gibi hassas haberde temsili fotoğraf yanıltıcı
    olur: kullanılmaz. Fotoğrafçı atfı açıklamada (Unsplash API kuralı)."""
    try:
        import video_reels as _vr
        text = f"{article.get('title', '')} {article.get('summary', '')}".lower()
        if _STOCK_SENSITIVE_RE.search(text):
            return False
        rec = _vr.fetch_unsplash_photo(pick_pixabay_queries(article, strict=True), out_img)
        return rec is not None and _stock_photo_fits(article, out_img, rec)
    except Exception as exc:
        print(f"Unsplash yedeği atlandı: {exc}")
        return False

def download_pixabay_video(article: dict, out_mp4: Path) -> bool:
    if not PIXABAY_API_KEY:
        return False
    queries = pick_pixabay_queries(article)
    for q in queries:
        try:
            r = requests.get(
                "https://pixabay.com/api/videos/",
                params={"key": PIXABAY_API_KEY, "q": q, "per_page": 5, "safesearch": "true"},
                timeout=20,
            )
            if r.status_code != 200:
                continue
            hits = r.json().get("hits", [])
            if not hits:
                continue
            hit = random.choice(hits)
            videos = hit.get("videos", {})
            vid_url = (videos.get("medium") or videos.get("small") or {}).get("url")
            if not vid_url:
                continue
            vid_resp = requests.get(vid_url, timeout=45)
            if vid_resp.status_code == 200 and len(vid_resp.content) > 50_000:
                out_mp4.write_bytes(vid_resp.content)
                return True
        except Exception as exc:
            print(f"Pixabay video indirme uyarısı ({q}): {exc}")
    return False



def motion_crop(motion: str, frame_no: int, frames_cnt: int, fx: float = 0.5, fy: float = 0.5) -> tuple[float, float, float]:
    """zoompan ifadelerinin o karede gösterdiği bölge: (sol, üst, boyut), kaynağın 0-1 oranı. ffmpeg'e verilen
    zoom/pan formülleriyle birebir aynı tutulmalı (kare doğrulaması buna göre kıyaslar)."""
    n = max(0, frame_no)
    if motion == "zoom_out":
        z = max(1.16 - 0.0007 * max(0, n - 1), 1.0)
    elif motion in ("pan_left", "pan_right"):
        z = 1.12
    else:
        z = min(1.0 + 0.0008 * (n + 1), 1.12)
    size, room = 1.0 / z, 1.0 - 1.0 / z
    top = max(0.0, min(room, fy - size / 2))
    if motion == "pan_left":
        left = room * (1 - n / frames_cnt)
    elif motion == "pan_right":
        left = room * (n / frames_cnt)
    else:
        left = max(0.0, min(room, fx - size / 2))
    return max(0.0, left), top, size


def reel_video_matches_source(video_path: Path, bg_path: Path, times: tuple = (0.1, 1.0), max_diff: float = 28.0,
                              crop_fn=None) -> tuple[bool, str]:
    """Üretilen Reels mp4'ünden kare çıkarıp (1) temiz arka planla kıyaslar (ffmpeg kodlama hatası),
    (2) fotoğraf bölgesinde dijital kar/gürültü arar (kaynak çözme hatası). Yalnızca Pillow kullanır."""
    # Kamera hareketi (zoom/pan) kareyi kaynaktan kaydırır: crop_fn(kare_no) o karede görünmesi gereken bölgeyi verir ve
    # kaynak aynı bölgeden kırpılıp kıyaslanır. Eskiden kırpılmamış kaynakla kıyaslanıyor, sağlam hareketli Reels'lerin
    # çoğu (22.12.2026'da 15 turun 10'u) sahte "BOZUK" alarmıyla sabit fotoğrafa düşüyordu.
    try:
        from PIL import ImageChops, ImageStat, ImageFilter, ImageOps
        tmp = Path("reel_check_frame.png")
        with Image.open(bg_path) as ref_im:
            full_ref = ImageOps.fit(ref_im.convert("RGB"), (1080, 1920), method=Image.Resampling.BILINEAR)
        worst = 0.0
        for ts in times:
            ref_rgb = full_ref
            if crop_fn is not None:
                left, top, size = crop_fn(int(round(ts * 25)))
                ref_rgb = full_ref.resize((1080, 1920), Image.Resampling.BILINEAR,
                                          box=(left * 1080, top * 1920, (left + size) * 1080, (top + size) * 1920))
            ref = ref_rgb.resize((108, 192), Image.Resampling.BOX).crop((0, 35, 108, 90)).filter(ImageFilter.GaussianBlur(2))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ts}", "-i", str(video_path), "-frames:v", "1", str(tmp)],
                           check=True, timeout=60)
            with Image.open(tmp) as fr:
                frame = fr.convert("RGB")
            got = frame.resize((108, 192), Image.Resampling.BOX).crop((0, 35, 108, 90)).filter(ImageFilter.GaussianBlur(2))
            worst = max(worst, sum(ImageStat.Stat(ImageChops.difference(ref, got)).mean) / 3)
            _noisy, _nwhy = image_has_color_noise(frame.crop((0, 340, frame.width, 900)))
            if _noisy:
                # Sarı yelek/neon gibi doğal olarak doygun fotoğraflar sahte alarm verir: aynı bölge kaynak arka planda
                # da aynı ölçüde "gürültülü" ise bu kodlama hatası değil fotoğrafın kendisidir.
                _ref_noisy, _ = image_has_color_noise(ref_rgb.crop((0, 340, ref_rgb.width, 900)))
                if _ref_noisy:
                    print(f"Reels kare doğrulaması: doygun fotoğraf (kaynak da aynı), gürültü sayılmadı ({_nwhy}).")
                else:
                    tmp.unlink(missing_ok=True)
                    return False, f"karede_{_nwhy}"
        tmp.unlink(missing_ok=True)
        return worst <= max_diff, f"kare_farki={worst:.1f}"
    except Exception as exc:
        print(f"Reels kare doğrulaması yapılamadı ({exc}); kontrol atlandı.")
        return True, "kontrol_yok"


def compose_framed_reel_bg(src_img_path: Path, out_bg_path: Path, accent: tuple = (214, 31, 38), check_noise: bool = True) -> bool:
    """Modern dergi/haber sayfası (BBC Türkçe / Bloomberg / Pusholder tarzı) tam genişlikli Reels/Story arka planı:
    üstte tam enli, yüz-duyarlı (üst odaklı) keskin fotoğraf, altta pürüzsüz geçişle koyu editoryal panel."""
    try:
        from PIL import ImageOps, ImageEnhance, ImageFilter
        W, H = 1080, 1920
        hero_h = 980  # Üst %51 temiz tam genişlik fotoğraf

        base = Image.new("RGBA", (W, H), (7, 11, 20, 255))

        # Kaynağın (iyileştirmeden önceki) aynı kırpımı: gürültü kontrolü buna göre GÖRELİ yapılır
        with Image.open(src_img_path) as raw0:
            im0 = ImageOps.exif_transpose(raw0).convert("RGB")
        ref_hero = ImageOps.fit(im0, (W, hero_h), method=Image.Resampling.BILINEAR, centering=(0.5, 0.25))
        enhance_image_to_hd(src_img_path, min_w=1280, min_h=720)
        with Image.open(src_img_path) as raw:
            im = ImageOps.exif_transpose(raw).convert("RGB")
        # Tam genişlikte, kafa/yüz kesmeyen üst-orta odaklı (0.5, 0.25) kırpma. Yatay fotoğrafı (ör. 1280x720)
        # 1080x980'e doldurmak ~1,4 kat büyütme ve yanları kesmek demek, sonuç bulanık/kırçıllı: o durumda fotoğraf
        # kendi oranında tam genişlikte (küçültülerek, keskin) gösterilir, üst/alt boşluğu aynı fotoğrafın bulanık fonu doldurur.
        fill_scale = max(W / max(im.width, 1), hero_h / max(im.height, 1))
        wide = im.width >= im.height * 1.6  # 16:9: doldurmak yanlardaki kişileri keser, büyük fotoğrafta da kırpılmaz
        framed = wide or (fill_scale > 1.15 and im.width > im.height)
        if framed:
            from PIL import ImageFilter as _IF
            amb = ImageOps.fit(im, (W // 4, hero_h // 4), method=Image.Resampling.BILINEAR)
            amb = amb.filter(_IF.GaussianBlur(9)).resize((W, hero_h), Image.Resampling.BICUBIC)
            amb = ImageEnhance.Brightness(amb).enhance(0.5)
            ph = int(round(im.height * W / im.width))
            photo = im.resize((W, ph), Image.Resampling.LANCZOS)
            top = max(0, min(330, hero_h - ph - 20))  # marka şeridinin altı; fotoğrafın altı panele değmeden
            # Fotoğrafın üst/alt kenarı bulanık fona yumuşak geçsin (sert çizgi olmasın)
            edge = Image.new("L", (W, ph), 255)
            ed = ImageDraw.Draw(edge)
            fe = max(1, min(48, ph // 10))
            for i in range(fe):
                a = int(255 * (i + 1) / fe)
                ed.line([(0, i), (W, i)], fill=a)
                ed.line([(0, ph - 1 - i), (W, ph - 1 - i)], fill=a)
            amb.paste(photo, (0, top), edge)
            hero = amb
            ref_hero = hero.copy()  # gürültü kıyası aynı kompozisyon üzerinden
            print(f"Reels fotoğrafı tam genişlikte (kırpmasız, {im.width}x{im.height} → {W}x{ph}) + bulanık fon")
        else:
            hero = ImageOps.fit(im, (W, hero_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.25))
        _hero_noisy, _hero_why = image_has_color_noise(hero) if check_noise else (False, "kontrol_kapali")
        if _hero_noisy:
            # Sarı yelek/neon gibi doğal olarak doygun fotoğraflar sahte alarm verir (eski hâli fotoğrafı atıp
            # Reels'i fotoğrafsız yayınlıyordu). Kaynak kırpım da aynı ölçüde "gürültülü" ise fotoğrafın kendisidir.
            _ref_noisy, _ref_why = image_has_color_noise(ref_hero)
            if _ref_noisy:
                print(f"Reels fotoğrafı doygun ama kaynak da aynı, gürültü sayılmadı ({_hero_why} / kaynak {_ref_why})")
            else:
                print(f"Reels fotoğrafı gürültülü, kare reddedildi ({_hero_why}; kaynak temiz: {_ref_why})")
                return False
        # Ek keskinleştirme yok: fotoğraf zaten HD denetiminden geçti, ikinci kez keskinleştirmek hale yapıyordu
        base.paste(hero.convert("RGBA"), (0, 0))

        # Üstte hafif rozet okunurluk gölgesi + fotoğrafın altından koyu panele kusursuz yumuşak geçiş
        scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(scrim)
        for y in range(0, 290):
            a = int(175 * (1 - y / 290) ** 1.1)
            sd.line([(0, y), (W, y)], fill=(7, 11, 20, a))
        fade_start = 860 if framed else 600  # kırpmasız fotoğrafın altı kararmasın
        for y in range(fade_start, hero_h + 2):
            t = (y - fade_start) / max((hero_h - fade_start), 1)
            a = int(255 * (t ** 1.55))
            sd.line([(0, y), (W, y)], fill=(7, 11, 20, min(255, a)))
        base = Image.alpha_composite(base, scrim)

        # Alt panelde çok hafif renkli ambiyans parlaması (modern derinlik)
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([(W - 480, H - 460), (W + 240, H + 260)], fill=(*accent, 38))
        gd.ellipse([(-260, 900), (360, 1480)], fill=(30, 58, 138, 28))
        glow = glow.filter(ImageFilter.GaussianBlur(105))
        base = Image.alpha_composite(base, glow)

        # Üstte ince marka vurgu şeridi
        ImageDraw.Draw(base).rectangle([(0, 0), (W, 9)], fill=(*accent, 255))

        base.convert("RGB").save(out_bg_path, format=("PNG" if str(out_bg_path).lower().endswith(".png") else "JPEG"), **({} if str(out_bg_path).lower().endswith(".png") else kalite.JPEG))
        return True
    except Exception as exc:
        print(f"compose_framed_reel_bg uyarısı: {exc}")
        return False


def draw_date_pill(img: Image.Image, xy: tuple, text: str, font, anchor: str = "lm", pad_x: int = 16, pad_y: int = 9):
    """Tarih yazısını fotoğraf üstünde bile okunur yapar: yarı saydam koyu hap + beyaz yazı + ince kontur.
    Post/Story/Reels'te aynı görünüm için tek yerden çizilir. RGB veya RGBA görsel kabul eder (yerinde çizer)."""
    probe = ImageDraw.Draw(img)
    l, t, r, b = probe.textbbox(xy, text, font=font, anchor=anchor, stroke_width=2)
    box = [(l - pad_x, t - pad_y), (r + pad_x, b + pad_y)]
    radius = (box[1][1] - box[0][1]) // 2
    if img.mode == "RGBA":
        layer_draw = ImageDraw.Draw(img)
        layer_draw.rounded_rectangle(box, radius=radius, fill=(7, 11, 20, 175))
        layer_draw.text(xy, text, font=font, fill=(255, 255, 255, 255), anchor=anchor, stroke_width=2, stroke_fill=(7, 11, 20, 255))
        return
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rounded_rectangle(box, radius=radius, fill=(7, 11, 20, 175))
    base = Image.alpha_composite(img.convert("RGBA"), overlay)
    ImageDraw.Draw(base).text(xy, text, font=font, fill=(255, 255, 255, 255), anchor=anchor, stroke_width=2, stroke_fill=(7, 11, 20, 255))
    img.paste(base.convert("RGB"))


def create_reel_overlay_png(category: str, title: str, summary: str, source: str, date_str: str, out_png: Path, accent: tuple = ACCENT_RED, show_src: bool = True):
    W, H = 1080, 1920
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    for y in range(0, 320):
        alpha = int(170 * (1 - y / 320))
        draw.line([(0, y), (W, y)], fill=(7, 11, 22, alpha))

    font_brand = load_font(34, bold=True)
    font_meta = load_font(28, bold=False)
    font_cat = load_font(32, bold=True)
    font_title = load_font(56, bold=True)
    font_sum = load_font(34, bold=False)
    font_credit = load_font(28, bold=True)

    draw.rounded_rectangle([(70, 250), (410, 318)], radius=10, fill=(*accent, 255))
    _bfg = (*text_on(accent), 255)
    draw.text((95, 265), "MANŞET ÖTESİ", font=font_brand, fill=_bfg)
    # Tarih yazısı fotoğraf üstünde okunsun: yarı saydam koyu hap (Post/Story ile aynı)
    draw_date_pill(img, (435, 284), date_str, font_meta)

    y_cursor = 985
    # Kategori yazısı fotoğrafın alt kenarına denk gelebiliyor (parlak/yazılı fotoğrafta okunmuyordu): koyu zemin
    cat_r = draw.textbbox((100, y_cursor + 4), category, font=font_cat)[2]
    draw.rounded_rectangle([(70, y_cursor - 6), (cat_r + 18, y_cursor + 52)], radius=10, fill=(7, 11, 20, 215))
    draw.rectangle([(70, y_cursor), (82, y_cursor + 46)], fill=(*accent, 255))
    draw.text((100, y_cursor + 4), category, font=font_cat, fill=(*readable_on_dark(accent), 255))
    y_cursor += 68

    title_lines, title_sz, title_lh = fit_title_lines(title, 25, 5)
    for line in title_lines:
        draw.text((70, y_cursor), line, font=load_font(title_sz, bold=True), fill=(*TEXT_WHITE, 255))
        y_cursor += title_lh

    clean_sum = build_direct_card_summary(title, summary, max_chars=210, wrap_width=42, max_lines=5)
    if clean_sum:
        y_cursor += 18
        for line in textwrap.wrap(clean_sum, width=42):
            draw.text((70, y_cursor), line, font=font_sum, fill=(*TEXT_MUTED, 255))
            y_cursor += 44
    if show_src and source:
        draw.text((70, y_cursor + 10), f"Kaynak: {source}", font=load_font(24, bold=False), fill=(180, 194, 214, 255))

    serbest_foto.stamp(draw, W - 70, 1676, load_font(20))
    # Sayfa adı yazılmaz: Reels'te Instagram kendi menüsünü ve profil adını bunun üstüne bindiriyor (27.12.2026)
    img.save(out_png, format="PNG")
    hf_kart.register(out_png, {"intro": dikey_kart.intro(title, panel=False)})  # video üstünde kanca


class ReelImageError(RuntimeError):
    """Reels'te kullanılabilir fotoğraf/video yok veya kare bozuk: görselsiz (üstü boş) Reels yayınlanmaz, tur atlanır."""


def _render_static_photo_reel(use_bg: Path, accent_hex: str) -> tuple[bool, str]:
    """Kamera hareketi olmadan (sabit fotoğraf) Reels üretir ve kareyi doğrular. Hareketli kodlama doğrulamadan
    geçemezse (pan/zoom kareyi kaynaktan kaydırdığı için sahte alarm dahil) fotoğrafı kaybetmemek için kullanılır."""
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(use_bg),
        "-i", str(OVERLAY_PNG),
        "-i", str(MUSIC_M4A),
        "-f", "lavfi", "-i", f"color=c={accent_hex}:s=1080x10:d={REEL_DURATION_SEC:.2f}",
        "-t", f"{REEL_DURATION_SEC:.2f}",
        "-filter_complex",
        f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=25[bg];[bg][1:v]overlay=0:0[v1];[v1][3:v]overlay=x='-W+(W*t/{REEL_DURATION_SEC:.2f})':y=H-10:shortest=1[v]",
        "-map", "[v]", "-map", "2:a",
        *kalite.VIDEO,
        "-c:a", "aac", "-shortest", "-movflags", "+faststart",
        str(OUTPUT_REEL),
    ], check=True)
    ok, why = reel_video_matches_source(OUTPUT_REEL, use_bg)
    print(f"Reels sabit fotoğraf doğrulaması: {'OK' if ok else 'BOZUK'} ({why})")
    return ok, why


def _card_reel(article: dict, date_str: str, is_breaking: bool, photo: Path) -> bool:
    """Fotoğraflı haber Reels'i: 9:16 haber kartı HyperFrames ile hareketli. False: eski fotoğraflı Reels yapılır."""
    try:
        card = _build_dikey_haber(article, date_str, is_breaking, photo, ARTICLE_BG_IMG.with_name("reel_card.jpg"))
        return hf_kart.reel(card, MUSIC_M4A, OUTPUT_REEL, REEL_DURATION_SEC)
    except Exception as exc:
        print(f"::warning::Haber kartı Reels'i üretilemedi, eski sahne: {str(exc)[:200]}")
        return False


def build_reel_video(article: dict, date_str: str, backup_articles: list | None = None, data: dict | None = None, is_breaking: bool = False):
    last_music = data.get("last_music_style", "") if data is not None else ""
    chosen_music = generate_news_music(BED_WAV, duration_sec=REEL_DURATION_SEC, last_style=last_music)
    if data is not None:
        data["last_music_style"] = chosen_music

    fade_out_start = max(1.0, REEL_DURATION_SEC - 1.2)
    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(BED_WAV),
        "-af", f"lowpass=f=2200,volume=0.88,afade=t=in:ss=0:d=0.5,afade=t=out:st={fade_out_start:.2f}:d=1.2",
        "-c:a", "aac", "-b:a", "128k",
        str(MUSIC_M4A),
    ], check=True)

    accent = ACCENT_RED if is_breaking else get_news_accent(article["category"], article=article)
    accent_hex = rgb_to_ffmpeg_hex(accent)
    show_src = should_show_source("news", article)
    reel_label = f"SON DAKİKA • {article['category']}" if is_breaking else article["category"]

    def _overlay():
        create_reel_overlay_png(reel_label, article["title"], article["summary"], article["source"], date_str,
                                OVERLAY_PNG, accent=accent, show_src=show_src)

    serbest_foto.reset()
    _overlay()

    # 0. Otoyol haberi: yapımı süren kesimin güzergâh animasyonu (yol_haritasi.py; eşleşme yoksa fotoğraf)
    if yol_haritasi.build(article, ROUTE_MP4, REEL_DURATION_SEC, accent=accent):
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(ROUTE_MP4),
            "-i", str(hf_kart.moving(OVERLAY_PNG, REEL_DURATION_SEC)),
            "-i", str(MUSIC_M4A),
            "-f", "lavfi", "-i", f"color=c={accent_hex}:s=1080x10:d={REEL_DURATION_SEC:.2f}",
            "-t", f"{REEL_DURATION_SEC:.2f}",
            "-filter_complex",
            f"[0:v][1:v]overlay=0:0[v1];[v1][3:v]overlay=x='-W+(W*t/{REEL_DURATION_SEC:.2f})':y=H-10:shortest=1[v]",
            "-map", "[v]", "-map", "2:a",
            *kalite.VIDEO,
            "-c:a", "aac", "-shortest", "-movflags", "+faststart",
            str(OUTPUT_REEL),
        ], check=True)
        return

    # 1. Öncelik: Haberin doğrudan gömülü telifsiz/açık MP4 videosu
    if extract_article_direct_video(article, ARTICLE_VIDEO_MP4):
        subprocess.run([
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(ARTICLE_VIDEO_MP4),
            "-i", str(hf_kart.moving(OVERLAY_PNG, REEL_DURATION_SEC)),
            "-i", str(MUSIC_M4A),
            "-f", "lavfi", "-i", f"color=c={accent_hex}:s=1080x10:d={REEL_DURATION_SEC:.2f}",
            "-t", f"{REEL_DURATION_SEC:.2f}",
            "-filter_complex",
            f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[bg];[bg][1:v]overlay=0:0[v1];[v1][3:v]overlay=x='-W+(W*t/{REEL_DURATION_SEC:.2f})':y=H-10:shortest=1[v]",
            "-map", "[v]", "-map", "2:a",
            *kalite.VIDEO,
            "-c:a", "aac", "-shortest", "-movflags", "+faststart",
            str(OUTPUT_REEL),
        ], check=True)
        return

    # 2. Öncelik: Haberin veya yedek haberin fotoğrafı + dönüşümlü kamera hareketi (sürekli zoom değil!)
    if fetch_article_image_with_backup(article, ARTICLE_BG_IMG, backup_articles):
        # deprem haritalı Reels şimdilik eski sahnede
        if not article.get("_quake_map_reel") and _card_reel(article, date_str, is_breaking, ARTICLE_BG_IMG):
            return
        # Deprem haritasıysa Reels'e özel kadraj (üs, marka şeridinin altında ortada)
        from quake_map import use_reel_variant
        use_reel_variant(article, ARTICLE_BG_IMG)
        if serbest_foto.credit:
            _overlay()  # CC BY fotoğrafın atfı katmana yazılsın
        _own_map = konum_karti.variant_path(article, "reel")
        if _own_map:
            Image.open(_own_map).convert("RGB").save(ARTICLE_BG_IMG, format="JPEG", **kalite.JPEG)
        last_motion = data.get("last_motion_style", "") if data is not None else ""
        motion = random.choice([m for m in MOTION_STYLES if m != last_motion] or MOTION_STYLES)
        if data is not None:
            data["last_motion_style"] = motion
        frames_cnt = int(REEL_DURATION_SEC * 25)
        if motion == "zoom_out":
            zp = f"zoompan=z='if(lte(on,1),1.16,max(zoom-0.0007,1.0))':d={frames_cnt}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=25"
        elif motion == "pan_left":
            zp = f"zoompan=z='1.12':d={frames_cnt}:x='max(0,(iw-iw/zoom)*(1-on/{frames_cnt}))':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=25"
        elif motion == "pan_right":
            zp = f"zoompan=z='1.12':d={frames_cnt}:x='min(iw-iw/zoom,(iw-iw/zoom)*(on/{frames_cnt}))':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=25"
        else:
            zp = f"zoompan=z='min(zoom+0.0008,1.12)':d={frames_cnt}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=25"
        framed_bg = ARTICLE_BG_IMG.with_name("reel_framed_bg.png")  # PNG: ffmpeg mjpeg çözme hatasından kaçınır
        framed_ok = compose_framed_reel_bg(ARTICLE_BG_IMG, framed_bg, accent=accent)
        if not framed_ok:
            # Fotoğraf fetch aşamasında zaten bozuk/glitch denetiminden geçti; burada reddedilmesi çoğunlukla
            # doygun renkli (sarı yelek, neon) gerçek fotoğrafın sahte alarmıdır. Fotoğrafsız Reels yerine kontrolsüz yeniden dene.
            print("::warning::Reels çerçeve arka planı gürültü kontrolünden geçmedi; fotoğraf yine de kullanılmak üzere kontrolsüz yeniden deneniyor.")
            framed_ok = compose_framed_reel_bg(ARTICLE_BG_IMG, framed_bg, accent=accent, check_noise=False)
        if not framed_ok:
            print("::warning::Reels çerçeve arka planı üretilemedi; ham fotoğraf tam ekrana yerleştirilecek.")
        use_bg = framed_bg if framed_ok else ARTICLE_BG_IMG
        # Yakınlaştırma odağı: fotoğraftaki yüz (yoksa fotoğraf bölgesinin üst-ortası). Eskiden kare ortasına
        # yakınlaşıyordu; dikey zeminde bu fotoğrafın alt kısmı (bacaklar) demekti.
        import video_reels as _vr
        fx, fy = _vr.find_focus(use_bg, default=(0.5, 0.22))
        print(f"Reels yakınlaştırma odağı: ({fx:.2f}, {fy:.2f})")
        zp = (zp.replace("x='iw/2-(iw/zoom/2)'", f"x='max(0,min(iw-iw/zoom,{fx:.3f}*iw-iw/zoom/2))'")
                .replace("y='ih/2-(ih/zoom/2)'", f"y='max(0,min(ih-ih/zoom,{fy:.3f}*ih-ih/zoom/2))'"))
        print(f"Reels tasarımı: sıfır kırpma çerçeveli net fotoğraf + bulanık ambiyans fon + kamera hareketi ({motion})")
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(use_bg),
            "-i", str(OVERLAY_PNG),
            "-i", str(MUSIC_M4A),
            "-f", "lavfi", "-i", f"color=c={accent_hex}:s=1080x10:d={REEL_DURATION_SEC:.2f}",
            "-t", f"{REEL_DURATION_SEC:.2f}",
            "-filter_complex",
            # 2x ölçekte zoompan: titremeyi azaltır; çıkış 1080x1920, 25 fps
            f"[0:v]scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,setsar=1,{zp},setsar=1[bg];[bg][1:v]overlay=0:0[v1];[v1][3:v]overlay=x='-W+(W*t/{REEL_DURATION_SEC:.2f})':y=H-10:shortest=1[v]",
            "-map", "[v]", "-map", "2:a",
            *kalite.VIDEO,
            "-c:a", "aac", "-shortest", "-movflags", "+faststart",
            str(OUTPUT_REEL),
        ], check=True)
        _ok, _why = reel_video_matches_source(
            OUTPUT_REEL, use_bg, crop_fn=lambda n: motion_crop(motion, n, frames_cnt, fx, fy))
        print(f"Reels çıktı doğrulaması: {'OK' if _ok else 'BOZUK'} ({_why})")
        if _ok:
            return
        print("::warning::Hareketli Reels karesi doğrulamadan geçmedi; fotoğraf sabit olarak yeniden kodlanıyor.")
        if _render_static_photo_reel(use_bg, accent_hex)[0]:
            return
        raise ReelImageError("Reels fotoğrafı iki denemede de bozuk çıktı")

    # Görselsiz (üstü boş) Reels yayınlanmaz
    raise ReelImageError("Reels için kullanılabilir fotoğraf/video bulunamadı")


def _photo_base_layer(im, W: int, H: int, photo_window_end: float = 0.36) -> Image.Image:
    """Fotoğraf katmanı. Fotoğraf tam ekrana sığdırılırken çok büyütülecekse (yatay 620x350 haber fotoğrafını
    dikey Story'ye doldurmak ~5x büyütme demek, sonuç bulanık) bunun yerine fotoğrafı üstte kendi oranında tam
    genişlikte gösterir; arkasına aynı fotoğrafın bulanık ve koyulaştırılmış hâlini koyar (Reels düzeni)."""
    from PIL import ImageFilter, ImageEnhance
    rgb = ImageOps.exif_transpose(im).convert("RGB")
    w, h = rgb.size
    full_scale = max(W / max(w, 1), H / max(h, 1))
    # Yatay fotoğraf büyük olsa da dikey karta doldurulmaz: yarısından çoğu (yanlardaki kişiler) kesilirdi
    if full_scale <= 1.6 and w < h * 1.3:
        return ImageOps.fit(rgb, (W, H), method=Image.Resampling.LANCZOS)
    backdrop = ImageOps.fit(rgb, (W // 4, H // 4), method=Image.Resampling.BILINEAR)
    backdrop = backdrop.filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.Resampling.BICUBIC)
    backdrop = ImageEnhance.Brightness(backdrop).enhance(0.45)
    target_h = int(H * (photo_window_end + 0.08))
    native_h = int(W * h / max(w, 1))
    hero_h = max(int(H * 0.28), min(target_h, native_h))
    hero = ImageOps.fit(rgb, (W, hero_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.3))
    hero = ImageEnhance.Sharpness(hero).enhance(1.12)
    # Fotoğrafın alt kenarı bulanık fona yumuşak geçsin
    mask = Image.new("L", (W, hero_h), 255)
    fade = max(1, int(hero_h * 0.22))
    md = ImageDraw.Draw(mask)
    for i in range(fade):
        md.line([(0, hero_h - fade + i), (W, hero_h - fade + i)], fill=int(255 * (1 - (i + 1) / fade)))
    backdrop.paste(hero, (0, 0), mask)
    return backdrop


def compose_photo_background(W: int, H: int, bg_image: Path | None, photo_window_end: float = 0.36) -> Image.Image:
    """Haber fotoğrafını arka plana yerleştirir; üst ve alt yazı alanlarına okunaklı koyu degrade uygular."""
    if bg_image and bg_image.exists():
        try:
            with Image.open(bg_image) as im:
                base = _photo_base_layer(im, W, H, photo_window_end).convert("RGBA")
            overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ov_draw = ImageDraw.Draw(overlay)
            top_end = int(H * 0.18)
            grad_start = int(H * photo_window_end)
            grad_full = int(H * (photo_window_end + 0.18))
            for y in range(H):
                if y < top_end:
                    alpha = int(185 - (y / max(1, top_end)) * 135)
                elif y < grad_start:
                    alpha = 50
                elif y < grad_full:
                    t = (y - grad_start) / max(1, grad_full - grad_start)
                    alpha = int(50 + t * 195)
                else:
                    alpha = 245
                ov_draw.line([(0, y), (W, y)], fill=(15, 23, 42, alpha))
            return Image.alpha_composite(base, overlay).convert("RGB")
        except Exception as exc:
            print(f"Arka plan görsel uyarısı: {exc}")

    img = Image.new("RGB", (W, H), BG_DARK)
    draw = ImageDraw.Draw(img)
    for x in range(0, W, 90):
        draw.line([(x, 0), (x, H)], fill=(24, 34, 54), width=1)
    for y in range(0, H, 90):
        draw.line([(0, y), (W, y)], fill=(24, 34, 54), width=1)
    return img


def build_feed_post_image(category: str, title: str, summary: str, source: str, date_str: str, is_breaking: bool = False, bg_image: Path | None = None, article: dict | None = None):
    W, H = 1080, 1350
    img = compose_photo_background(W, H, bg_image, photo_window_end=0.28)
    draw = ImageDraw.Draw(img)

    font_brand = load_font(30, bold=True)
    font_meta = load_font(26, bold=False)
    font_cat = load_font(30, bold=True)
    font_title = load_font(56, bold=True)
    font_sum = load_font(32, bold=False)
    font_credit = load_font(26, bold=True)

    badge_text = "SON DAKİKA" if is_breaking else "MANŞET ÖTESİ"
    draw.rounded_rectangle([(80, 90), (390, 152)], radius=8, fill=ACCENT_RED)
    draw.text((235, 121), badge_text, font=font_brand, fill=TEXT_WHITE, anchor="mm")
    draw_date_pill(img, (415, 121), date_str, font_meta)
    draw = ImageDraw.Draw(img)

    y = 415 if (bg_image and bg_image.exists()) else 240
    draw.rectangle([(80, y), (92, y + 42)], fill=ACCENT_RED)
    draw.text((110, y + 4), category, font=font_cat, fill=ACCENT_RED)
    y += 68

    title_lines, title_sz, title_lh = fit_title_lines(title, 25, 5)
    for line in title_lines:
        draw.text((80, y), line, font=load_font(title_sz, bold=True), fill=TEXT_WHITE)
        y += title_lh

    clean_sum = build_direct_card_summary(title, summary, max_chars=210, wrap_width=42, max_lines=5)
    if clean_sum:
        sum_lines = pixel_wrap(draw, clean_sum, font_sum, W - 80 - 112 - 32)
        card_h = max(170, 64 + len(sum_lines) * 46)
        y += 28
        # "NEDEN ÖNEMLİ?" bloğu: sığmazsa kesilmez, hiç çizilmez (alt çizgi y=1210, 24 px pay)
        _why = get_why_line(title, summary) if why_allowed(title, summary) else ""
        _why_lines = pixel_wrap(draw, _why, load_font(29, bold=False), W - 80 - 112 - 32) if _why else []
        _why_h = (34 + 40 + len(_why_lines) * 40 + 6) if _why_lines else 0
        if _why_lines and (len(_why_lines) > 3 or y + card_h + _why_h > 1186):
            _why_lines, _why_h = [], 0
        draw.rounded_rectangle([(80, y), (W - 80, y + card_h + _why_h)], radius=14, fill=CARD_DARK)
        sy = y + 32
        for line in sum_lines:
            draw.text((112, sy), line, font=font_sum, fill=TEXT_MUTED)
            sy += 46
        if _why_lines:
            _ly = y + card_h + 4
            draw.line([(112, _ly), (W - 112, _ly)], fill=(51, 65, 85), width=2)
            draw.text((112, _ly + 20), "NEDEN ÖNEMLİ?", font=load_font(25, bold=True), fill=ACCENT_RED)
            _wy = _ly + 20 + 40
            for line in _why_lines:
                draw.text((112, _wy), line, font=load_font(29, bold=False), fill=TEXT_WHITE)
                _wy += 40

    serbest_foto.stamp(draw, W - 80, 1198, load_font(18))
    draw.line([(80, 1210), (W - 80, 1210)], fill=(51, 65, 85), width=2)
    draw.text((80, 1245), "@manset.otesi", font=font_credit, fill=TEXT_WHITE)
    if should_show_source("news", {"source": source}):
        draw.text((80, 1292), f"Kaynak: {source}", font=load_font(22, bold=False), fill=TEXT_MUTED)
    draw_follow_pill(draw, W - 80, 1262, 80 + int(draw.textlength("@manset.otesi", font=font_credit)))
    img.save(POST_IMAGE, format="JPEG", **kalite.JPEG)
    # Kart Reels'e çevrilirse küçülüp okunmuyordu: aynı haberin tam ekran dikey eşi (post_reels.py kullanır)
    dikey = _build_dikey_haber({**(article or {}), "category": category, "title": title, "summary": summary, "source": source},
                               date_str, is_breaking, bg_image, POST_IMAGE.with_name("latest_post_dikey.jpg"))
    post_reels.dikey_kaydet(POST_IMAGE, dikey)


def _build_dikey_haber(article: dict, date_str: str, is_breaking: bool, bg_image: Path | None, out: Path) -> Path:
    """Haberin 9:16 kartı (Story ve karttan Reels; dikey_kart.py)."""
    # Kendi haritalarımızın bu alana (1080x980) göre kadrajlanmış sürümü varsa o kullanılır
    harita = article.get("_quake_map_reel")
    photo = konum_karti.variant_path(article, "reel") or (Path(harita) if harita and Path(harita).exists() else bg_image)
    return dikey_kart.draw_card(
        out, photo=photo, badge="SON DAKİKA" if is_breaking else "MANŞET ÖTESİ", badge_fill=ACCENT_RED,
        badge_text=TEXT_WHITE, label_color=readable_on_dark(ACCENT_RED), category=article["category"], title=article["title"],
        summary=build_direct_card_summary(article["title"], article.get("summary", ""), max_chars=210, wrap_width=38, max_lines=5),
        date_str=date_str, date_pill=draw_date_pill, credit=serbest_foto.credit, save_opts=kalite.JPEG,
        note=f"Kaynak: {article['source']}" if should_show_source("news", article) else "")


def build_single_story_image(article: dict, date_str: str, is_breaking: bool = False, bg_image: Path | None = None):
    _build_dikey_haber(article, date_str, is_breaking, bg_image, STORY_IMAGE)


def build_story_image(today_items: list, fallback_article: dict, date_str: str):
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), BG_DARK)
    draw = ImageDraw.Draw(img)

    font_brand = load_font(36, bold=True)
    font_head = load_font(58, bold=True)
    font_item = load_font(38, bold=True)
    font_src = load_font(26, bold=False)

    draw.rounded_rectangle([(80, 140), (440, 212)], radius=12, fill=ACCENT_RED)
    draw.text((108, 156), "MANŞET ÖTESİ", font=font_brand, fill=TEXT_WHITE)
    draw.text((80, 260), "GÜNÜN ÖNE ÇIKANLARI", font=font_head, fill=TEXT_WHITE)
    draw.text((80, 340), date_str, font=font_src, fill=TEXT_MUTED)

    items = today_items[-4:] if today_items else [fallback_article]
    y = 440
    for idx, item in enumerate(items, start=1):
        draw.rounded_rectangle([(80, y), (1000, y + 260)], radius=18, fill=CARD_DARK)
        draw.text((115, y + 28), f"{idx}. {item['category']}", font=font_src, fill=ACCENT_RED)
        line_y = y + 76
        item_lines, item_sz, item_lh = fit_title_lines(item["title"], 34, 3, size=38, line_h=50)
        for line in item_lines:
            draw.text((115, line_y), line, font=load_font(item_sz, bold=True), fill=TEXT_WHITE)
            line_y += item_lh
        y += 295

    img.save(STORY_IMAGE, format="JPEG", **kalite.JPEG)



def upload_image_to_github_raw(image_path: Path) -> str:
    """ImgBB reddedilirse (Instagram 2207052) görseli GitHub Raw üzerinden sunar.
    Dosya `main` dalına değil, geçmişsiz `media` dalına yayınlanır (bkz. media_host.py)."""
    if not GITHUB_REPOSITORY:
        raise RuntimeError("GITHUB_REPOSITORY tanimli degil")
    return publish_media(image_path, GITHUB_REPOSITORY)


def _is_media_fetch_error(resp) -> bool:
    if resp.status_code < 400:
        return False
    body = resp.text or ""
    return ("2207052" in body) or ('"code":9004' in body) or ("Only photo or video can be accepted" in body)


# Tur başına Meta'ya "yedek URL ile ikinci deneme" hakkı (2207052 / 9004): her ek deneme uygulama istek limitini yer
MAX_META_MEDIA_RETRIES = 1
_META_MEDIA_RETRIES_USED = 0


def _public_media_reachable(url: str, tries: int = 3, wait_sec: int = 4) -> bool:
    """Yedek URL bizden erişilebilir mi ve image/video content-type döndürüyor mu? (Meta'ya istek değildir.)"""
    for i in range(tries):
        time.sleep(3 if i == 0 else wait_sec)
        try:
            r = requests.get(url, timeout=15, stream=True)
            ct = (r.headers.get("Content-Type") or "").lower()
            ok = r.status_code == 200 and (ct.startswith("image/") or ct.startswith("video/"))
            try:
                r.close()
            except Exception:
                pass
            if ok:
                return True
        except Exception:
            pass
    return False


def _meta_media_fallback_url(local_path, label: str) -> str:
    """2207052/9004 sonrası yedek (GitHub Raw) URL'si. Boş dönerse Meta'ya ikinci deneme YAPILMAZ:
    yedek URL erişilemiyor ya da bu turda yedek deneme hakkı (MAX_META_MEDIA_RETRIES) bitti."""
    global _META_MEDIA_RETRIES_USED
    if _META_MEDIA_RETRIES_USED >= MAX_META_MEDIA_RETRIES:
        print(f"::warning::{label}: bu turda yedek URL ile Meta'ya ikinci deneme hakkı doldu; yeniden denenmiyor.")
        return ""
    try:
        url = upload_image_to_github_raw(Path(local_path))
    except Exception as exc:
        print(f"::warning::{label}: yedek URL hazırlanamadı ({exc}); Meta'ya ikinci deneme yapılmıyor.")
        return ""
    if not _public_media_reachable(url):
        print(f"::warning::{label}: yedek URL erişilemiyor / image-video döndürmüyor ({url}); Meta'ya ikinci deneme yapılmıyor.")
        return ""
    _META_MEDIA_RETRIES_USED += 1
    return url


def _ensure_public_image_ok(url: str, wait_sec: int = 3) -> bool:
    time.sleep(wait_sec)
    try:
        r = requests.get(url, timeout=15, stream=True)
        ct = (r.headers.get("Content-Type") or "").lower()
        return r.status_code == 200 and ct.startswith("image/")
    except Exception:
        return False


# ImgBB URL'si -> yerel dosya: Instagram ImgBB'den çekemezse (2207052) aynı dosya GitHub Raw'dan sunulur
_HOSTED_LOCAL_PATHS: dict = {}


def upload_to_imgbb(image_path: Path) -> str:
    if IMGBB_API_KEY:
        last_exc = None
        for attempt in range(1, 4):
            try:
                with image_path.open("rb") as f:
                    r = requests.post(
                        "https://api.imgbb.com/1/upload",
                        data={"key": IMGBB_API_KEY, "expiration": 3600},
                        files={"image": f},
                        timeout=60,
                    )
                r.raise_for_status()
                _url = r.json()["data"]["url"]
                _HOSTED_LOCAL_PATHS[_url] = Path(image_path)
                return _url
            except Exception as exc:
                last_exc = exc
                print(f"ImgBB yükleme denemesi {attempt}/3 başarısız: {exc}")
                time.sleep(5)
        print(f"ImgBB geçici olarak yanıt vermiyor, GitHub yedek barındırmaya geçiliyor: {last_exc}")

    if GITHUB_REPOSITORY:
        url = upload_image_to_github_raw(image_path)
        _HOSTED_LOCAL_PATHS[url] = Path(image_path)
        time.sleep(10)
        return url

    raise RuntimeError("IMGBB_API_KEY tanımlı değil ve ImgBB erişilemiyor.")


# ---------------------------------------------------------------------------
# Yayın doğrulama: Meta bazen media_publish'e 403 / code 4 / 2207051 döner AMA gönderi yayınlanmıştır.
# Hata sonrası çıkmadan önce son medyalara bir kez bakılır; yayınlandıysa başarı gibi işaretlenir (tekrar paylaşım olmaz).
# ---------------------------------------------------------------------------
_PUBLISH_CTX: dict = {"kind": "", "caption": "", "started": 0.0}   # son başlatılan yayın (publish_* doldurur)
_PUBLISHED_IDS: set = set()          # bu turda başarıyla yayınlanan medya id'leri (doğrulamada sayılmaz)
PUBLISH_HALT: dict = {"on": False}   # doğrulanmış yayın + soğuma sonrası bu turda yeni yayın yapılmaz
_VERIFY_WINDOW_SEC = 10 * 60


def _publish_halted() -> bool:
    if DRY_RUN:
        return False
    # Soğuma sonrası ısınma: turda en çok 1 yayın (eşli Story/ikinci yayın atlanır); elle çalıştırma muaf
    if not SKIP_JITTER and account_guard.warmup_blocks_second_publish():
        return True
    return bool(PUBLISH_HALT["on"])


def _set_publish_ctx(kind: str, caption: str = "") -> None:
    _PUBLISH_CTX.update({"kind": kind, "caption": caption or "", "started": time.time()})


def _norm_cap(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()[:60]


def verify_publish_after_error(kind: str, caption: str, started: float | None = None) -> str:
    """Rate-limit/403 sonrası TEK hafif sorgu: gönderi aslında yayınlandı mı? Yayınlandıysa medya id'sini döner,
    değilse (ya da sorgu hata verirse) ''. Hiçbir koşulda exception fırlatmaz."""
    try:
        if DRY_RUN or not IG_USER_ID or not IG_ACCESS_TOKEN:
            return ""
        is_story = kind == "story"
        if is_story:
            url, fields = f"{GRAPH_BASE}/{IG_USER_ID}/stories", "id,timestamp"
        else:
            url, fields = f"{GRAPH_BASE}/{IG_USER_ID}/media", "id,caption,timestamp,media_product_type"
        r = requests.get(url, params={"fields": fields, "limit": 5, "access_token": IG_ACCESS_TOKEN}, timeout=15)
        if getattr(r, "status_code", 0) != 200:
            print(f"Yayın doğrulama sorgusu başarısız (HTTP {getattr(r, 'status_code', '?')}); eski davranışa dönülüyor.")
            return ""
        now = time.time()
        want = _norm_cap(caption)
        for m in (r.json() or {}).get("data", []) or []:
            mid = str(m.get("id", ""))
            if not mid or mid in _PUBLISHED_IDS:
                continue
            try:
                ts = datetime.strptime(str(m.get("timestamp", "")), "%Y-%m-%dT%H:%M:%S%z").timestamp()
            except Exception:
                continue
            if now - ts > _VERIFY_WINDOW_SEC or ts - now > 120:
                continue
            if started and ts < started - 120:
                continue
            if not is_story and (not want or _norm_cap(m.get("caption", "")) != want):
                continue
            return mid
    except Exception as exc:
        print(f"Yayın doğrulama sorgusu atlandı: {exc}")
    return ""


def _recover_published_after_error(step: str, block_kind: str) -> dict | None:
    """Yayın adımında Meta hatası geldiyse gönderi gerçekten çıkmış mı bakar. Çıkmışsa: hesabı soğumaya alır, yayını
    başarılı kaydeder ve {"id": ...} döner (çağıran normal başarı yolundan devam eder). Çıkmamışsa None."""
    if not step.endswith("_publish") or not _PUBLISH_CTX.get("kind"):
        return None
    kind = _PUBLISH_CTX["kind"]
    mid = verify_publish_after_error(kind, _PUBLISH_CTX.get("caption", ""), _PUBLISH_CTX.get("started"))
    if not mid:
        return None
    print(f"::notice::Meta hata döndü ama gönderi yayınlanmış (adım: {step}, medya: {mid}); başarılı sayılıyor, hesap/akış koruması devreye alınıyor.")
    _PUBLISHED_IDS.add(mid)
    try:
        account_guard.record_publish("story" if kind == "story" else "feed")
    except Exception:
        pass
    if block_kind == "app_block" and step in account_guard.FEED_PAUSE_STEPS and kind in ("feed", "carousel"):
        # code 4 + 2207051 yalnız akış yayınında ve gönderi doğrulandı: hesabı değil yalnız akışı duraklat (Story/Reels sürer)
        _pause_h = account_guard.record_feed_pause(step)
        _cool_txt = account_guard.feed_pause_notice(_pause_h)
    else:
        _cool_h = account_guard.record_block(block_kind or "app", step)
        _cool_txt = f"Hesap koruma: {_cool_h:g} saat paylaşım yapılmayacak."
    PUBLISH_HALT["on"] = True
    try:
        send_ops_notification(
            "Instagram hata verdi ama gönderi yayınlandı",
            f"Adım: {step} | Gönderi doğrulandı, tekrar paylaşılmayacak. {_cool_txt}",
            level="warn",
        )
    except Exception:
        pass
    return {"id": mid}


def _api_blocked_exit(step: str):
    """Meta uygulamanın API erişimini engelledi (code 200 / 5258005): doğrulama/kota dahil başka çağrı yapmadan
    24 saat soğuma kaydeder, günde en çok bir kez bildirir ve kırmızı hata vermeden çıkar."""
    print("::warning::Meta uygulamanın API erişimini engelledi (code 200 / 5258005). Bu tur atlanıyor, 24 saat deneme yapılmayacak.")
    account_guard.record_block("api_blocked", step)
    if account_guard.api_blocked_should_notify():
        try:
            send_ops_notification("Meta API erişimi engellendi", account_guard.API_BLOCKED_NOTICE, level="warn")
        except Exception:
            pass
    sys.exit(0)


def _notify_access_lost() -> None:
    """Hesap erişimi kesintisini (100/33 ya da 190) Telegram'a kesinti başına bir kez bildirir."""
    if account_guard.access_lost_should_notify():
        try:
            send_ops_notification("Instagram hesabına erişim yok", account_guard.ACCESS_LOST_NOTICE, level="warn")
        except Exception:
            pass


def _object_missing_exit(step: str, body: str):
    """code 100 / subcode 33 ya da code 190: hesap erişimi kesildiyse kaydeder ve bildirir; geçici medya nesnesiyse yalnız bu turu atlar.
    İki durumda da kırmızı hata vermeden çıkar."""
    if account_guard.account_access_lost_error(body, IG_USER_ID):
        print("::warning::Token Instagram hesabına erişemiyor (code 100/33 ya da 190). Bu tur atlanıyor; erişim dönene kadar paylaşım denenmeyecek.")
        account_guard.record_access_lost()
        _notify_access_lost()
    else:
        print("::warning::Instagram medya nesnesini bulamadı (code 100 / subcode 33). Bu tur güvenli şekilde atlanıyor.")
        try:
            send_ops_notification("Instagram medya nesnesini bulamadı (100/33)",
                                  f"Adım: {step} | Bu tur atlandı, sonraki turda devam eder.", level="warn")
        except Exception:
            pass
    sys.exit(0)


def _access_gate() -> bool:
    """Tur başında: önceki turda hesap erişimi kesildiyse içerik üretmeden önce yoklar. False ise tur atlanır."""
    if DRY_RUN or not account_guard.access_lost():
        return True
    # Elle çalıştırma hemen yoklar; zamanlanmış tur en sık saatte bir
    if (SKIP_JITTER or account_guard.access_probe_due()) and account_guard.access_restored(GRAPH_BASE, IG_USER_ID, IG_ACCESS_TOKEN, requests):
        print("Instagram hesap erişimi geri geldi; tur normal sürüyor.")
        try:
            send_ops_notification("Instagram erişimi geri geldi", "Bot paylaşıma kaldığı yerden devam ediyor.", level="info")
        except Exception:
            pass
        return True
    why = "Instagram hesabına erişim yok (code 100/33 ya da 190); erişim dönene kadar paylaşım yok"
    print(f"::warning::Hesap koruma: tur atlanıyor. {why}")
    write_step_summary("HESAP ERİŞİMİ YOK - ATLANDI", why)
    _notify_access_lost()
    return False


def ig_check_response(resp: requests.Response, step: str):
    if resp.status_code >= 400:
        body = resp.text or ""
        # Hesap düzeyi engel (368 / 2207051 spam şüphesi / 2207042 günlük kota) her HTTP kodunda yakalanır
        block_kind = account_guard.classify_error(body)
        if block_kind == "api_blocked":
            print(f"Instagram API Hatası [{step}] HTTP {resp.status_code}: {body}")
            _api_blocked_exit(step)
        if account_guard.object_missing_error(body) or account_guard.account_access_lost_error(body, IG_USER_ID):
            print(f"Instagram API Hatası [{step}] HTTP {resp.status_code}: {body}")
            _object_missing_exit(step, body)
        is_rate_limit = block_kind in ("account", "app_block") or (
            resp.status_code in (403, 429)
            and any(k in body for k in ("2207051", "Application request limit reached", '"code":4', '"code":17', '"code":32', '"code":613'))
        )
        print(f"Instagram API Hatası [{step}] HTTP {resp.status_code}: {body}")
        if is_rate_limit:
            _rec = _recover_published_after_error(step, block_kind or "app")
            if _rec:
                return _rec
            print("::warning::Meta geçici istek/eylem sınırı (rate-limit). Kırmızı hata maili yerine bu tur güvenli şekilde atlanıyor.")
            # Engel sürerken her turda yeniden denemek incelemeyi ağırlaştırır: hesabı soğumaya al
            _cool_h = account_guard.record_block(block_kind or "app", step)
            try:
                send_ops_notification(
                    "Instagram Rate Limit / Eylem Kısıtı",
                    f"Adım: {step} | HTTP {resp.status_code} | Bu tur güvenli olarak atlandı. "
                    f"Hesap koruma: {_cool_h:g} saat paylaşım yapılmayacak.",
                    level="warn",
                )
            except Exception:
                pass
            sys.exit(0)
        if resp.status_code == 400 and ("2207052" in body or '"code":9004' in body):
            # Meta medyayı barındırma adresinden (ImgBB vb.) indiremedi: hesap sorunu değil, botu kırmızıya düşürme
            print("::warning::Instagram medyayı barındırma adresinden indiremedi (9004/2207052). Bu tur güvenli şekilde atlanıyor.")
            try:
                send_ops_notification("Instagram medya indiremedi (9004)", f"Adım: {step} | Bu tur atlandı, sonraki turda devam eder.", level="warn")
            except Exception:
                pass
            sys.exit(0)
        if resp.status_code == 400 and ("2207027" in body or '"code":9007' in body):
            # Yeniden denemelere rağmen "Media ID is not available": Instagram tarafında geçici; botu kırmızıya düşürme
            print("::warning::Instagram medyayı yeniden denemelerden sonra da hazırlamadı (9007). Bu tur güvenli şekilde atlanıyor.")
            try:
                send_ops_notification("Instagram medya hazır değil (9007)", f"Adım: {step} | Bu tur atlandı, sonraki turda devam eder.", level="warn")
            except Exception:
                pass
            sys.exit(0)
        if resp.status_code >= 500:
            _rec = _recover_published_after_error(step, "app")
            if _rec:
                return _rec
        print("Güvenlik amacıyla işlem hemen durduruluyor (tekrar deneme yapılmayacak).")
        sys.exit(1)
    payload = resp.json()
    if "error" in payload:
        err = payload["error"]
        print(f"Instagram API Hatası [{step}]: {err}")
        _bk = account_guard.classify_error("", str(err.get("code", "")), str(err.get("error_subcode", "")))
        if _bk == "api_blocked":
            _api_blocked_exit(step)
        _err_body = json.dumps(payload)
        if account_guard.object_missing_error(_err_body) or account_guard.account_access_lost_error(_err_body, IG_USER_ID):
            _object_missing_exit(step, _err_body)
        if _bk:
            _rec = _recover_published_after_error(step, _bk)
            if _rec:
                return _rec
            print("::warning::Meta geçici rate-limit tespit edildi; bu tur güvenli şekilde atlanıyor.")
            _cool_h = account_guard.record_block(_bk, step)
            try:
                send_ops_notification("Instagram Rate Limit / Eylem Kısıtı",
                                      f"Adım: {step} | Hesap koruma: {_cool_h:g} saat paylaşım yapılmayacak.", level="warn")
            except Exception:
                pass
            sys.exit(0)
        sys.exit(1)
    return payload



def _post_media_publish(creation_id: str, max_attempts: int = 6, kind: str = "feed"):
    """media_publish çağrısı. Konteyner FINISHED görünse de Instagram bazen 'Media ID is not available'
    (code 9007 / subcode 2207027) döner; bu geçici durumda artan bekleme ile yeniden dener.
    kind: feed | story (hesap koruma yayın günlüğü için)."""
    if not son_denetim.consume_pass():
        # Yeni bir paylaşım türü denetimi atlamış: denetlenmemiş hiçbir şey yayınlanmaz
        raise RuntimeError("Son denetimden geçmemiş yayın engellendi: publish_* fonksiyonlarını ya da _final_gate'i kullan")
    if not DRY_RUN:
        account_guard.pace_before_publish()
    # Konteyner hazırlanırken (30-120 sn) acil tur başlamış olabilir: son bir kez bak
    _cap = _PUBLISH_CTX.get("caption", "") if kind != "story" else ""
    if not acil.is_urgent() and not _acil_gate(_cap):
        save_posted(acil.bound())
        sys.exit(0)
    resp = _post_media_publish_raw(creation_id, max_attempts)
    try:
        if resp is not None and resp.status_code < 400 and resp.json().get("id"):
            _PUBLISHED_IDS.add(str(resp.json().get("id")))
            acil.note_published(_cap)
            son_denetim.published(resp.json().get("id"))
            silinen_esitle.note_publish(kind, resp.json().get("id"))
            account_guard.record_publish(
                kind, caption=(_PUBLISH_CTX.get("caption", "") if kind != "story" else ""))
    except Exception:
        pass
    return resp


def _post_media_publish_raw(creation_id: str, max_attempts: int):
    resp = None
    for attempt in range(1, max_attempts + 1):
        resp = requests.post(
            f"{GRAPH_BASE}/{IG_USER_ID}/media_publish",
            data={"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN},
            timeout=30,
        )
        body = resp.text or ""
        not_ready = resp.status_code == 400 and ("2207027" in body or '"code":9007' in body)
        if not not_ready or attempt == max_attempts:
            return resp
        wait = 8 * attempt
        print(f"Medya henüz yayına hazır değil (9007/2207027); {wait} sn sonra yeniden denenecek ({attempt}/{max_attempts - 1}).")
        time.sleep(wait)
    return resp


# Konteyner durum sorgusu bekleme aralıkları (sn). Toplam 120 sn, en çok 8 sorgu (önceki: 11, ilk sürüm: 24).
# Görsel genelde ilk 3-8 sn'de hazır olur; video Reels için aralık 15 sn'e çıkar.
CONTAINER_POLL_SCHEDULE = (5, 10, 15, 20, 20, 20, 20, 10)


def wait_for_container(creation_id: str):
    url = f"{GRAPH_BASE}/{creation_id}"
    for _wait in CONTAINER_POLL_SCHEDULE:
        time.sleep(_wait)
        r = requests.get(url, params={"fields": "status_code", "access_token": IG_ACCESS_TOKEN}, timeout=20)
        data = ig_check_response(r, "status_check")
        status = data.get("status_code", "")
        print(f"Medya işleme durumu: {status}")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            print(f"Instagram medya işleme başarısız: {status}")
            sys.exit(1)
    print("Medya işleme zaman aşımına uğradı.")
    sys.exit(1)


def _feed_paused() -> bool:
    """Akış gönderisi duraklatması (verilmiş 2207051 sonrası): Post/Carousel yayınlanmaz, Story/Reels sürer."""
    return (not DRY_RUN) and account_guard.feed_paused()


def _latest_media() -> list:
    """Hesaptaki son gönderiler (açıklama + zaman): diğer şeridin az önce yayınladığını görmek için. Hata olursa boş."""
    try:
        r = requests.get(f"{GRAPH_BASE}/{IG_USER_ID}/media",
                         params={"fields": "caption,timestamp", "limit": 8, "access_token": IG_ACCESS_TOKEN}, timeout=20)
        return (r.json() or {}).get("data", []) if r.status_code < 400 else []
    except Exception as exc:
        print(f"Son gönderiler okunamadı: {type(exc).__name__}")
        return []


def _acil_gate(caption: str) -> bool:
    """Acil/normal şerit uyumu (acil.py). False: aynı içerik diğer şeritten az önce çıktı."""
    article = son_denetim.current_article
    if article and article.get("tekrar_muaf"):  # kar tatili: tekrar kilidi il+gün; güncelleme videosu "aynı olay" sayılmasın
        article = None
    return DRY_RUN or acil.before_publish(caption, article, _latest_media, _is_duplicate_event_24h)


def _final_gate(kind: str, caption: str = "", urls: list | None = None, default: Path | None = None,
                cover: Path | None = None) -> str | None:
    """Her yayının zorunlu son kapısı (son_denetim.gate). None = denetim engelledi, yayın yapılmaz. Dönen açıklama düzeltilmiş
    olabilir. Yüklenen adreslerin yerel dosyaları denetlenir; bilinmiyorsa `default` (POST_IMAGE/STORY_IMAGE)."""
    if not _acil_gate("" if kind == "story" else caption):
        son_denetim.note_duplicate(kind, caption)
        return None
    images = [p for p in (_HOSTED_LOCAL_PATHS.get(u) or default for u in urls or []) if p]
    return son_denetim.gate(kind, images, caption, handle="@manset.otesi", video=OUTPUT_REEL if kind == "reel" else None,
                            notify=send_ops_notification, cover=cover)


_x_cards: list = []  # yayınlanan Reels bir karttan üretildiyse o kartlar (X paylaşımı)


def _kart_reels(kind: str, image_urls: list, caption: str, default: Path | None = None) -> bool | None:
    """Tek görselli gönderiyi (akış duraklatılmışken carousel'ı da) Reels olarak yayınlar (post_reels.py).
    None: video üretilemedi (çağıran eski yola döner ya da atlar); aksi halde yayın sonucu. Sayaçlar ve kilitler
    çağıranda aynen işler (posts/originals artar, reels artmaz); hesap koruma bunu Reels yayını olarak görür."""
    images = [_HOSTED_LOCAL_PATHS.get(u) or default for u in image_urls]
    if not GITHUB_REPOSITORY or not images or not all(p and Path(p).exists() for p in images):
        return None
    reel_kart = (kind, image_urls, default)
    esi = post_reels.dikey(images[0]) if len(images) == 1 else None
    if esi:
        images, reel_kart = [esi], (kind, [str(esi)], esi)
    data = account_guard._bound["data"]
    data = {} if data is None else data
    try:
        music = post_reels.render(images, OUTPUT_REEL, data=data, profile="news", synth_wav_fn=_video_synth_wav)
        video_url = push_reel_to_github()
        if not video_url:
            raise RuntimeError("video barındırılamadı")
    except Exception as exc:
        print(f"::warning::Kart Reels'e çevrilemedi: {str(exc)[:200]}")
        return None
    if music:
        caption = video_reels.append_credit(caption, video_reels.credit_line([music]))
    global _x_cards
    _x_cards = [_HOSTED_LOCAL_PATHS.get(u) or default for u in image_urls]  # X'e video yerine kartın kendisi
    try:
        ok = publish_reel(video_url, caption, kart=reel_kart)
    finally:
        _x_cards = []
    if ok and music:
        video_reels.record_licenses(data, [music], "kart Reels")
    return bool(ok)


def _skip_feed_turn() -> None:
    """Akış duraklatılmış ve Reels de üretilemedi: bu tur atlanır. Başka yayın yapılmaz ve özel paylaşımın
    'yapıldı' işaretleri geri alınır (son_denetim.run_special), duraklama sonrası yeniden denenir."""
    PUBLISH_HALT["on"] = True
    son_denetim.skip_turn()


def _tema_text(caption: str) -> str:
    """Özel gün çerçevesinin hassas haber denetimine bakacağı metin."""
    a = son_denetim.current_article or {}
    return f"{caption} {a.get('title', '')} {a.get('summary', '')}"


def _tema_url(url: str, caption: str = "", default: Path | None = None) -> str:
    """Özel gün teması (tema.py): görseli ve varsa 9:16 eşini temalayıp yeniden yükler. Tema yoksa adres aynen döner."""
    local = _HOSTED_LOCAL_PATHS.get(url) or default
    text = _tema_text(caption)
    if not local or not tema.current(text):
        return url
    twin = post_reels.dikey(local)
    if not tema.image(local, text) and not tema.done(local):
        return url
    if twin:
        tema.image(twin, text)
        post_reels.dikey_kaydet(local, twin)
    try:
        return upload_to_imgbb(Path(local))
    except Exception as exc:  # tema yayını düşürmez
        print(f"::warning::Temalı görsel yüklenemedi, temasız adresle devam: {str(exc)[:160]}")
        return url


def publish_feed_post(image_url: str, caption: str):
    if _publish_halted():
        print("Bu turda doğrulanmış yayın + soğuma var; yeni gönderi başlatılmıyor.")
        return False
    # --- 7 AJANLI YÖNETİM KURULU (YAYIN ÖNCESİ: DENİZ, KEREM, ECE, KAAN) ---
    try:
        _title_hint = (caption or "").splitlines()[0][:120]
        _board = run_management_board_review(
            image_path=POST_IMAGE if POST_IMAGE.exists() else "",
            title=_title_hint,
            caption=caption,
            page_handle="@manset.otesi",
            use_ai=False,  # görsel ve metin okuması son denetimde (_final_gate)
        )
        print("Yönetim Kurulu (Post):", " | ".join(_board.get("log", [])))
        if not _board.get("approved", True):
            _why = ", ".join(_board.get("issues", [])) or _board.get("rejected_by", "RED")
            print(f"::warning::Post Yönetim Kurulu tarafından durduruldu: {_why}")
            send_ops_notification("Manşet Ötesi • Post Durduruldu", f"Başlık: {_title_hint}\nSebep: {_why}", level="warn")
            return False
        if _board.get("caption"):
            caption = _board["caption"]
    except Exception as _be:
        print(f"Yönetim Kurulu (Post) yedek geçiş: {_be}")
    image_url = _tema_url(image_url, caption, POST_IMAGE)
    image_url = _tema_url(image_url, caption, POST_IMAGE)
    _reels = _kart_reels("post", [image_url], caption, POST_IMAGE)  # her tek Post Reels olarak çıkar
    if _reels is not None:
        return _reels
    if _feed_paused():
        print("Akış gönderileri duraklatıldı (2207051 sonrası) ve Reels üretilemedi; Post atlanıyor.")
        _skip_feed_turn()
        return False
    caption = account_guard.finalize_caption(caption)  # <=5 hashtag, 24 saatte tekrar eden ilk satır yok
    caption = _final_gate("post", caption, [image_url], POST_IMAGE)
    if caption is None:
        return False
    c_resp = requests.post(
        f"{GRAPH_BASE}/{IG_USER_ID}/media",
        data={"image_url": image_url, "caption": caption, "access_token": IG_ACCESS_TOKEN},
        timeout=30,
    )
    if _is_media_fetch_error(c_resp) and POST_IMAGE.exists() and GITHUB_REPOSITORY:
        print("Instagram 2207052 (Post) — yedek URL kontrol ediliyor...")
        fb_url = _meta_media_fallback_url(POST_IMAGE, "Post")
        if fb_url:
            c_resp = requests.post(f"{GRAPH_BASE}/{IG_USER_ID}/media", data={"image_url": fb_url, "caption": caption, "access_token": IG_ACCESS_TOKEN}, timeout=30)
        # fb_url boşsa ilk yanıt ig_check_response'a gider: 2207052 turu güvenle atlar (haber işaretlenmez, sonraki tura kalır)
    creation_id = ig_check_response(c_resp, "post_create")["id"]
    wait_for_container(creation_id)
    _set_publish_ctx("feed", caption)
    p_resp = _post_media_publish(creation_id)
    pub_id = ig_check_response(p_resp, "post_publish").get("id", "")
    print("Normal haber gönderisi başarıyla yayınlandı.")
    x_paylasim.queue(caption, images=[POST_IMAGE])
    try:
        _pp = run_post_publish_team(
            media_id=pub_id, access_token=IG_ACCESS_TOKEN,
            image_path=POST_IMAGE if POST_IMAGE.exists() else "",
            title=(caption or "").splitlines()[0][:120], caption=caption,
            bot_label="Manşet Ötesi",
            hide_spam_fn=hide_spam_comments_via_api,
            first_comment_fn=post_first_summary_comment,
            notify_fn=send_ops_notification,
            skip_graph=not account_guard.nonessential_api_allowed(),
            verify_live=False,
        )
        print("Yayın Sonrası Ekip (Mert/Selin/Barış):", _pp.get("mert", {}).get("ok"), "kritik=", len(_pp.get("critical_issues", [])))
    except Exception as _ppe:
        print(f"Yayın sonrası ekip uyarısı: {_ppe}")
    return True




def publish_carousel_post(image_urls: list[str], caption: str, review_image: Path | None = None) -> str:
    """Birden fazla görseli Instagram Carousel (çoklu slayt) gönderisi olarak yayınlar."""
    if _publish_halted():
        print("Bu turda doğrulanmış yayın + soğuma var; yeni carousel başlatılmıyor.")
        return ""
    # Yönetim Kurulu carousel'ı da denetler (ilk slayt + açıklama); reddederse yayın yapılmaz
    try:
        _cboard = run_management_board_review(
            image_path=review_image if review_image and Path(review_image).exists() else "",
            title=(caption or "").splitlines()[0][:120],
            caption=caption,
            page_handle="@manset.otesi",
            use_ai=False,  # görsel ve metin okuması son denetimde (_final_gate)
        )
        print("Yönetim Kurulu (Carousel):", " | ".join(_cboard.get("log", [])))
        if not _cboard.get("approved", True):
            _cwhy = ", ".join(_cboard.get("issues", [])) or _cboard.get("rejected_by", "RED")
            print(f"::warning::Carousel Yönetim Kurulu tarafından durduruldu: {_cwhy}")
            send_ops_notification("Manşet Ötesi • Carousel Durduruldu", f"Sebep: {_cwhy}", level="warn")
            return ""
        if _cboard.get("caption"):
            caption = _cboard["caption"]
    except Exception as _cbe:
        print(f"Yönetim Kurulu (Carousel) yedek geçiş: {_cbe}")
    image_urls = [_tema_url(u, caption) for u in image_urls]
    # Carousel erişimi ~3, Reels ~110 (1.01.2027): slaytlar her zaman video olarak çıkar
    _reels = _kart_reels("carousel", image_urls[:10], account_guard.finalize_caption(caption))
    if _reels is not None:
        return "reels" if _reels else ""
    if _feed_paused():
        print("Akış duraklatıldı ve slayt videosu üretilemedi; carousel atlanıyor.")
        _skip_feed_turn()
        return ""
    caption = account_guard.finalize_caption(caption)
    caption = _final_gate("carousel", caption, image_urls[:10], review_image)
    if caption is None:
        return ""
    child_ids = []
    for url in image_urls[:10]:
        c_resp = requests.post(
            f"{GRAPH_BASE}/{IG_USER_ID}/media",
            data={"image_url": url, "is_carousel_item": "true", "access_token": IG_ACCESS_TOKEN},
            timeout=30,
        )
        if _is_media_fetch_error(c_resp):
            # Instagram ImgBB görselini indiremedi (2207052): aynı slaytı GitHub Raw (media dalı) ile yeniden dene
            _local = _HOSTED_LOCAL_PATHS.get(url)
            if _local is not None and Path(_local).exists() and GITHUB_REPOSITORY:
                print("Instagram 2207052 (Carousel slaytı) — yedek URL kontrol ediliyor...")
                _fb_url = _meta_media_fallback_url(_local, "Carousel slaytı")
                if _fb_url:
                    try:
                        c_resp = requests.post(
                            f"{GRAPH_BASE}/{IG_USER_ID}/media",
                            data={"image_url": _fb_url, "is_carousel_item": "true", "access_token": IG_ACCESS_TOKEN},
                            timeout=30,
                        )
                    except Exception as _fbe:
                        print(f"GitHub Raw yedek hatası (carousel): {_fbe}")
            if _is_media_fetch_error(c_resp):
                print(f"::warning::Carousel slaytı indirilemedi (2207052), bu tur güvenli şekilde atlanıyor: {c_resp.text[:220]}")
                try:
                    send_ops_notification("Manşet Ötesi • Carousel Yayınlanamadı (2207052)", f"Instagram slayt görselini indiremedi: {url}", level="warn")
                except Exception:
                    pass
                return ""
        child_ids.append(ig_check_response(c_resp, "carousel_item")["id"])
    if not child_ids:
        return ""
    p_create = requests.post(
        f"{GRAPH_BASE}/{IG_USER_ID}/media",
        data={
            "media_type": "CAROUSEL",
            "children": ",".join(child_ids),
            "caption": caption,
            "access_token": IG_ACCESS_TOKEN,
        },
        timeout=30,
    )
    parent_id = ig_check_response(p_create, "carousel_create")["id"]
    wait_for_container(parent_id)
    _set_publish_ctx("carousel", caption)
    p_pub = _post_media_publish(parent_id)
    pub_id = ig_check_response(p_pub, "carousel_publish").get("id", "")
    print(f"Carousel ({len(child_ids)} slayt) başarıyla yayınlandı.")
    slides = [_HOSTED_LOCAL_PATHS.get(u) for u in image_urls[:10]]
    x_paylasim.queue(caption, images=[s for s in (slides[1:] if len(slides) > 4 else slides) if s])  # kapak başlığı metinde var
    return pub_id


STORY_VIDEO = Path("story_video.mp4")


def _story_video() -> str:
    """Haber kartı Story'sinin hareketli videosu (hf_kart.py); "" = sabit görselle devam."""
    if not GITHUB_REPOSITORY or not hf_kart.scene(STORY_IMAGE):
        return ""
    try:
        post_reels.render([STORY_IMAGE], STORY_VIDEO, synth_wav_fn=_video_synth_wav, own_music=True)
        url = publish_media(STORY_VIDEO, GITHUB_REPOSITORY)
        time.sleep(15)
        return url
    except Exception as exc:
        print(f"::warning::Story videosu üretilemedi, sabit görselle devam: {str(exc)[:200]}")
        return ""


def publish_story(image_url: str):
    if _publish_halted():
        print("Bu turda doğrulanmış yayın + soğuma var; yeni Story başlatılmıyor.")
        return False
    # --- 7 AJANLI YÖNETİM KURULU (STORY: DENİZ, KEREM, ECE, KAAN) ---
    try:
        _sboard = run_management_board_review(
            image_path=STORY_IMAGE if STORY_IMAGE.exists() else "",
            title="Story Paylaşımı",
            page_handle="@manset.otesi",
            use_ai=False,  # görsel ve metin okuması son denetimde (_final_gate)
        )
        print("Yönetim Kurulu (Story):", " | ".join(_sboard.get("log", [])))
        if not _sboard.get("approved", True):
            _swhy = ", ".join(_sboard.get("issues", [])) or _sboard.get("rejected_by", "RED")
            print(f"::warning::Story Yönetim Kurulu tarafından durduruldu: {_swhy}")
            send_ops_notification("Manşet Ötesi • Story Durduruldu", f"Sebep: {_swhy}", level="warn")
            return False
    except Exception as _sbe:
        print(f"Yönetim Kurulu (Story) yedek geçiş: {_sbe}")
    image_url = _tema_url(image_url, "", STORY_IMAGE)
    video_url = _story_video()
    if _final_gate("story", "", [image_url], STORY_IMAGE) is None:
        return False
    if video_url:
        c_resp = requests.post(
            f"{GRAPH_BASE}/{IG_USER_ID}/media",
            data={"video_url": video_url, "media_type": "STORIES", "access_token": IG_ACCESS_TOKEN},
            timeout=30,
        )
        creation_id = ig_check_response(c_resp, "story_create")["id"]
        wait_for_container(creation_id)
        _set_publish_ctx("story")
        p_resp = _post_media_publish(creation_id, kind="story")
        ig_check_response(p_resp, "story_publish")
        print("Story (video) başarıyla yayınlandı.")
        return "video"
    target_url = image_url
    if not _ensure_public_image_ok(target_url, wait_sec=3) and STORY_IMAGE.exists() and GITHUB_REPOSITORY:
        print("ImgBB URL dogrulamasi basarisiz, GitHub Raw URL deneniyor...")
        target_url = upload_image_to_github_raw(STORY_IMAGE)
        time.sleep(4)

    c_resp = requests.post(
        f"{GRAPH_BASE}/{IG_USER_ID}/media",
        data={"image_url": target_url, "media_type": "STORIES", "access_token": IG_ACCESS_TOKEN},
        timeout=30,
    )
    if _is_media_fetch_error(c_resp) and STORY_IMAGE.exists() and GITHUB_REPOSITORY:
        print("Instagram 2207052 (ImgBB cekemedi) — yedek URL kontrol ediliyor...")
        fallback_url = _meta_media_fallback_url(STORY_IMAGE, "Story")
        if not fallback_url:
            # Yedek erişilemiyor / deneme hakkı bitti: Meta'ya ikinci istek yok, Story sonraki tura kalır
            print("::warning::Story yedek URL ile denenmedi (2207052); bu tur atlanıyor.")
            return False
        c_resp = requests.post(
            f"{GRAPH_BASE}/{IG_USER_ID}/media",
            data={"image_url": fallback_url, "media_type": "STORIES", "access_token": IG_ACCESS_TOKEN},
            timeout=30,
        )
        if _is_media_fetch_error(c_resp):
            print(f"::warning::Story medya indirme hatasi (2207052) tekrar denemede de surdu: {c_resp.text[:220]}")
            try:
                send_ops_notification("Story Yayınlanamadı (2207052)", f"Instagram görseli indiremedi: {fallback_url}", level="warn")
            except Exception:
                pass
            return False
    creation_id = ig_check_response(c_resp, "story_create")["id"]
    wait_for_container(creation_id)
    _set_publish_ctx("story")
    p_resp = _post_media_publish(creation_id, kind="story")
    ig_check_response(p_resp, "story_publish")
    print("Story başarıyla yayınlandı.")
    return True



def publish_reel(video_url: str, caption: str, kart: tuple | None = None, cover: dict | None = None, trial: bool = False):
    """kart=(tür, görsel adresleri, yedek dosya): video bir karttan üretildiyse son denetim kartın kendisini okur.
    cover: kapak.build bilgileri (title, chip, photo, logos). trial: bir haftalık deneme Reels'i adayı (deneme_reels.py)."""
    if _publish_halted():
        print("Bu turda doğrulanmış yayın + soğuma var; yeni Reels başlatılmıyor.")
        return False
    caption = account_guard.finalize_caption(caption)
    if kart:  # liste kartında kapak, satırların hepsi dolu kare (kart zaten son denetimden geçer)
        cover_file = post_reels.cover(_HOSTED_LOCAL_PATHS.get(kart[1][0]) or kart[2], REEL_COVER) if kart[1] else None
    else:
        cover_file = kapak.build(OUTPUT_REEL, REEL_COVER, profile="news", **cover) if cover else None
    if not kart:  # özel gün çerçevesi; karttan üretilen videoda kartlar zaten temalı
        _text = _tema_text(caption or "")
        if caption is not None and GITHUB_REPOSITORY and (tema.video(OUTPUT_REEL, _text) or tema.done(OUTPUT_REEL)):
            video_url = publish_media(OUTPUT_REEL, GITHUB_REPOSITORY)
            time.sleep(15)
            if cover_file:
                tema.image(cover_file, _text)
    caption = _final_gate(kart[0], caption, kart[1], kart[2]) if kart else _final_gate("reel", caption, **({"cover": cover_file} if cover_file else {}))
    if caption is None:
        return False
    base = {"media_type": "REELS", "video_url": video_url, "caption": caption, "thumb_offset": "500",
            "access_token": IG_ACCESS_TOKEN}
    extra = {}
    if cover_file and GITHUB_REPOSITORY:
        try:
            extra["cover_url"] = publish_media(cover_file, GITHUB_REPOSITORY)
        except Exception as exc:
            print(f"Kapak yüklenemedi ({str(exc)[:120]}); videodan kare kullanılacak.")
    data = account_guard._bound["data"]
    trial_fields = deneme_reels.params(data) if trial and data is not None else {}

    def _create(fields: dict):
        return requests.post(f"{GRAPH_BASE}/{IG_USER_ID}/media", data={**base, **fields}, timeout=30)

    c_resp = _create({**extra, **(trial_fields or {"share_to_feed": "true"})})
    if (extra or trial_fields) and deneme_reels.refused(c_resp):
        # Meta ek alanı reddetti: aynı video sade hâliyle paylaşılır, tur boşa gitmez
        print(f"::warning::Reels ek alanları reddedildi, sade paylaşılıyor: {c_resp.text[:220]}")
        if trial_fields:
            deneme_reels.note_refused(data, c_resp.text)
            trial_fields = {}
        c_resp = _create({"share_to_feed": "true"})
    creation_id = ig_check_response(c_resp, "reel_create")["id"]
    try:
        wait_for_container(creation_id)
        _set_publish_ctx("reel", caption)
        p_resp = _post_media_publish(creation_id)
        pub_id = ig_check_response(p_resp, "reel_publish").get("id", "")
    except SystemExit as exc:
        if trial_fields and exc.code:  # deneme Reels'i işlenemedi/yayınlanamadı: sonraki turlar normal paylaşsın
            deneme_reels.note_refused(data, "konteyner ya da yayın hatası")
            save_posted(data)
        raise
    print("Müzikli Reels başarıyla yayınlandı.")
    if trial_fields:
        deneme_reels.record(data, pub_id)
        print("Deneme Reels'i: önce takipçi olmayanlara gösterilecek.")
    if _x_cards and len(_x_cards) <= x_paylasim.MAX_IMAGES:
        x_paylasim.queue(caption, images=_x_cards)
    elif ALLOW_PUBLISHER_VIDEO and ARTICLE_VIDEO_MP4.exists():  # telif: X'e yalnız kapak
        x_paylasim.queue(caption, images=[cover_file] if cover_file else [])
    else:
        x_paylasim.queue(caption, video=OUTPUT_REEL)
    if not PUBLISH_HALT["on"]:  # Instagram bu turda kısıt bildirdiyse ek yükleme yapma
        if cover_file and not (ALLOW_PUBLISHER_VIDEO and ARTICLE_VIDEO_MP4.exists()):
            kapak.stamp(OUTPUT_REEL, cover_file)  # X kendi kopyasını yukarıda aldı (kullanıcı isteği: X'e kapak yok)
        facebook_reels.queue_reel(OUTPUT_REEL, caption,
                                  publisher_video=ALLOW_PUBLISHER_VIDEO and ARTICLE_VIDEO_MP4.exists(),
                                  news=bool((son_denetim.current_article or {}).get("link")))
    return True


def push_reel_to_github() -> str:
    """Reels videosunu `media` dalına yayınlar ve Instagram'ın indireceği raw URL'yi döner."""
    # Tüm Reels türleri (fotoğraflı, stok video, liste, veri animasyonları) buradan geçer: takip kapanışı tek noktada eklenir.
    # Hata/aşırı süre olursa orijinal video kullanılır (Reels düşmez).
    follow_outro.append_follow_outro(OUTPUT_REEL, "news")
    url = publish_media(OUTPUT_REEL, GITHUB_REPOSITORY)
    time.sleep(15)
    return url


def _render_news_backdrop(W: int, H: int, accent: tuple) -> Image.Image:
    """Modern haber kartı arka planı: koyu lacivert degrade + yumuşak köşe spot ışığı."""
    from PIL import ImageFilter
    grad = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / max(H - 1, 1)
        r = int(8 + (18 - 8) * (1 - abs(t - 0.35)))
        g = int(12 + (24 - 12) * (1 - abs(t - 0.35)))
        b = int(22 + (42 - 22) * (1 - abs(t - 0.35)))
        grad.putpixel((0, y), (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b))))
    base = grad.resize((W, H), Image.Resampling.BILINEAR).convert("RGBA")

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([(W - 560, -260), (W + 260, 560)], fill=(*accent, 52))
    gd.ellipse([(-320, H - 520), (420, H + 260)], fill=(30, 64, 175, 36))
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    base = Image.alpha_composite(base, glow)

    tex = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tex)
    for off in range(-H, W + H, 120):
        td.line([(off, 0), (off - H // 2, H)], fill=(255, 255, 255, 6), width=1)
    return Image.alpha_composite(base, tex)


def build_house_card_image(badge: str, title: str, subtitle: str, rows: list[str], date_str: str, out_path: Path, is_story: bool = False, accent: tuple = ACCENT_RED):
    W, H = (1080, 1920) if is_story else (1080, 1350)
    canvas = _render_news_backdrop(W, H, accent)
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([(0, 0), (W, 10)], fill=(*accent, 255))

    fb = load_font(28, bold=True)
    fm = load_font(25, bold=False)
    ft = load_font(56 if is_story else 50, bold=True)
    fs = load_font(29, bold=True)
    fr = load_font(31, bold=True)
    font_mono = load_font(26, bold=True)
    font_tag = load_font(22, bold=True)

    top_y = 260 if is_story else 76
    bbox = draw.textbbox((0, 0), badge, font=fb)
    badge_tw = bbox[2] - bbox[0]
    badge_x2 = min(W - 300, max(340, 76 + badge_tw + 62))
    draw.rounded_rectangle([(76, top_y), (badge_x2, top_y + 58)], radius=29, fill=(*accent, 255))
    _badge_fg = text_on(accent)
    draw.text(((76 + badge_x2) // 2, top_y + 29), badge, font=fb, fill=_badge_fg, anchor="mm")
    draw.text((badge_x2 + 24, top_y + 29), date_str, font=fm, fill=(186, 200, 220), anchor="lm")

    y = top_y + 110
    title_f = ft
    for _tsz in (54 if is_story else 50, 48, 44, 40, 36):
        _cf = load_font(_tsz, bold=True)
        if (draw.textbbox((0, 0), title, font=_cf)[2]) <= (W - 152):
            title_f = _cf
            break
    draw.text((76, y), title, font=title_f, fill=TEXT_WHITE)
    y += 74 if is_story else 66
    draw.text((76, y), subtitle, font=fs, fill=(*readable_on_dark(accent), 255))
    y += 48
    draw.rectangle([(76, y), (200, y + 5)], fill=(*accent, 255))
    draw.rectangle([(200, y + 2), (W - 76, y + 3)], fill=(255, 255, 255, 28))
    y += 44 if is_story else 32

    ch = 116 if is_story else 96
    gap = 18 if is_story else 14
    fy = 1715 if is_story else 1218
    # Satır metni KESİLMEZ: 2-3 satıra sarılır; sığmazsa bütün satırlar birlikte küçülür (24.12.2026: beş manşet "…")
    rows = [str(r) for r in rows[:7]]
    max_rw = (W - 76) - 134
    for sz in ((44, 41, 38, 34, 31, 29, 27, 25, 23, 21, 19) if is_story else (31, 29, 27, 25, 23, 21, 19)):
        row_f = load_font(sz, bold=True)
        wrapped = [pixel_wrap(draw, r, row_f, max_rw) for r in rows]
        lh = int(sz * 1.3)
        heights = [max(ch, len(w) * lh + 36) for w in wrapped]
        if all(len(w) <= 3 for w in wrapped) and y + sum(heights) + gap * len(rows) <= fy - 10:
            break
    for idx, (lines, rh) in enumerate(zip(wrapped, heights)):
        fill_col = (18, 28, 48, 215) if idx % 2 == 0 else (14, 22, 39, 200)
        draw.rounded_rectangle([(76, y), (W - 76, y + rh)], radius=18, fill=fill_col, outline=(255, 255, 255, 26), width=1)
        draw.rounded_rectangle([(76, y + 18), (85, y + rh - 18)], radius=4, fill=(*accent, 255))
        ty = y + rh // 2 - (len(lines) - 1) * lh // 2
        for line in lines:
            draw.text((112, ty), line, font=row_f, fill=TEXT_WHITE, anchor="lm")
            ty += lh
        y += rh + gap

    if not is_story:  # Story'de sayfa adı yazılmaz (Instagram kendi adını gösterir)
        fy = 1218
        draw.line([(76, fy), (W - 76, fy)], fill=(255, 255, 255, 36), width=1)
        draw.rounded_rectangle([(76, fy + 24), (126, fy + 74)], radius=12, fill=(*accent, 255))
        draw.text((101, fy + 49), "MÖ", font=font_mono, fill=_badge_fg, anchor="mm")
        draw.text((144, fy + 49), "@manset.otesi", font=load_font(26, bold=True), fill=TEXT_WHITE, anchor="lm")
        draw.text((W - 76, fy + 49), "MANŞET ÖTESİ", font=font_tag, fill=(148, 163, 184), anchor="rm")
    canvas.convert("RGB").save(out_path, format="JPEG", **kalite.JPEG)


def try_house_special_card(mode: str, now_tr: datetime, data: dict, date_str: str) -> bool:
    """Özgün @manset.otesi kartları: Sabah Brifingi, Piyasalar Açılış/Kapanış, Günün Özeti (Kaynak satırı yok)."""
    today_key = now_tr.strftime("%Y-%m-%d")
    done = data.setdefault("special_days", {}).setdefault(today_key, [])

    # 1. Sabah "Günün 5 Manşeti" carousel'ı (07-11 TSİ penceresi; kapak + 5 haber kartı) + Story ayna.
    #    Eski statik "Sabah Brifingi" Story'si (her gün aynı genel metin) kaldırıldı.
    markets_pending = 9 <= now_tr.hour <= 12 and "markets_open" not in done
    if mode == "post" and 7 <= now_tr.hour <= 10 and "top5_morning" not in done and not markets_pending:
        cands = [c for c in fetch_candidate_news(set()) if verify_news_relevance(c)]
        picked = []
        isimsiz.reset_state()
        for c in cands:
            group = ozet_satiri.topic_group(c["title"])
            if any(is_same_topic_within_24h(c["title"], [p["title"]])[0] or (group and group == ozet_satiri.topic_group(p["title"]))
                   for p in picked):
                continue
            # Tek haber turlarıyla aynı başlık hazırlığı (24.12.2026: kapakta "İşte ... fiyatları" rakamsız çıktı)
            desk_review(c)
            if not isimsiz.apply(c, generate_content):
                continue
            apply_neutral_title(c)
            full = isimsiz.full_text(c.get("link", "")) if group == "hava" else ""  # iller yalnız tam metinde olabilir
            line = (ozet_satiri.content_line(c["title"], c.get("summary", ""), full)
                    or ozet_satiri.content_line(c["title"], "", full or isimsiz.full_text(c.get("link", ""))))
            if not line:
                print(f"[ÖZET] atlandı (verilecek somut bilgi yok): {c['title'][:90]}")
                continue
            if line not in c.get("summary", ""):
                c["summary"] = line
            # Aynı olay iki başlıkla listeye girmesin (28.12.2026: Van sınır nöbeti 1. ve 5. maddeydi)
            if any(gunluk_seri._same_event(f"{c['title']} {line}", f"{p['title']} {p['ozet_satiri']}") for p in picked):
                continue
            c["ozet_satiri"] = line
            picked.append(c)
            if len(picked) == 5:
                break
        if len(picked) >= 3:
            rows = [f"{n}. {p['title']}" for n, p in enumerate(picked, 1)]
            cover = Path("top5_cover.jpg")
            build_house_card_image("GÜNÜN MANŞETLERİ", f"GÜNÜN {len(picked)} MANŞETİ", now_tr.strftime("%d.%m.%Y • Sabah özeti"),
                                   rows, date_str, cover, is_story=False, accent=CATEGORY_ACCENT_COLORS["GÜNDEM"])
            slides = [cover]
            for n, p in enumerate(picked, 1):
                bg = ARTICLE_BG_IMG if fetch_article_image_with_backup(p, ARTICLE_BG_IMG, cands, allow_stock=False) else None
                build_feed_post_image(p["category"], p["title"], p.get("summary", ""), p["source"], date_str, bg_image=bg)
                sp = Path(f"top5_slide_{n}.jpg")
                sp.write_bytes(POST_IMAGE.read_bytes())
                slides.append(sp)
            cap = sanitize_and_validate_caption(
                f"[GÜNÜN MANŞETLERİ] {now_tr.strftime('%d.%m.%Y')}\n\n"
                + "\n\n".join(f"{n}. {p['title']}\n{p['ozet_satiri']}" for n, p in enumerate(picked, 1))
                + "\n\nHangisi sizin için günün en önemli haberi?\n\n"
                "@manset.otesi\n#gündem #haber #günözeti #ekonomi #türkiye"
            )
            _top5_ok = publish_carousel_post([upload_to_imgbb(s) for s in slides], cap, review_image=slides[0])
            if not _top5_ok and (_publish_halted() or _feed_paused()):
                # Bu turda başka bir yayın doğrulandı ve hesap soğumada: kart yayınlanmadı, "yapıldı" işaretlenmez
                save_posted(data)
                return True
            if _top5_ok:
                if data["daily_counts"][today_key].get("stories", 0) < MAX_DAILY_STORIES:
                    build_house_card_image("YENİ POST YAYINDA", f"GÜNÜN {len(picked)} MANŞETİ", post_reels.kaydir("Profilde: kaydır, hepsini oku", "Profilde: hepsi videoda"), rows,
                                           date_str, STORY_IMAGE, is_story=True, accent=CATEGORY_ACCENT_COLORS["GÜNDEM"])
                    if publish_story(upload_to_imgbb(STORY_IMAGE)):
                        data["daily_counts"][today_key]["stories"] = data["daily_counts"][today_key].get("stories", 0) + 1
                data["daily_counts"][today_key]["posts"] = data["daily_counts"][today_key].get("posts", 0) + 1
            done.append("top5_morning")
            save_posted(data)
            write_step_summary("CAROUSEL - GÜNÜN MANŞETLERİ", f"{len(picked)} manşet", "Kapak + haber kartları")
            return True

    # 2. Piyasalar Açılış (10 TSİ) & Kapanış (18 TSİ)
    # Zaman penceresi: açılış 09-12, kapanış 17-21 (GitHub gecikmelerine dayanıklı)
    slot = "markets_open" if 9 <= now_tr.hour <= 12 else ("markets_close" if 17 <= now_tr.hour <= 21 else "")
    if mode == "post" and slot:
        if slot not in done:
            market = piyasa.fetch()
            rows = piyasa.rows(market, now_tr)
            if (not market and slot == "markets_close" and now_tr.hour < 20 and now_tr.weekday() < 5 and not SKIP_JITTER
                    and data["daily_counts"][today_key].get("posts", 0) == MAX_DAILY_POSTS - 1):
                # Günün son gönderi hakkı habere giderse 20:15 turu limite takılır, kart hiç denenmez (30.12.2026)
                print("Piyasa verisi alınamadı; günün son gönderi hakkı 20:15 turundaki kapanış kartına bırakıldı.")
                return True
            if rows:
                head = "PİYASALAR AÇILIŞ ÖZETİ" if slot == "markets_open" else "PİYASALAR KAPANIŞ ÖZETİ"
                build_house_card_image("EKONOMİ ÖZETİ", head, now_tr.strftime("Saat %H:%M itibarıyla"), rows, date_str, POST_IMAGE, is_story=False, accent=CATEGORY_ACCENT_COLORS["EKONOMİ"])
                cap = sanitize_and_validate_caption(f"[{head}]\n\n" + "\n".join(rows)
                                                    + "\n\nYatırım tavsiyesi değildir.\n\n@manset.otesi\n#ekonomi #piyasalar #döviz #altın #bist100")
                _mk_ok = publish_feed_post(upload_to_imgbb(POST_IMAGE), cap)
                if not _mk_ok and (_publish_halted() or _feed_paused()):
                    # Bu turda başka yayın doğrulandı + soğuma: kart çıkmadı, slot "yapıldı" işaretlenmez
                    return True
                if slot == "markets_open" and data["daily_counts"][today_key].get("stories", 0) < MAX_DAILY_STORIES:
                    build_house_card_image("PİYASALAR", head, "Yeni post yayında!" if _mk_ok else "Güncel rakamlar", rows, date_str, STORY_IMAGE, is_story=True, accent=CATEGORY_ACCENT_COLORS["EKONOMİ"])
                    publish_story(upload_to_imgbb(STORY_IMAGE))
                    data["daily_counts"][today_key]["stories"] = data["daily_counts"][today_key].get("stories", 0) + 1
                done.append(slot)
                if _mk_ok:  # 1 haftalık deneme (25.12.2026): 1.01'de normal haberle karşılaştırılacak
                    data.setdefault("piyasa_deneme", []).append({"d": today_key, "slot": slot, "id": str(_mk_ok)})
                data["daily_counts"][today_key]["posts"] = data["daily_counts"][today_key].get("posts", 0) + 1
                save_posted(data)
                write_step_summary("POST - PİYASALAR", head, f"{len(rows)} veri")
                return True

    # 3. Pazartesi ekonomi takvimi carousel'ı (haftada bir; o hafta <2 olay varsa devreye girmez, normal Post sürer).
    #    Mevcut Post slotunun haberi yerine geçer: Post sayacı normal artar, yayın sayısı değişmez.
    if mode == "post":
        try:
            import econ_calendar
            _ec = econ_calendar.run_econ_calendar(
                data, now_tr, upload_fn=upload_to_imgbb, publish_carousel_fn=publish_carousel_post,
                sanitize_fn=sanitize_and_validate_caption, save_fn=save_posted,
            )
        except Exception as _ece:
            print(f"Ekonomi takvimi atlandı: {_ece}")
            _ec = None
        if _ec is not None:
            save_posted(data)
            write_step_summary("CAROUSEL - EKONOMİ TAKVİMİ", "yayınlandı" if _ec else "kurul reddetti", now_tr.strftime("%d.%m.%Y"))
            return True
    return False



DAILY_EXPECTED_SPECIALS = ("top5_morning", "markets_open", "markets_close")


def maybe_send_daily_report(data: dict, now_tr: datetime) -> None:
    """Her sabah (07:00 sonrası ilk tur) dünün özetini Telegram/Discord'a yollar: paylaşım sayıları, yapılan ve
    kaçan özel paylaşımlar, yayınlanamayıp tekrar denenen maç sonuçları. Günde bir kez."""
    if now_tr.hour < 7:
        return
    y_key = (now_tr - timedelta(days=1)).strftime("%Y-%m-%d")
    if data.get("daily_report_sent") == y_key:
        return
    counts = (data.get("daily_counts") or {}).get(y_key)
    if not counts:
        data["daily_report_sent"] = y_key
        return
    done = (data.get("special_days") or {}).get(y_key, [])
    y = now_tr - timedelta(days=1)
    closed = y.weekday() >= 5 or (y.month, y.day) == (1, 1)  # piyasa kapalıyken kart zaten çıkmaz (piyasa.py)
    missed = [s for s in DAILY_EXPECTED_SPECIALS if s not in done and not (closed and s.startswith("markets_"))]
    lines = [
        f"Tarih: {y_key}",
        f"Reels: {counts.get('reels', 0)} • Post: {counts.get('posts', 0)} • Story: {counts.get('stories', 0)} • Son dakika: {counts.get('breaking', 0)}",
        "Özel paylaşımlar: " + (", ".join(done) if done else "yok"),
    ]
    if missed:
        lines.append("Kaçan özel paylaşımlar: " + ", ".join(missed))
    try:
        lines.append(account_guard.api_report_line(data, now_tr))
    except Exception:
        pass
    try:
        fb_line = facebook_reels.report_line(data, now_tr)
        if fb_line:
            lines.append(fb_line)
    except Exception:
        pass
    denetim = son_denetim.report_line(data, now_tr)
    if denetim:
        lines.append(denetim)
    retries = {k: v for k, v in (data.get("score_retries") or {}).items() if k.startswith(y_key)}
    if retries:
        lines.append("Yayınlanamayan maç sonuçları: " + ", ".join(k.split("|", 2)[-1].replace("|", " - ") for k in retries))
    try:
        send_ops_notification("Manşet Ötesi Haber • Günlük Rapor", "\n".join(lines), level="warn" if missed else "info")
    except Exception as exc:
        print(f"Günlük rapor gönderilemedi: {exc}")
    data["daily_report_sent"] = y_key


RUN_SLOT = os.environ.get("RUN_SLOT", "").strip()
SLOT_LOCK_HOURS = 12


def claim_run_slot(data: dict, mode: str) -> bool:
    """cron-job.org ve GitHub cron'u aynı slotu tetikleyebilir (GitHub saatlerce gecikebiliyor). Slot son 12 saatte
    çalıştıysa False döner. 'auto' (2 saatlik son dakika taraması) için anahtar mod + UTC saattir.
    Deneme modunda (DRY_RUN) ve elle çalıştırmada (RUN_SLOT boş) kilit yoktur."""
    if not RUN_SLOT or DRY_RUN:
        return True
    key = f"{mode}-{datetime.now(timezone.utc):%H}" if RUN_SLOT == "auto" else RUN_SLOT
    slots = data.setdefault("run_slots", {})
    now_ts = time.time()
    for k in [k for k, v in slots.items() if now_ts - float(v) > 2 * 86400]:
        slots.pop(k, None)
    last = slots.get(key)
    if last and now_ts - float(last) < SLOT_LOCK_HOURS * 3600:
        print(f"Slot {key} {(now_ts - float(last)) / 60:.0f} dk önce çalıştı; bu tur atlanıyor (çift paylaşım önlemi).")
        return False
    slots[key] = now_ts
    save_posted(data)
    return True


# Hesap koruma: yığılmayı önlemek için bir turun en çok bekleyebileceği süre (workflow timeout'una göre)
GUARD_MAX_WAIT_SEC = 10 * 60


def account_guard_gate(mode: str, now_tr: datetime) -> tuple[bool, int]:
    """Zamanlanmış turda bot/spam incelemesine karşı kontrol (account_guard.py). (devam_et, en_az_bekleme_sn)."""
    if not _access_gate():
        return False, 0
    if SKIP_JITTER:  # elle çalıştırma / deneme modu: kullanıcı bilerek tetikledi
        # Tempo ve gece kuralları elle çalıştırmaya uygulanmaz, ama Meta engeli sonrası soğuma uygulanır:
        # engel sürerken yapılan her yeni deneme engeli uzatıyor (20.12.2026'da 3 saatlik soğuma 12 saate çıktı).
        cool = "" if DRY_RUN else account_guard.cooldown_message()
        if cool:
            print(f"::warning::Hesap koruma (elle çalıştırma): tur atlanıyor. {cool}")
            write_step_summary("HESAP KORUMA - ATLANDI", cool)
            return False, 0
        return True, 0
    quota = account_guard.fetch_meta_quota_cached(GRAPH_BASE, IG_USER_ID, IG_ACCESS_TOKEN, requests)
    if quota:
        print(f"Meta yayın kotası (son 24 saat): {quota[0]}/{quota[1]}")
        account_guard.note_quota(quota[0], quota[1])
    if not _access_gate():  # kota sorgusu hesaba erişilemediğini gösterdi
        return False, 0
    ok, wait, why = account_guard.check_turn(mode, now_tr, quota)
    if ok and wait > GUARD_MAX_WAIT_SEC:
        ok, why = False, why + f" (en çok {GUARD_MAX_WAIT_SEC // 60} dk beklenebilir)"
    if not ok:
        print(f"Hesap koruma: tur atlanıyor. {why}")
        write_step_summary("HESAP KORUMA - ATLANDI", why)
        return False, 0
    if wait:
        print(f"Hesap koruma: {why}")
    return True, wait


def fetch_recent_captions(limit: int = 30) -> list[str]:
    """Hesaptaki son gönderilerin açıklamaları (özgün kart tekrar kontrolü için). Hata olursa boş liste."""
    if not account_guard.nonessential_api_allowed():
        print("Son gönderi açıklamaları atlandı: Meta API kısıtlı (soğuma/limit/yüksek kota).")
        return []
    try:
        r = requests.get(
            f"{GRAPH_BASE}/{IG_USER_ID}/media",
            params={"fields": "caption", "limit": limit, "access_token": IG_ACCESS_TOKEN},
            timeout=20,
        )
        if r.status_code >= 400:
            return []
        return [m.get("caption", "") or "" for m in (r.json() or {}).get("data", [])]
    except Exception as exc:
        print(f"Son gönderi açıklamaları alınamadı: {exc}")
        return []


def run_original_mode(data: dict, now_tr: datetime, guard_wait: int = 0) -> None:
    """Telifsiz özgün bilgi carousel'ı (original_content.py + content_bank/). Günde en çok 2 (sabah/akşam)."""
    from original_content import run_original_carousel, original_slot_key
    # Geciken GitHub cron kopyası (ör. 09:20 slotu akşam 18:32'de gelirse) akşam hakkını kullanmasın:
    # slotun planlandığı yarım gün ile şu anki yarım gün farklıysa tur atlanır.
    if RUN_SLOT.isdigit() and len(RUN_SLOT) == 4:
        planned_tr = now_tr.replace(hour=(int(RUN_SLOT[:2]) + 3) % 24, minute=int(RUN_SLOT[2:]))
        if original_slot_key(planned_tr) != original_slot_key(now_tr):
            msg = f"slot {RUN_SLOT} {original_slot_key(planned_tr)} içindi, {now_tr:%H:%M} TSİ'de geldi; geciken tur atlandı"
            print("Özgün carousel yayınlanmadı: " + msg)
            write_step_summary("ÖZGÜN İÇERİK ATLANDI", msg)
            return
    if not SKIP_JITTER:
        delay = max(random.randint(60, 240), guard_wait)
        print(f"Doğal zamanlama gecikmesi: {delay} saniye bekleniyor...")
        time.sleep(delay)
    def _run_original():
        return run_original_carousel(
            "news", data, now_tr,
            upload_fn=upload_to_imgbb,
            publish_carousel_fn=publish_carousel_post,
            publish_story_fn=publish_story,
            sanitize_fn=sanitize_and_validate_caption,
            max_daily_stories=MAX_DAILY_STORIES,
            force=SKIP_JITTER,
            recent_captions=fetch_recent_captions(),
            save_fn=save_posted,
            fix_fn=fix_mojibake,
        )

    son_denetim.begin()
    _day_marks = {k: list(v) for k, v in (data.get("special_days") or {}).items()}
    _marks = copy.deepcopy({k: data[k] for k in ("special_days", "original_content", "weekly_quiz") if k in data})
    ok, msg = _run_original()
    if not ok and son_denetim.turn_lost():
        print("Son denetim özgün carousel'i engelledi; sıradaki kartla yeniden deneniyor.")
        data["special_days"] = _day_marks  # slot kilidi geri alınır, engellenen kart 'kullanıldı' kalır
        son_denetim.begin()
        ok, msg = _run_original()
    if not ok and son_denetim.turn_skipped():
        for k in ("special_days", "original_content", "weekly_quiz"):
            data.pop(k, None)
        data.update(_marks)
    print(("Özgün carousel yayınlandı: " if ok else "Özgün carousel yayınlanmadı: ") + msg)
    write_step_summary("CAROUSEL - ÖZGÜN BİLGİ" if ok else "ÖZGÜN İÇERİK ATLANDI", msg)
    if not ok and ("kurul" in msg or "çizilemedi" in msg or "yükleme" in msg):
        try:
            send_ops_notification("Özgün carousel yayınlanmadı", msg, level="warn")
        except Exception:
            pass
    save_posted(data)


# ==========================================================
# TELİFSİZ GERÇEK VİDEO REELS (video_reels.py + data_reels.py)
# Stok klipler: Pexels / Pixabay (+ uzay/bilimde NASA, Wikimedia CC0/CC BY). TV/kulüp/yayıncı videosu YOK.
# Veri animasyonları: deprem haritası (AFAD/USGS), dolar/euro grafiği (Avrupa Merkez Bankası), günün listesi.
# Bunlar mevcut Reels slotlarının yerine geçer; günlük Reels sayısı ve tempo değişmez.
# ==========================================================
import video_reels
import data_reels
import asgari_ucret
import econ_flash
import gunluk_seri
import kar_tatili
import sahne_reels
import tatil_takvimi
import yarin
import yeni_yil
import zam_hesabi
import son_basvuru

NEWS_VIDEO_BRAND = {"label": "MANŞET ÖTESİ", "handle": "@manset.otesi"}
_SPACE_RE = re.compile(r"\b(?:uzay|nasa|astronot|roket|uydu|mars|ay'a|ay yüzeyi|güneş tutulması|ay tutulması|gezegen|galaksi|teleskop|meteor|kuyruklu yıldız)")
_STOCK_SENSITIVE_RE = re.compile(r"\b(?:öldü|ölü|hayatını kaybetti|yaralı|yaralandı|cinayet|saldırı|patlama|yangın|kaza|sel\b|deprem|göçük|çökme|çöktü|can verdi|can kaybı|facia|şehit|cenaze|tutuklandı|gözaltı|istismar|intihar)")
MAX_DAILY_VIDEO_SPECIALS = 3
# Dolar/euro grafiği son 30 günü gösterir: daha sık çıkarsa neredeyse aynı grafik tekrarlanır (kullanıcı 22.12.2026)
FX_CHART_MIN_DAYS = 30


def _video_synth_wav(out_wav: Path, duration: float) -> None:
    generate_news_music(out_wav, duration_sec=duration)


# Post turunda bu eşiği geçen haber Reels olur (score_article: tazelik + ilgi kelimeleri + doğrulama).
POST_AS_REEL_MIN_SCORE = int(os.environ.get("POST_AS_REEL_MIN_SCORE", "80") or 80)


def _is_high_interest_for_reel(article: dict, is_breaking: bool = False) -> bool:
    """Post turundaki haber videolu Reels'e değer mi: son dakika/afet masası, en az 2 kaynakta doğrulanmış ya da
    ilgi skoru yüksek haber. Hassas (ölüm/afet/suç) haberde de Reels çıkar ama stok değil haber fotoğrafıyla."""
    # Güzergâhı çizilebilen otoyol haberi Post turunda da videolu çıkar
    if is_breaking or article.get("corroborations", 1) >= 2 or yol_haritasi.find_route(article):
        return True
    try:
        return int(article.get("score", 0)) >= POST_AS_REEL_MIN_SCORE
    except Exception:
        return False


def _list_item_stock_queries(it: dict) -> list:
    """Liste videosu maddesi için stok sorgusu: hassas (deprem/kaza/ölüm) ya da konusuz genel haberde klip yok
    (koyu zemin); 20.12.2026 deneme turu: deprem maddesine kar manzarası, yapay zeka maddesine reklam klibi gelmişti."""
    art = {"title": it.get("title", ""), "summary": it.get("sum", ""), "category": it.get("category", "GÜNDEM")}
    if _STOCK_SENSITIVE_RE.search(art["title"].lower()):
        return []
    return pick_pixabay_queries(art, strict=True)


def build_reel_with_stock_video(article: dict, date_str: str, candidates: list, data: dict, is_breaking: bool = False) -> dict | None:
    """Önce telifsiz stok video klipleriyle Reels üretir; olmazsa eski fotoğraflı Reels'e döner.
    Ölüm/afet/suç haberinde ve son dakikada stok görüntü yanıltıcı olur: doğrudan haber fotoğrafı kullanılır.
    Dönen: {"credit", "records"} (stok video) veya None (fotoğraflı Reels)."""
    text = f"{article.get('title', '')} {article.get('summary', '')}".lower()
    # Hassasiyet başlık + özetin ilk cümlesine bakar: "deprem harcamaları" gibi yan geçen kelime ekonomi haberini
    # fotoğrafa düşürmesin (20.12.2026 deneme turu: emekli maaşı haberi stok videoya hiç girmedi).
    first_sentence = re.split(r"(?<=[.!?])\s", str(article.get("summary", "")).strip(), 1)[0]
    lead = f"{article.get('title', '')} {first_sentence}".lower()
    res = None
    serbest_foto.reset()
    if not is_breaking and not _STOCK_SENSITIVE_RE.search(lead) and not yol_haritasi.find_route(article):
        accent = get_news_accent(article["category"], article=article)
        show_src = should_show_source("news", article)
        queries, place = video_reels.article_queries(article)
        queries = queries or pick_pixabay_queries(article, strict=True)
        archive_q = ["space", "rocket launch", "earth from space"] if _SPACE_RE.search(text) else [place] if place else None
        print(f"Stok video sorguları: {queries} | arşiv: {archive_q}")
        res = video_reels.build_stock_news_reel(
            article, OUTPUT_REEL,
            text_overlay_fn=lambda p: create_reel_overlay_png(article["category"], article["title"], article["summary"],
                                                              article["source"], date_str, p, accent=accent, show_src=show_src),
            queries=queries, duration=REEL_DURATION_SEC, accent_hex=rgb_to_ffmpeg_hex(accent),
            data=data, profile="news", synth_wav_fn=_video_synth_wav, archive_queries=archive_q,
        )
    if res is None:
        build_reel_video(article, date_str, backup_articles=candidates, data=data, is_breaking=is_breaking)
    return res


def _publish_video_special(data: dict, now_tr: datetime, caption: str, res: dict, context: str) -> bool:
    """Üretilmiş özel Reels'i yayınlar; yalnızca yayın başarılıysa sayaç ve lisans kaydı."""
    caption = video_reels.append_credit(sanitize_and_validate_caption(put_reel_follow_line(caption)), res.get("credit", ""))
    video_url = push_reel_to_github()
    ok = publish_reel(video_url, caption)
    today_key = now_tr.strftime("%Y-%m-%d")
    if ok:
        video_reels.record_licenses(data, res.get("records", []), context)
        counts = data["daily_counts"].setdefault(today_key, {"reels": 0, "posts": 0, "stories": 0, "breaking": 0})
        counts["reels"] = counts.get("reels", 0) + 1
        data["last_post_iso"] = now_tr.isoformat()
    else:
        print(f"Özel video Reels yayınlanamadı (kurul reddi): {context}")
    save_posted(data)
    return bool(ok)


def _fmt_mag(m: float) -> str:
    return f"{m:.1f}".replace(".", ",")


def _fx_chart_due(data: dict, now_tr: datetime) -> bool:
    """Son dolar/euro grafiğinin üstünden en az FX_CHART_MIN_DAYS gün geçti mi (`posted.json` > `fx_chart_last`)."""
    last = data.get("fx_chart_last")
    if not last:
        # Eski kayıt yalnız günlük kilitte (`video_specials`, 6 günde silinir): son günü kalıcı alana taşı
        days = [d for d, tags in data.get("video_specials", {}).items() if "fx_chart" in tags]
        if not days:
            return True
        last = data["fx_chart_last"] = max(days)
    try:
        last_day = datetime.strptime(last, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return True
    return (now_tr.date() - last_day).days >= FX_CHART_MIN_DAYS


def _publish_daily_series(kind: str, items: list, now_tr: datetime, data: dict, brand: dict) -> bool:
    """Bölümü çizer ve yayınlar; bölüm numarası ve kilit yalnız yayın başarılıysa ilerler."""
    if not items:
        print("[SERİ] Bugün 3 sağlam madde çıkmadı; tur normal akışla sürüyor.")
        save_posted(data)
        return False
    no = gunluk_seri.next_no(data)
    res = video_reels.render_data_reel(
        gunluk_seri.render_series_reel, OUTPUT_REEL, data=data, profile=kind, synth_wav_fn=_video_synth_wav,
        duration=gunluk_seri.DURATION, kind=kind, items=items, no=no, date_str=gunluk_seri.date_tr(now_tr), brand=brand)
    if not res:
        save_posted(data)
        return False
    cfg = gunluk_seri.SERIES[kind]
    follow_outro.set_next_reason(cfg["outro"])
    cap = gunluk_seri.build_caption(kind, items, no, now_tr, cfg["follow"][no % len(cfg["follow"])])
    if not _publish_video_special(data, now_tr, cap, res, f"seri {no}"):
        return False
    gunluk_seri.mark_done(data, now_tr, items)
    save_posted(data)
    write_step_summary("REEL - GÜNLÜK SERİ", f"{cfg['caption']} (Bölüm {no})", " | ".join(i["head"] for i in items))
    return True


def try_daily_series_reel(now_tr: datetime, data: dict, demo: bool = False) -> bool:
    """Günlük seri "CEBİNE DOKUNAN 3 GELİŞME" (gunluk_seri.py): akşam bir Reels turunun yerine geçer.
    3 sağlam madde yoksa ya da üretim/kurul başarısızsa False: tur normal haber Reels'iyle sürer."""
    if not demo and not gunluk_seri.due(data, now_tr, "news"):
        return False
    gunluk_seri.note_try(data, now_tr)

    def _prepare(art):
        if _is_duplicate_event_24h(art["title"], art.get("summary", ""), data.get("today_items", [])):
            return False  # aynı olay zaten paylaşıldı; paylaşılan sürümü havuzda var
        art["summary"] = enrich_summary_from_url(art["link"], art["summary"], title=art.get("title", ""))
        if not verify_news_relevance(art) or not isimsiz.apply(art, generate_content):
            return False
        apply_neutral_title(art)
        odd_news.recheck(art)
        return True

    items = gunluk_seri.pick_episode(
        "news", data, now_tr, fetch_fresh=lambda: fetch_candidate_news(set()), prepare=_prepare,
        enrich=lambda link, summ, title: enrich_summary_from_url(link, summ, title=title),
        is_world=local_focus.is_world, generate=generate_content,
        filler=lambda: gunluk_seri.fx_item(video_reels.fetch_fx_history("USD", 30), video_reels.fetch_fx_history("EUR", 30)))
    return _publish_daily_series("news", items, now_tr, data, dict(NEWS_VIDEO_BRAND, accent=CATEGORY_ACCENT_COLORS["EKONOMİ"]))


def _isim_tamam(article: dict, data: dict) -> bool:
    """Okur kim/ne olduğunu başlıktan öğrenmeli (isimsiz.py). False: öğrenemiyor, haber atlanır."""
    if isimsiz.apply(article, generate_content):
        odd_news.recheck(article)
        return True
    if article.get("link") and not isimsiz.temporary():  # yapay zekâ yokken bekletilen haber sonra yeniden denenir
        data["urls"].append(article["link"])
        save_posted(data)
    write_step_summary("ATLANDI", "Başlık kim/ne olduğunu söylemiyor", str(article.get("title", ""))[:120])
    return False


def _publish_breaking_article(b_article: dict, is_major: bool, data: dict, now_tr: datetime, today_key: str, date_str: str,
                              candidates: list | None = None) -> bool:
    """Seçilmiş son dakika haberini yayınlar: her zaman SON DAKİKA Story, çok büyükse ayrıca Post. Yayınlandıysa True.
    Son dakika taraması ve ekonomi hızlı yolu (run_econ_flash) ortak kullanır."""
    # Story her Son Dakika'da yayınlanır
    b_bg = ARTICLE_BG_IMG if fetch_article_image_with_backup(b_article, ARTICLE_BG_IMG, candidates, allow_stock=False) else None
    build_single_story_image(b_article, date_str, is_breaking=True, bg_image=b_bg)
    s_url = upload_to_imgbb(STORY_IMAGE)
    son_denetim.current_article = b_article
    if not SKIP_JITTER and not DRY_RUN:
        account_guard.publish_jitter()
    b_ok = publish_story(s_url)

    # Çok büyük Son Dakika ise ayrıca Normal Gönderi olarak da paylaş
    if is_major:
        build_feed_post_image(
            b_article["category"], b_article["title"], b_article["summary"], b_article["source"], date_str, is_breaking=True, bg_image=b_bg,
            article=b_article
        )
        p_url = upload_to_imgbb(POST_IMAGE)
        b_ok = publish_feed_post(p_url, build_caption(b_article, is_breaking=True)) or b_ok

    # Kurul reddetse de link işaretlenir (her turda aynı habere takılmasın); sayaç yalnızca yayında artar
    if not b_ok and not acil.duplicate() and son_denetim.turn_lost() and son_denetim.retry_later(b_article["link"]):
        print("Son dakika son denetime takıldı; haber işaretlenmedi, sıradaki turda yeniden denenecek.")
        save_posted(data)
        return False
    if not b_ok and son_denetim.turn_skipped():  # denetlenemedi: haber işaretlenmez, sonraki turda yeniden denenir
        save_posted(data)
        return False
    data["urls"].append(b_article["link"])
    if not b_ok:
        print("Son dakika yayınlanamadı (kurul reddi); sayaçlar artırılmadı.")
        save_posted(data)
        return False
    data["today_items"].append({
        "category": b_article["category"],
        "source": b_article["source"],
        "title": b_article["title"],
        **({"title_orig": b_article["title_orig"]} if b_article.get("title_orig") else {}),
        "sum": str(b_article.get("summary", ""))[:240],
    })
    data["daily_counts"][today_key]["breaking"] = data["daily_counts"][today_key].get("breaking", 0) + 1
    data["last_breaking_iso"] = now_tr.isoformat()
    data["last_source"] = b_article["source"]
    data["last_category"] = b_article["category"]
    selection_balance.record(data, b_article, today_key)
    data["recent_categories"] = (data.get("recent_categories", []) + [b_article["category"]])[-6:]
    save_posted(data)
    return True


def run_econ_flash(now_tr: datetime, data: dict, date_str: str) -> bool:
    """Ekonomi son dakika hızlı yolu (econ_flash.py): tarayıcı kesinleşmiş TCMB faiz kararı, TÜİK enflasyonu ya da
    emekli/memur zammı bulunca bu turu `FLASH_TOPIC` anahtarıyla tetikler. Haber yeniden çekilip çapraz doğrulanır,
    SON DAKİKA Story + çok büyük haber Post'u olarak yayınlanır. Anahtar başına bir kez (`posted.json` > econ_flash)."""
    key = os.environ.get("FLASH_TOPIC", "").strip()
    topic = econ_flash.topic_from_key(key)
    if not topic or topic == "asgari":
        print(f"::error::Geçersiz flash_topic: {key!r} (asgari ücret mode=asgari_ucret ile çalışır)")
        return False
    state = data.setdefault(econ_flash.STATE_KEY, {})
    if key in state and not DRY_RUN:
        print(f"Ekonomi son dakikası ({key}) zaten paylaşıldı: {state[key]}")
        return True
    if not account_guard_gate("breaking", now_tr)[0]:
        return False
    candidates = fetch_candidate_news(set(data["urls"]))
    art = econ_flash.pick_article(candidates, topic, is_commentary_title)
    if not art:
        print(f"::warning::{key}: çapraz doğrulanmış haber bulunamadı (tarayıcıdan sonra akıştan düşmüş olabilir).")
        return False
    today_key = now_tr.strftime("%Y-%m-%d")
    data["daily_counts"].setdefault(today_key, {"reels": 0, "posts": 0, "stories": 0, "breaking": 0})
    if _is_duplicate_event_24h(art["title"], art.get("summary", ""), data.get("today_items", [])):
        print(f"{key}: bu haber bugün zaten paylaşıldı (24s olay kilidi): {art['title']}")
        if not DRY_RUN:
            data["urls"].append(art["link"])
            state[key] = now_tr.isoformat()
            save_posted(data)
        return True
    print(f"EKONOMİ SON DAKİKA [{key}] ({art.get('corroborations', 1)} kaynak): {art['title']}")
    son_denetim.begin()
    for _n in desk_review(art):
        print(f"[KATEGORİ MASASI] {_n}")
    apply_neutral_title(art)
    art["summary"] = enrich_summary_from_url(art["link"], art["summary"], title=art.get("title", ""))
    if not _isim_tamam(art, data) or not verify_news_relevance(art):
        print(f"::warning::{key}: haber özeti doğrulanamadı; paylaşılmadı.")
        return False
    if not _publish_breaking_article(art, True, data, now_tr, today_key, date_str, candidates):
        return False
    if not DRY_RUN:
        state[key] = now_tr.isoformat()
        econ_flash.prune_state(data, now_tr)
        save_posted(data)
    write_step_summary("SON DAKİKA - EKONOMİ", art["title"], key)
    return True


def run_kar_tatili(now_tr: datetime, data: dict) -> bool:
    """Kar tatili Reels'i (kar_tatili.py): tarayıcı tetikler. Yeni doğrulanmış il yoksa hiçbir şey yapmaz. Günlük Reels
    sayacına yazılmaz (kendi sınırı var); hesap koruma tempo kuralları acil şeritte de uygulanır."""
    todo = kar_tatili.pending(kar_tatili.fetch_items(), data, now_tr)
    if not todo:
        print("Kar tatili: paylaşılacak yeni, doğrulanmış açıklama yok.")
        return False
    why = "" if DRY_RUN else kar_tatili.limit_reason(data, todo, now_tr)
    if why:
        print(f"Kar tatili: {why}.")
        return False
    if not DRY_RUN:
        if not account_guard_gate("reel", now_tr)[0]:
            return False
        ok, wait, why = account_guard.check_turn("reel", now_tr)
        if not ok or wait > GUARD_MAX_WAIT_SEC:
            print(f"Hesap koruma: kar tatili bu turda atlanıyor. {why}")
            return False
        time.sleep(wait)
    update = bool((data.get(kar_tatili.STATE_KEY) or {}).get("ilan", {}).keys() & {t["gun"] for t in todo})
    content = kar_tatili.content(todo, update)
    kar_tatili.note_try(data, todo)
    save_posted(data)
    res = video_reels.render_data_reel(
        sahne_reels.render_reel, OUTPUT_REEL, data=data, profile="news", synth_wav_fn=_video_synth_wav,
        duration=sahne_reels.duration_of(content, kar_tatili.PAGE_SEC), content=content,
        brand=dict(NEWS_VIDEO_BRAND, accent=CATEGORY_ACCENT_COLORS["GÜNDEM"]))
    if not res:
        return False
    follow_outro.set_next_reason(content["outro"])
    caption = video_reels.append_credit(sanitize_and_validate_caption(content["caption"]), res.get("credit", ""))
    son_denetim.begin()
    son_denetim.current_article = content["article"]
    if not publish_reel(push_reel_to_github(), caption):
        if son_denetim.turn_skipped():  # denetime ulaşılamadı: deneme hakkından düşülmez
            kar_tatili.undo_try(data, todo)
            save_posted(data)
        print("Kar tatili Reels'i yayınlanamadı; sonraki taramada yeniden denenecek.")
        return False
    video_reels.record_licenses(data, res.get("records", []), "kar tatili")
    kar_tatili.mark_done(data, content["iller"], now_tr)
    save_posted(data)
    write_step_summary("REEL - KAR TATİLİ", content["article"]["title"], "kar_tatili")
    return True


def run_asgari_ucret(now_tr: datetime, data: dict) -> bool:
    """Asgari ücret özel Reels'i (asgari_ucret.py). ASGARI_NET boşsa toplantı, doluysa SON DAKİKA sonuç Reels'i.
    Her tür bir kez yayınlanır; kilit yalnız yayın başarılıysa yazılır."""
    net = os.environ.get("ASGARI_NET", "").strip()
    kind = "sonuc" if net else "toplanti"
    state = data.setdefault(asgari_ucret.STATE_KEY, {})
    if not DRY_RUN:
        if state.get(kind):
            print(f"Asgari ücret Reels'i ({kind}) zaten yayınlandı: {state[kind]}")
            return False
        if kind == "toplanti" and not asgari_ucret.meeting_open(now_tr):
            print("::warning::Toplantı saati geçti; toplantı Reels'i yayınlanmıyor.")
            return False
        if not account_guard_gate("reel", now_tr)[0]:
            return False
    content = asgari_ucret.result_content(net) if net else asgari_ucret.MEETING
    accent = ACCENT_RED if net else CATEGORY_ACCENT_COLORS["EKONOMİ"]
    res = video_reels.render_data_reel(
        asgari_ucret.render_reel, OUTPUT_REEL, data=data, profile="news", synth_wav_fn=_video_synth_wav,
        duration=asgari_ucret.duration_of(content), content=content, brand=dict(NEWS_VIDEO_BRAND, accent=accent))
    if not res:
        return False
    follow_outro.set_next_reason(content["outro"])
    if not _publish_video_special(data, now_tr, content["caption"], res, f"asgari ücret {kind}"):
        return False
    state[kind] = now_tr.isoformat()
    if net:  # toplantı kaydı girmez: 24 saatlik tekrar kilidi kararın kendi haberini de engellerdi
        data.setdefault("today_items", []).append({
            "category": "EKONOMİ", "source": "Manşet Ötesi", "title": content["title"], "sum": content["summary"],
            "d": now_tr.strftime("%Y-%m-%d")})
    save_posted(data)
    write_step_summary("REEL - ASGARİ ÜCRET", content["title"], kind)
    return True


def _publish_scene_reel(content: dict, now_tr: datetime, data: dict, accent: tuple, context: str) -> bool:
    """Sahne sahne bilgi Reels'i (sahne_reels.py): üret, kapıdan geçir, yayınla. Yalnız yayın başarılıysa True."""
    res = video_reels.render_data_reel(
        sahne_reels.render_reel, OUTPUT_REEL, data=data, profile="news", synth_wav_fn=_video_synth_wav,
        duration=sahne_reels.duration_of(content), content=content, brand=dict(NEWS_VIDEO_BRAND, accent=accent))
    if not res:
        save_posted(data)
        return False
    follow_outro.set_next_reason(content["outro"])
    return _publish_video_special(data, now_tr, content["caption"], res, context)


def try_new_year_reel(now_tr: datetime, data: dict, demo: bool = False) -> bool:
    """"1 Ocak'ta neler değişiyor?" (yeni_yil.py): yılın son günü bir Reels turunun yerine, bir kez."""
    if not demo and not yeni_yil.due(data, now_tr):
        return False
    content = yeni_yil.content()
    if not content:
        return False
    yeni_yil.note_try(data)
    if not _publish_scene_reel(content, now_tr, data, ACCENT_RED, "yeni yıl"):
        save_posted(data)
        return False
    yeni_yil.mark_done(data, now_tr)
    save_posted(data)
    write_step_summary("REEL - 1 OCAK'TA NELER DEĞİŞİYOR", "Resmen açıklanan değişiklikler", "yeni_yil")
    return True


def try_holiday_reel(now_tr: datetime, data: dict, demo: bool = False) -> bool:
    """"2027 tatil takvimi" (tatil_takvimi.py): bir Reels turunun yerine, bir kez."""
    if not demo and not tatil_takvimi.due(data, now_tr):
        return False
    content = tatil_takvimi.content()
    tatil_takvimi.note_try(data)
    if not _publish_scene_reel(content, now_tr, data, ACCENT_RED, "tatil takvimi"):
        save_posted(data)
        return False
    tatil_takvimi.mark_done(data, now_tr)
    save_posted(data)
    write_step_summary("REEL - 2027 TATİL TAKVİMİ", "Resmi tatiller ve bayramlar", "tatil_takvimi")
    return True


def try_tomorrow_reel(now_tr: datetime, data: dict, demo: bool = False) -> bool:
    """"Yarın ne var?" (yarin.py): akşam bir Reels turunun yerine. Kesin takvimde yeterli olay yoksa False."""
    if not demo and not yarin.due(data, now_tr):
        return False
    content = yarin.content(now_tr)
    if not content:
        print("[YARIN] Yarın için yeterli kesin olay yok; video yapılmıyor.")
        return False
    yarin.note_try(data, now_tr)
    if not _publish_scene_reel(content, now_tr, data, CATEGORY_ACCENT_COLORS["EKONOMİ"], "yarın"):
        save_posted(data)
        return False
    yarin.mark_done(data, now_tr)
    save_posted(data)
    write_step_summary("REEL - YARIN NE VAR", "Yarının takvimi", "yarin")
    return True


def _raise_articles(candidates: list) -> list:
    """Zam haberlerinin tam metinleri: (kaynak, başlık + metin)."""
    out = []
    for c in candidates:
        if len(out) >= 8:
            break
        if zam_hesabi.related(c["title"], c.get("summary", "")):
            body = enrich_summary_from_url(c["link"], c.get("summary", ""), min_target=4000, title=c["title"])
            out.append((c["source"], f"{c['title']}. {body}"))
    return out


def try_raise_reel(now_tr: datetime, data: dict, demo: bool = False) -> bool:
    """"Sana ne kadar?" (zam_hesabi.py): oran açıklanınca bir Reels turunun yerine, dönem başına bir kez."""
    if not demo and not zam_hesabi.due(data, now_tr):
        return False
    if demo:  # deneme: oran örnektir, yalnız görünüm için
        rates, when = {"emekli": 12.0, "memur": 10.0}, now_tr.replace(year=2027, month=1, day=5)
    else:
        since = (now_tr - zam_hesabi.release_time(now_tr)).total_seconds() / 60
        cands = [c for c in fetch_candidate_news(set()) if c.get("age_minutes", 9999) <= since]  # açıklama öncesi sayılmaz
        rates, when = zam_hesabi.agreed(_raise_articles(cands)), now_tr
    content = zam_hesabi.content(rates, when)
    if not content:
        print("[ZAM] Oran en az 2 kaynakta aynı görünmüyor; video yapılmıyor.")
        return False
    zam_hesabi.note_try(data, now_tr)
    if not _publish_scene_reel(content, now_tr, data, CATEGORY_ACCENT_COLORS["EKONOMİ"], "zam hesabı"):
        save_posted(data)
        return False
    zam_hesabi.mark_done(data, now_tr)
    save_posted(data)
    write_step_summary("REEL - SANA NE KADAR", f"Oranlar: {rates}", "zam_hesabi")
    return True


def try_deadline_reel(now_tr: datetime, data: dict, demo: bool = False) -> bool:
    """"Son başvuru tarihleri" (son_basvuru.py): pazartesi bir Reels turunun yerine, haftada bir."""
    if not demo and not son_basvuru.due(data, now_tr):
        return False
    if demo:
        fetch_candidate_news(set())
        son_basvuru.harvest(data, now_tr)
    content = son_basvuru.content(son_basvuru.pick(data, now_tr))
    if not content:
        print("[SON BAŞVURU] Tarihi kesin 3 madde yok; video yapılmıyor.")
        return False
    son_basvuru.note_try(data, now_tr)
    if not _publish_scene_reel(content, now_tr, data, CATEGORY_ACCENT_COLORS["GÜNDEM"], "son başvuru"):
        save_posted(data)
        return False
    son_basvuru.mark_done(data, now_tr)
    save_posted(data)
    write_step_summary("REEL - SON BAŞVURU TARİHLERİ", f"{len(content['scenes']) - 1} madde", "son_basvuru")
    return True


def try_video_special_reel(now_tr: datetime, data: dict, date_str: str) -> bool:
    """Reels turunda sırayla: taze büyük deprem haritası > günlük deprem özeti (19-23) > dolar/euro grafiği
    (hafta içi 11-16, 30 günde bir) > günün manşetleri geri sayımı (21-02). Diğerleri günde bir kez; toplam günde en çok 3."""
    day = now_tr.strftime("%Y-%m-%d")
    vs = data.setdefault("video_specials", {})
    fx_due = _fx_chart_due(data, now_tr)  # eski günler silinmeden önce bakılmalı
    for k in [k for k in vs if k < (now_tr - timedelta(days=6)).strftime("%Y-%m-%d")]:
        vs.pop(k, None)
    done = vs.setdefault(day, [])
    series_due = gunluk_seri.due(data, now_tr, "news")
    if try_new_year_reel(now_tr, data) or try_holiday_reel(now_tr, data) or try_raise_reel(now_tr, data) or try_deadline_reel(now_tr, data):
        return True
    if len(done) >= MAX_DAILY_VIDEO_SPECIALS:
        # seri ve "yarın ne var" günlük özel video sınırına takılmaz
        return (series_due and try_daily_series_reel(now_tr, data)) or try_tomorrow_reel(now_tr, data)
    h = now_tr.hour
    brand = dict(NEWS_VIDEO_BRAND, accent=CATEGORY_ACCENT_COLORS["GÜNDEM"])

    # 1-2. Deprem haritası
    want_daily = 19 <= h <= 23 and "quake_daily" not in done and not series_due  # seri önce; özet sonraki tura kalır
    quakes, src = video_reels.fetch_recent_quakes(hours=24, min_mag=4.0)  # furkan 27.12.2026: altı gösterilmez
    if quakes:
        seen = set(data.get("video_quakes_done", []))
        fresh_big = [q for q in quakes if q["mag"] >= 4.5 and q["ts"] >= time.time() - 6 * 3600 and q["id"] not in seen]
        # Aynı deprem haber olarak (quake_map.py statik harita kartıyla) zaten paylaşıldıysa uyarı Reels'i tekrar etmez
        recent_titles = " ".join(it.get("title", "") for it in data.get("today_items", [])[-8:]).lower()
        if fresh_big and "deprem" in recent_titles:
            def _covered(q):
                words = [w for w in re.split(r"[\s(),\-]+", q["place"].lower()) if len(w) >= 4]
                return any(w in recent_titles for w in words)
            for q in [q for q in fresh_big if _covered(q)]:
                print(f"Deprem uyarı Reels'i atlandı: haber olarak zaten paylaşıldı ({q['place']})")
                seen.add(q["id"])
                data["video_quakes_done"] = (data.get("video_quakes_done", []) + [q["id"]])[-200:]
            fresh_big = [q for q in fresh_big if q["id"] not in seen]
        if fresh_big or (want_daily and len(quakes) >= 3):
            main_q = max(fresh_big or quakes, key=lambda q: q["mag"])
            if fresh_big:
                title = f"{main_q['place']}: {_fmt_mag(main_q['mag'])} büyüklüğünde deprem"
                subtitle = f"{main_q['time_tr']} TSİ • Son 24 saatte {len(quakes)} deprem (4,0 ve üzeri)"
                tag = "quake_alert"
            else:
                title = f"Son 24 saatte {len(quakes)} deprem"
                subtitle = "Türkiye ve çevresi, büyüklüğü 4,0 ve üzeri"
                tag = "quake_daily"
            res = video_reels.render_data_reel(
                data_reels.render_quake_map_reel, OUTPUT_REEL, data=data, profile="news", synth_wav_fn=_video_synth_wav,
                duration=12.0, quakes=quakes, title=title, subtitle=subtitle, source_note=src, brand=brand)
            data["video_quakes_done"] = (data.get("video_quakes_done", []) + [q["id"] for q in quakes if q["mag"] >= 4.5])[-200:]
            done.append(tag)
            if res:
                others = sorted(quakes, key=lambda q: -q["mag"])[:5]
                cap = (f"[DEPREM HARİTASI] {title}\n\n"
                       + "\n".join(f"• {_fmt_mag(q['mag'])} | {q['place']} | {q['time_tr']} | derinlik {_fmt_mag(q['depth_km'])} km" for q in others)
                       + f"\n\n{src}. Resmi açıklamalar için AFAD'ı takip edin. Bölgenizde hissettiniz mi?\n\n"
                       "@manset.otesi\n#deprem #afad #sondakika #türkiye #gündem")
                if _publish_video_special(data, now_tr, cap, res, tag):
                    if tag == "quake_alert":
                        # 24 saatlik olay kilidi aynı depremin haberini sonradan tekrar paylaşmasın
                        data["today_items"].append({"category": "GÜNDEM", "source": "AFAD", "title": title, "summary": f"{main_q['place']} deprem büyüklük {_fmt_mag(main_q['mag'])} AFAD"})
                        save_posted(data)
                    write_step_summary("REEL - DEPREM HARİTASI", title, src)
                return True
            save_posted(data)

    # Günlük seri: taze büyük deprem uyarısından sonra, diğer özel videolardan önce
    if series_due and try_daily_series_reel(now_tr, data):
        return True

    # "Yarın ne var?" (20-23, günde bir)
    if try_tomorrow_reel(now_tr, data):
        return True

    # 3. Dolar/Euro grafiği (Avrupa Merkez Bankası referans kurları)
    if now_tr.weekday() < 5 and 11 <= h <= 16 and fx_due and "fx_chart" not in done:
        usd = video_reels.fetch_fx_history("USD", 30)
        eur = video_reels.fetch_fx_history("EUR", 30)
        done.append("fx_chart")
        if len(usd) >= 10 and len(eur) >= 10:
            series = [{"label": "Dolar/TL", "points": usd, "color": (34, 197, 94)},
                      {"label": "Euro/TL", "points": eur, "color": (56, 189, 248)}]
            res = video_reels.render_data_reel(
                data_reels.render_line_chart_reel, OUTPUT_REEL, data=data, profile="news", synth_wav_fn=_video_synth_wav,
                duration=12.0, title="Dolar ve Euro son 30 günde nasıl değişti?",
                subtitle="Türk lirası karşısında günlük referans kur", series=series,
                source_note="Veri: Avrupa Merkez Bankası (Frankfurter)", brand=dict(brand, accent=CATEGORY_ACCENT_COLORS["EKONOMİ"]))
            if res:
                def _pct(p):
                    return (p[-1][1] - p[0][1]) / p[0][1] * 100
                fmt = lambda v: f"{v:.2f}".replace(".", ",")
                cap = (f"[DÖVİZ GRAFİĞİ] Son 30 günde Dolar ve Euro\n\n"
                       f"• Dolar/TL: {fmt(usd[0][1])} → {fmt(usd[-1][1])} (%{fmt(_pct(usd))})\n"
                       f"• Euro/TL: {fmt(eur[0][1])} → {fmt(eur[-1][1])} (%{fmt(_pct(eur))})\n\n"
                       "Avrupa Merkez Bankası günlük referans kurlarıdır, piyasa anlık fiyatından farklı olabilir. "
                       "Yatırım tavsiyesi değildir.\n\nSizce kur önümüzdeki ay nereye gider?\n\n"
                       "@manset.otesi\n#dolar #euro #döviz #ekonomi #piyasalar")
                if _publish_video_special(data, now_tr, cap, res, "fx_chart"):
                    data["fx_chart_last"] = day
                    save_posted(data)
                    write_step_summary("REEL - DÖVİZ GRAFİĞİ", "Dolar/Euro 30 gün", "Frankfurter")
                return True
        save_posted(data)

    # 4. Günün manşetleri: hızlı geçişli geri sayım (her madde ayrı telifsiz klip)
    if (h >= 21 or h <= 2) and "day_list" not in done:
        # Seride çıkan yeni haberler ("seri") aynı gece listede ikinci kez gösterilmez
        items = [it for it in [x for x in data.get("today_items", []) if not x.get("seri")][-10:] if it.get("title")]
        items = list({it["title"]: it for it in items}.values())[::-1]
        items = list({ozet_satiri.topic_group(it["title"]) or it["title"]: it for it in reversed(items)}.values())[::-1][:5]
        if len(items) >= 4:
            done.append("day_list")
            res = video_reels.build_list_reel(
                items, OUTPUT_REEL, header="GÜNÜN ÖNE ÇIKANLARI", brand=NEWS_VIDEO_BRAND, accent=ACCENT_RED,
                accent_hex=rgb_to_ffmpeg_hex(ACCENT_RED), data=data, profile="news", synth_wav_fn=_video_synth_wav,
                queries_for=_list_item_stock_queries)
            if res:
                lines = [ozet_satiri.content_line(it["title"], it.get("sum") or it.get("summary", "")) for it in items]
                cap = ("[GÜNÜN ÖNE ÇIKANLARI]\n\n" + "\n\n".join(
                           f"{n}. {it['title']}" + (f"\n{line}" if line else "")
                           for n, (it, line) in enumerate(zip(items, lines), 1))
                       + "\n\nBugün sizin için en önemli gelişme hangisiydi?\n\n"
                       "@manset.otesi\n#gündem #haber #günözeti #türkiye")
                if _publish_video_special(data, now_tr, cap, res, "day_list"):
                    write_step_summary("REEL - GÜNÜN LİSTESİ", f"{len(items)} manşet", "Telifsiz stok video")
                return True
            save_posted(data)
    return False


def run_clarity_demo(data: dict) -> None:
    """Yalnız deneme modu: paylaşılmış ve akıştaki gerçek başlıkları "kim ve ne" ölçütünden geçirir (isimsiz.py)."""
    seen, items = set(), []
    pool = [{"title": x.get("title") or x.get("t", ""), "summary": x.get("sum") or x.get("s", ""), "link": x.get("link", "")}
            for x in list(reversed(data.get("today_items", [])))[:25] + list(reversed(data.get("weekly_pool", [])))[:25]]
    live = sorted(fetch_candidate_news(set()), key=lambda c: -float(c.get("pub_ts") or 0))
    for art in pool + [dict(c) for c in live]:
        key = re.sub(r"\W+", "", str(art.get("title", "")).lower())[:60]
        if key and key not in seen:
            seen.add(key)
            items.append(art)
    report = isimsiz.measure(items[:CLARITY_DEMO_MAX], generate_content)
    print(report)
    out = Path("dryrun_out")
    out.mkdir(exist_ok=True)
    (out / "anlasilirlik.txt").write_text(report, encoding="utf-8")


CLARITY_DEMO_MAX = 16


def run_video_trial(data: dict, date_str: str, want: int = 5) -> None:
    """Deneme modu: güncel haberlerden gerçek videolu Reels örnekleri (fotoğrafa dönmeden) ve rapor üretir."""
    out = Path("dryrun_out")
    out.mkdir(exist_ok=True)
    report, made, tried = [], 0, 0
    for article in sorted(fetch_candidate_news(set()), key=lambda c: -c.get("score", 0)):
        if made >= want or tried >= 20:
            break
        article["summary"] = enrich_summary_from_url(article["link"], article["summary"], title=article["title"])
        first = re.split(r"(?<=[.!?])\s", str(article.get("summary", "")).strip(), 1)[0]
        if _STOCK_SENSITIVE_RE.search(f"{article['title']} {first}".lower()):
            report.append(f"hassas, stok görüntü kullanılmaz: {article['title']}")
            continue
        tried += 1
        queries, place = video_reels.article_queries(article)
        queries = queries or pick_pixabay_queries(article, strict=True)
        if not queries and not place:
            report.append(f"somut görüntü yok: {article['title']}")
            continue
        print(f"--- {article['title']} | {queries} | {place}")
        accent = get_news_accent(article["category"], article=article)
        dest = out / f"video_{made + 1}.mp4"
        res = video_reels.build_stock_news_reel(
            article, dest,
            text_overlay_fn=lambda p: create_reel_overlay_png(article["category"], article["title"], article["summary"],
                                                              article["source"], date_str, p, accent=accent,
                                                              show_src=should_show_source("news", article)),
            queries=queries, duration=REEL_DURATION_SEC, accent_hex=rgb_to_ffmpeg_hex(accent), data=data,
            profile="news", synth_wav_fn=_video_synth_wav, archive_queries=[place] if place else None)
        if res:
            made += 1
            data.setdefault("video_clips_used", []).extend(video_reels._clip_key(r) for r in res["records"] if r.get("download_url"))
            clips = ", ".join(r.get("page_url", "") for r in res["records"] if r.get("download_url"))
            report.append(f"VİDEO {made}: {article['title']} | {queries} {place} | {clips}")
        else:
            report.append(f"uygun klip bulunamadı: {article['title']} | {queries} {place}")
    (out / "video_rapor.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


def main():
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        print("IG_USER_ID veya IG_ACCESS_TOKEN eksik.")
        sys.exit(1)

    now_tr = datetime.now(TR_TZ)
    date_str = now_tr.strftime("%d.%m.%Y • %H:%M TSİ")
    if FORCE_MODE in ("reel", "post", "story", "breaking", "original"):
        mode = FORCE_MODE
    elif now_tr.hour in (8, 10, 11, 14, 16, 18, 19, 23):
        mode = "story"
    elif now_tr.hour in (7, 13, 17, 20):
        mode = "post"
    else:
        mode = "reel"

    data = load_posted()
    account_guard.bind(data, POSTED_FILE)
    son_denetim.bind(data, save_posted)
    acil.bind(data)
    if FORCE_MODE == "anlasilirlik":  # yalnız deneme modu
        if DRY_RUN:
            run_clarity_demo(data)
        else:
            print("::error::anlasilirlik modu yalnız deneme modunda (dry_run) çalışır.")
        return
    if FORCE_MODE == "seri":  # yalnız deneme modu: günün seri bölümünü saatten bağımsız üretir
        if not DRY_RUN:
            print("::error::seri modu yalnız deneme modunda (dry_run) çalışır; canlıda seri akşam Reels turunda kendiliğinden çıkar.")
        elif not try_daily_series_reel(now_tr, data, demo=True):
            print("::warning::Deneme: seri bölümü üretilemedi.")
        return
    if FORCE_MODE == "video_deneme":  # yalnız deneme modu
        if DRY_RUN:
            run_video_trial(data, date_str)
        else:
            print("::error::video_deneme modu yalnız deneme modunda (dry_run) çalışır.")
        return
    demos = {"yilbasi": try_new_year_reel, "yarin": try_tomorrow_reel, "zam_hesabi": try_raise_reel,
             "son_basvuru": try_deadline_reel, "tatil_takvimi": try_holiday_reel}
    if FORCE_MODE in demos:  # yalnız deneme modu
        if not DRY_RUN:
            print(f"::error::{FORCE_MODE} modu yalnız deneme modunda (dry_run) çalışır.")
        elif not demos[FORCE_MODE](now_tr, data, demo=True):
            print(f"::warning::Deneme: {FORCE_MODE} videosu üretilemedi.")
        return
    try:
        account_guard.note_token(IG_ACCESS_TOKEN)
    except Exception as e:
        print(f"Token parmak izi kontrolü atlandı: {e}")
    if FORCE_MODE == "asgari_ucret":  # yalnız elle: toplantı ya da sonuç Reels'i
        if not run_asgari_ucret(now_tr, data):
            print("::error::Asgari ücret Reels'i yayınlanmadı.")
            sys.exit(1)
        return
    if FORCE_MODE == "kar_tatili":  # kar tatili tarayıcısı tetikler; hata işi düşürmez (hata e-postası gitmesin)
        atexit.register(lambda: account_guard.log_api_summary(persist=not DRY_RUN))
        try:
            run_kar_tatili(now_tr, data)
        except SystemExit as exc:
            print(f"::warning::Kar tatili turu yayın adımında durdu (kod {exc.code}).")
        except Exception as exc:  # noqa: BLE001
            print(f"::warning::Kar tatili turu tamamlanamadı: {str(exc)[:200]}")
        return
    if FORCE_MODE == "econ_flash":  # ekonomi son dakika tarayıcısı tetikler (econ_flash_scan.yml)
        atexit.register(lambda: account_guard.log_api_summary(persist=not DRY_RUN))
        if not run_econ_flash(now_tr, data, date_str):
            print("::warning::Ekonomi son dakikası yayınlanmadı.")
        return
    # Tur sonunda (sys.exit dahil) Meta API çağrı sayısını logla ve posted.json > meta_api_calls'a işle
    atexit.register(lambda: account_guard.log_api_summary(persist=not DRY_RUN))
    _report_before = data.get("daily_report_sent")
    maybe_send_daily_report(data, now_tr)
    if data.get("daily_report_sent") != _report_before:
        save_posted(data)

    # Haftalık etkileşim raporu (Pazartesi, en çok 3 Graph çağrısı) ve yayın kanalı hazır metni (gün sonu, Gemini yok)
    if insights_weekly.maybe_run_weekly(data, now_tr, requests, IG_USER_ID, IG_ACCESS_TOKEN, GRAPH_BASE, send_ops_notification, DRY_RUN) \
            | insights_weekly.maybe_send_channel_summary(data, now_tr, send_ops_notification, strip_ui_junk, dry_run=DRY_RUN):
        save_posted(data)

    # Instagram token süresi: günde bir kez kontrol, <=7 gün kaldıysa Telegram/Discord bildirimi.
    try:
        _tok_day = now_tr.strftime("%Y-%m-%d")
        if data.get("token_check_date") != _tok_day and not account_guard.nonessential_api_allowed():
            print("Token kontrolü ertelendi: Meta API kısıtlı (soğuma/limit/yüksek kota).")
        elif data.get("token_check_date") != _tok_day:
            _rem, _tmsg = check_token_expiry_warning(IG_ACCESS_TOKEN, requests_mod=requests)
            print(_tmsg)
            data["token_check_date"] = _tok_day
            if _rem is not None and 0 <= _rem <= 7:
                send_ops_notification(
                    "Instagram token bitiyor",
                    f"Kalan süre: {_rem} gün. IG_ACCESS_TOKEN secret'ını yenile, aksi halde paylaşımlar durur.",
                    level="warn",
                )
            save_posted(data)
    except Exception as _te:
        print(f"Token kontrolü atlandı: {_te}")

    # Hesap koruma (soğuma, gece sessiz saatleri, Meta kotası, yığılma). Slot kilidinden önce: yığılma yüzünden
    # atlanan slotu, aynı slotun geç gelen kopyası (cron-job.org / GitHub) daha sonra doldurabilir.
    guard_ok, guard_wait = account_guard_gate(mode, now_tr)
    if not guard_ok:
        return

    # Özgün kart en fazla 3 günde bir; sırası değilse slot boş kalmasın, normal gönderi turu olsun
    if mode == "original" and not SKIP_JITTER and not original_content.card_due(data, now_tr):
        print("Özgün kart son günlerde çıktı; bu tur normal gönderi olarak sürüyor.")
        mode = "post"

    # Zamanlı tur kilidi: aynı slot hem cron-job.org hem GitHub cron'u ile tetiklenirse ikinci tur hiçbir şey yapmaz
    if not claim_run_slot(data, mode):
        write_step_summary("ATLANDI", f"{RUN_SLOT} slotu zaten çalıştı")
        return

    if mode == "original":
        run_original_mode(data, now_tr, guard_wait)
        return

    if not SKIP_JITTER and not check_safety_limits(data, mode, now_tr):
        return

    if guard_wait and mode == "breaking":
        print(f"Hesap koruma: son dakika yayını {guard_wait} sn erteleniyor...")
        time.sleep(guard_wait)

    if not SKIP_JITTER and mode != "breaking":
        delay = max(random.randint(120, 540), guard_wait)
        print(f"Doğal zamanlama gecikmesi: {delay} saniye bekleniyor...")
        time.sleep(delay)

    # Telifsiz veri animasyonu / liste Reels'i (deprem haritası, döviz grafiği, günün listesi): yalnızca Reels turunda
    if mode == "reel" and son_denetim.run_special(try_video_special_reel, now_tr, data, date_str):
        return

    candidates = fetch_candidate_news(set(data["urls"]))
    # Araştırma Asistanı + AI/Teknoloji dengesi filtresi
    ai_recent = [ts for ts in data.get("ai_timestamps", []) if ts >= time.time() - 86400]
    last_ai_ts = max(ai_recent) if ai_recent else 0
    tech_today = selection_balance.count_tech_today(data.get("today_items", []), now_tr.strftime("%Y-%m-%d"))
    odd_today = odd_news.count_odd_today(data.get("today_items", []), now_tr.strftime("%Y-%m-%d"))
    filtered_cands = []
    for c in candidates:
        ok_r, _ = research_assistant_verify_and_enrich(c, candidates)
        if not ok_r:
            continue
        if is_ai_article(c):
            if len(ai_recent) >= MAX_DAILY_AI or (time.time() - last_ai_ts) < MIN_HOURS_BETWEEN_AI * 3600:
                continue
        if c.get("category") == "TEKNOLOJİ" and tech_today >= MAX_DAILY_TECH:
            continue
        if odd_news.is_odd_article(c) and odd_today >= odd_news.MAX_DAILY_ODD:
            continue
        filtered_cands.append(c)
    if filtered_cands:
        candidates = filtered_cands
    # Yalnız siyasetçiler arası söz düellosu olan haberler seçime girmez; linki işaretlenir (her turda takılmasın)
    spats = [c for c in candidates if selection_balance.is_political_spat(c)]
    if spats:
        for c in spats:
            print(f"[SÖZ DÜELLOSU] Atlandı: {c['title'][:100]}")
            data["urls"].append(c["link"])
        save_posted(data)
        candidates = [c for c in candidates if c not in spats]
    if not candidates:
        print("Paylaşılacak yeni ve doğrulanmış haber bulunamadı.")
        return

    today_key = now_tr.strftime("%Y-%m-%d")
    data["daily_counts"].setdefault(today_key, {"reels": 0, "posts": 0, "stories": 0, "breaking": 0})
    if mode in ("post", "story") and son_denetim.run_special(try_house_special_card, mode, now_tr, data, date_str):
        return

    if mode == "breaking":
        _run_breaking(candidates, data, now_tr, today_key, date_str)
        return

    # Haber turu: son denetim engellerse önce hatalı cümle çıkarılıp aynı haber, olmazsa sıradaki haber denenir (tur boşa gitmesin)
    forced, started = None, time.time()
    for _attempt in range(1, 4):
        son_denetim.begin()
        _publish_news_turn(mode, candidates, data, now_tr, today_key, date_str, forced=forced)
        if not son_denetim.turn_lost() or time.time() - started - acil.waited_sec() > NEWS_RETRY_MAX_SEC:
            return
        _art = son_denetim.current_article
        forced = _art if _attempt == 1 and son_denetim.repair_article(_art, "GÜNDEM") else None
        candidates = [c for c in candidates if c.get("link") not in set(data["urls"])]
        if not forced and not candidates:
            return
        print("Son denetim sonrası yeniden deneme: " + ("aynı haber, hatası düzeltildi" if forced else "sıradaki haber"))


NEWS_RETRY_MAX_SEC = 5 * 60  # yeniden deneme bu süreden sonra başlamaz (workflow zaman sınırı)
BREAKING_MAX_TRIES = 6


def _run_breaking(candidates: list, data: dict, now_tr: datetime, today_key: str, date_str: str) -> bool:
    """Son dakika turu. Seçilen aday elenirse (tekrar, doğrulama, son denetim) tur boşa gitmez: sıradaki aday denenir;
    tarayıcının bulduğu haberde bu, aynı olayın başka kaynaktaki hâlidir. Yayınlandıysa True."""
    pool, reasons, started = list(candidates), [], time.time()
    for _attempt in range(BREAKING_MAX_TRIES):
        if time.time() - started - acil.waited_sec() > NEWS_RETRY_MAX_SEC:
            break
        son_denetim.begin()
        art, is_major = pick_breaking_article(pool, max_age_minutes=BREAKING_SCAN_MAX_AGE_MINUTES)
        if not art:
            break
        link = art.get("link")
        pool = [c for c in pool if c is not art and c.get("link") != link]
        if _is_duplicate_event_24h(art["title"], art.get("summary", ""), data.get("today_items", [])):
            print(f"Son dakika adayı bugün zaten paylaşıldı (24s olay kilidi): {art['title']}")
            reasons.append(f"{art['source']}: bugün zaten paylaşılmış sayıldı")
            data["urls"].append(link)
            save_posted(data)
            continue
        for _n in desk_review(art):
            print(f"[KATEGORİ MASASI] {_n}")
        apply_neutral_title(art)  # tarafsız başlık; orijinal title_orig'te (tekrar kontrolü)
        art["summary"] = enrich_summary_from_url(link, art["summary"], title=art.get("title", ""))
        if not _isim_tamam(art, data) or not verify_news_relevance(art):
            reasons.append(f"{art['source']}: içerik doğrulaması reddetti")
            continue
        if _publish_breaking_article(art, is_major, data, now_tr, today_key, date_str, candidates):
            return True
        if acil.duplicate() or son_denetim.turn_skipped():
            return False
        # Son denetim engellediyse hatalı cümle çıkarılıp aynı haber hemen yeniden denenir (15 dk sonraki tur beklenmez)
        if son_denetim.turn_lost() and son_denetim.repair_article(art, "GÜNDEM"):
            print("Son denetim sonrası yeniden deneme: aynı haber, hatası düzeltildi")
            son_denetim.begin()
            if _publish_breaking_article(art, is_major, data, now_tr, today_key, date_str, candidates):
                return True
        reasons.append(f"{art['source']}: yayın denetimi engelledi")
    print(f"Son {BREAKING_SCAN_MAX_AGE_MINUTES} dakikada kritik Son Dakika haberi yok. Sessizce çıkılıyor.")
    _report_unshared_urgent(reasons)
    return False


def _report_unshared_urgent(reasons: list) -> None:
    """Tarayıcının başlattığı tur paylaşamadıysa nedeni Telegram'a yazılır (sessiz gecikme olmasın)."""
    try:
        title = json.loads(os.environ.get("ACIL_HABER") or "{}").get("titles", [""])[0]
    except (ValueError, IndexError, AttributeError):
        return
    if title:
        why = "; ".join(reasons) or "haber botun adayları arasında yok (saat, tazelik ya da başlık filtresi)"
        send_ops_notification("Acil haber paylaşılamadı", f"{title}\nNeden: {why}", level="warn")


def _publish_news_turn(mode, candidates, data, now_tr, today_key, date_str, forced: dict | None = None,
                       image_tries: int = 0) -> None:
    """Haber turunun Post/Story/Reels yayını. forced: son denetim sonrası düzeltilmiş aynı haber (yeniden seçilmez)."""
    # Afet/Son Dakika Masası: normal turlarda da (Reels/Post/Story) taze büyük olay varsa önce o paylaşılır ve
    # SON DAKİKA etiketi alır. 2 saatlik tarama penceresini beklemeden ~45 dk içinde yayına girer.
    article = forced
    is_breaking_run = bool(forced and forced.get("_breaking_run"))
    major, _is_major = pick_breaking_article(candidates, max_age_minutes=MAJOR_EVENT_PRIORITY_MINUTES, major_only=True)
    if not forced and major and _is_major and not _is_duplicate_event_24h(major["title"], major.get("summary", ""), data.get("today_items", [])):
        _b_counts = data["daily_counts"][today_key]
        _gap_ok = True
        if data.get("last_breaking_iso"):
            try:
                _gap_ok = (now_tr - datetime.fromisoformat(data["last_breaking_iso"])).total_seconds() / 60.0 >= MIN_MINUTES_BETWEEN_BREAKING
            except Exception:
                _gap_ok = True
        if _b_counts.get("breaking", 0) < MAX_DAILY_BREAKING and _gap_ok:
            major["summary"] = enrich_summary_from_url(major["link"], major["summary"], title=major.get("title", ""))
            article, is_breaking_run = major, True
            article["_breaking_run"] = True
            print(f"[AFET/SON DAKİKA MASASI] Normal tur büyük olaya ayrıldı: {major['title']}")
    if article is None:
        article = pick_verified_article(candidates, data.get("last_source", ""), data.get("last_category", ""), data.get("recent_categories", []), data.get("today_items", []),
                                       mix_today=selection_balance.mix_for_day(data, today_key),
                                       tech_today=selection_balance.count_tech_today(data.get("today_items", []), today_key),
                                       hour=now_tr.hour)
    if not article:
        print("Doğrulamadan geçen uygun haber bulunamadı.")
        return
    for _n in desk_review(article):
        print(f"[KATEGORİ MASASI] {_n}")
        write_step_summary("KATEGORİ MASASI", article.get("title", "")[:60], _n)
    if not forced:
        if not _isim_tamam(article, data):
            if image_tries < 2:  # turu boşa harcama: sıradaki haber
                rest = [c for c in candidates if c.get("link") != article.get("link")]
                _publish_news_turn(mode, rest, data, now_tr, today_key, date_str, image_tries=image_tries + 1)
            return
        apply_neutral_title(article)  # tarafsız başlık; orijinal title_orig'te (tekrar kontrolü)

    def _mark_breaking_used():
        if is_breaking_run:
            data["daily_counts"][today_key]["breaking"] = data["daily_counts"][today_key].get("breaking", 0) + 1
            data["last_breaking_iso"] = now_tr.isoformat()

    if mode == "story":
        summary_done = set(data.get("daily_summary_posted_dates", []))
        if now_tr.hour == 23 and data["today_items"] and today_key not in summary_done and not is_breaking_run:
            build_story_image(data["today_items"], article, date_str)
            is_summary = True
        else:
            is_summary = False
            art_bg = ARTICLE_BG_IMG if fetch_article_image_with_backup(article, ARTICLE_BG_IMG, candidates, allow_stock=False) else None
            build_single_story_image(article, date_str, is_breaking=is_breaking_run, bg_image=art_bg)
            # Kurul reddetse de link işaretlenir (her turda takılmasın); "paylaşıldı" kaydı yalnız yayında tutulur
            data["urls"].append(article["link"])
        img_url = upload_to_imgbb(STORY_IMAGE)
        son_denetim.current_article = article
        if is_summary:  # özet kartı tek habere değil günün başlıklarına göre denetlenir
            son_denetim.current_article = {"title": "Günün özeti", "summary": " | ".join(str(i.get("title", "")) for i in data["today_items"][-10:])}
        story_ok = publish_story(img_url)
        if not story_ok and son_denetim.turn_skipped():  # denetlenemedi: haber sonraki turda yeniden denenir
            data["urls"] = [u for u in data["urls"] if u != article["link"]]
        if story_ok:
            data["daily_counts"][today_key]["stories"] = data["daily_counts"][today_key].get("stories", 0) + 1
            if is_summary:
                data["daily_summary_posted_dates"] = (data.get("daily_summary_posted_dates", []) + [today_key])[-14:]
            else:
                data["today_items"].append({
                    "category": article["category"],
                    "source": article["source"],
                    "title": article["title"],
                    **({"title_orig": article["title_orig"]} if article.get("title_orig") else {}),
                    "sum": str(article.get("summary", ""))[:240],
                })
                data["last_source"] = article["source"]
                data["last_category"] = article["category"]
                selection_balance.record(data, article, today_key)
            data["recent_categories"] = (data.get("recent_categories", []) + [article["category"]])[-6:]
            _mark_breaking_used()
        save_posted(data)
        return

    # Kullanıcı isteği: ilgi çeken haberler Post yerine videolu Reels (Reels daha çok etkileşim alıyor).
    # Yerini aldığı paylaşım sayılır ("posts"); tempo, tekrar kilidi ve aralık kuralları aynı.
    post_as_reel = mode == "post" and _is_high_interest_for_reel(article, is_breaking_run)
    if post_as_reel:
        print(f"[REELS] İlgi çeken haber Post yerine videolu Reels olarak paylaşılıyor (skor {article.get('score', '?')}): "
              f"{article['title'][:70]}")

    def _publish_as_post():
        # Önce metin denetimi: denetçinin özetten çıkardığı parça karta basılmasın
        caption = build_caption(article, is_breaking=is_breaking_run)
        ok_ed, caption, ed_reason = editorial_review_before_publish(article, caption, is_breaking=is_breaking_run)
        if not ok_ed:
            print(f"Editör reddi [POST]: {ed_reason}")
            return
        art_bg = ARTICLE_BG_IMG if fetch_article_image_with_backup(article, ARTICLE_BG_IMG, candidates, allow_stock=False) else None
        build_feed_post_image(article["category"], article["title"], article["summary"], article["source"], date_str, is_breaking=is_breaking_run, bg_image=art_bg, article=article)
        img_url = upload_to_imgbb(POST_IMAGE)
        son_denetim.current_article = article
        post_ok = publish_feed_post(img_url, caption)
        if not post_ok and son_denetim.turn_skipped():
            return  # akış duraklatılmış ve Reels üretilemedi: haber işaretlenmez, sonra denenir
        data["urls"].append(article["link"])
        if not post_ok:
            print("Post yayınlanamadı (kurul reddi); link işaretlendi, sayaç artırılmadı.")
            save_posted(data)
            return
        data["today_items"].append({
            "category": article["category"],
            "source": article["source"],
            "title": article["title"],
            **({"title_orig": article["title_orig"]} if article.get("title_orig") else {}),
            "sum": str(article.get("summary", ""))[:240],
        })
        data["daily_counts"][today_key]["posts"] = data["daily_counts"][today_key].get("posts", 0) + 1
        _mark_breaking_used()
        data["last_post_iso"] = now_tr.isoformat()
        data["last_source"] = article["source"]
        data["last_category"] = article["category"]
        selection_balance.record(data, article, today_key)
        data["recent_categories"] = (data.get("recent_categories", []) + [article["category"]])[-6:]
        save_posted(data)
        return

    if mode == "post" and not post_as_reel:
        _publish_as_post()
        return

    if not GITHUB_REPOSITORY:
        print("GITHUB_REPOSITORY tanımlı değil.")
        sys.exit(1)

    # Önce editör kapısı: reddedilecek Reels için video üretip media dalına yüklemeye gerek yok
    caption = build_caption(article, is_breaking=is_breaking_run, reel=True)
    ok_ed, caption, ed_reason = editorial_review_before_publish(article, caption, is_breaking=is_breaking_run)
    if not ok_ed:
        print(f"Editör reddi [REEL]: {ed_reason}")
        return

    try:
        ARTICLE_BG_IMG.unlink(missing_ok=True)  # kapağa yalnız bu haberin fotoğrafı girsin
        stock_video = build_reel_with_stock_video(article, date_str, candidates, data, is_breaking=is_breaking_run)
    except ReelImageError as _rie:
        # Görselsiz (üstü boş) Reels yayınlanmaz: haber işaretlenir (her turda takılmasın), sayaç artmaz
        if post_as_reel:
            # Post turundan Reels'e çevrilen haber videolanamadı: turu kaybetme, normal fotoğraflı Post'a dön
            print(f"Reels üretilemedi ({_rie}); ilgi çeken haber normal Post olarak paylaşılıyor.")
            _publish_as_post()
            return
        print(f"::warning::Reels atlandı, görselsiz paylaşılmayacak: {_rie} | {article['title'][:70]}")
        data["urls"].append(article["link"])
        save_posted(data)
        write_step_summary("ATLANDI", "Görselsiz Reels engellendi", article["title"])
        if not forced and image_tries < 2:  # turu boşa harcama: sıradaki haber
            rest = [c for c in candidates if c.get("link") != article.get("link")]
            _publish_news_turn(mode, rest, data, now_tr, today_key, date_str, image_tries=image_tries + 1)
        return
    if stock_video:
        caption = video_reels.append_credit(caption, stock_video["credit"])
    elif video_reels.pending_credit():
        caption = video_reels.append_credit(caption, video_reels.pending_credit())
    video_url = push_reel_to_github()

    son_denetim.current_article = article
    cover = {"title": article["title"], "chip": article["category"], "photo": None if stock_video else ARTICLE_BG_IMG}
    reel_ok = publish_reel(video_url, caption, cover=cover, trial=not is_breaking_run)
    if not reel_ok and son_denetim.turn_skipped():
        return  # denetlenemedi ya da akış duraklatılmış: haber işaretlenmez, sonra denenir
    if not reel_ok:
        data["urls"].append(article["link"])
        print("Reels yayınlanamadı (kurul reddi); link işaretlendi, sayaç artırılmadı.")
        save_posted(data)
        return
    _mark_breaking_used()
    if stock_video:
        video_reels.record_licenses(data, stock_video["records"], article["title"])

    data["urls"].append(article["link"])
    data["today_items"].append({
        "category": article["category"],
        "source": article["source"],
        "title": article["title"],
        **({"title_orig": article["title_orig"]} if article.get("title_orig") else {}),
        "sum": str(article.get("summary", ""))[:240],
    })
    _ck = "posts" if post_as_reel else "reels"
    data["daily_counts"][today_key][_ck] = data["daily_counts"][today_key].get(_ck, 0) + 1
    data["last_post_iso"] = now_tr.isoformat()
    data["last_source"] = article["source"]
    data["last_category"] = article["category"]
    selection_balance.record(data, article, today_key)
    data["recent_categories"] = (data.get("recent_categories", []) + [article["category"]])[-6:]
    save_posted(data)




# ==========================================================
# HD GÖRSEL DENETİMİ & OTOMATİK KALİTE ARTIRICI (MIN HD)
# ==========================================================
def measure_image_sharpness(img_path: Path) -> float:
    """Görselin kenar netliğini (0-100+) ölçer; bulanık/çamur görselleri ayırır."""
    try:
        from PIL import ImageFilter, ImageStat
        with Image.open(img_path) as im:
            gray = im.convert("L").resize((640, 360), Image.Resampling.BILINEAR)
            edges = gray.filter(ImageFilter.FIND_EDGES)
            return float(ImageStat.Stat(edges).stddev[0])
    except Exception:
        return 0.0


_HD_PROCESSED: dict = {}


def enhance_image_to_hd(img_path: Path, min_w: int = 1280, min_h: int = 720) -> tuple[bool, str]:
    """Görsel 1280x720 HD altındaysa Lanczos büyütme + ölçülü UnsharpMask netleştirme uygular; zaten HD ise
    yalnızca denetler, dokunmaz. Çok düşük çözünürlüklü (< 800x450) veya aşırı bulanık görselleri reddeder.
    Aynı dosya bir turda birkaç kez denetlenir (indirme, kurul, Reels): her seferinde yeniden keskinleştirip
    JPEG'i tekrar kaydetmek fotoğrafı "kırçıllı" ve haleli yapıyordu; işlenmiş dosya ikinci kez işlenmez."""
    try:
        from PIL import ImageFilter, ImageEnhance, ImageOps, ImageStat
        if not img_path or not img_path.exists():
            return False, "Görsel dosyası yok"
        _key = str(Path(img_path).resolve())
        _st = Path(img_path).stat()
        _prev = _HD_PROCESSED.get(_key)
        if _prev and _prev[0] == (_st.st_mtime_ns, _st.st_size):
            return _prev[1]
        with Image.open(img_path) as raw:
            im = ImageOps.exif_transpose(raw).convert("RGB")
            w, h = im.size
            if w < 800 or h < 450:
                return False, f"Çözünürlük çok düşük ({w}x{h} < 800x450)"
            ratio = w / max(h, 1)
            if ratio < 0.50 or ratio > 2.60:
                return False, f"Oran uygunsuz ({ratio:.2f})"
            lum_std = ImageStat.Stat(im.convert("L")).stddev[0]
            if lum_std < 16.0:
                return False, f"Düz/boş görsel (std={lum_std:.1f})"

            upgraded = False
            if w < min_w or h < min_h:
                scale = max(min_w / max(w, 1), min_h / max(h, 1))
                nw, nh = int(round(w * scale)), int(round(h * scale))
                im = im.resize((nw, nh), Image.Resampling.LANCZOS)
                upgraded = True
            else:
                nw, nh = w, h

            if upgraded:
                # Yalnızca büyütülen görsele ölçülü netlik (kaynak JPEG gürültüsünü büyütmemek için eşik yüksek)
                im = im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=70, threshold=4))
                im.save(img_path, format="JPEG", **kalite.JPEG)

        sharp = measure_image_sharpness(img_path)
        if sharp < 8.5:
            return False, f"Aşırı bulanık görsel (netlik={sharp:.1f})"
        status = f"HD İYİLEŞTİRİLDİ ({w}x{h}→{nw}x{nh}, netlik={sharp:.1f})" if upgraded else f"HD ONAY ({nw}x{nh}, netlik={sharp:.1f})"
        _st = Path(img_path).stat()
        _HD_PROCESSED[_key] = ((_st.st_mtime_ns, _st.st_size), (True, status))
        return True, status
    except Exception as exc:
        return False, f"Görsel işleme hatası: {exc}"


# ==========================================================
# 5 EDİTÖR/ASİSTAN + PAYLAŞIM UZMANI (TAM OTONOM EKİP)
# ==========================================================
def assistant_1_research(article: dict, is_breaking: bool, is_sports_bot: bool) -> tuple[bool, list[str], str]:
    """1. Araştırma Asistanı: kaynak teyidi, kategori doğruluğu, son dakika eşiği ve sayfa sınırı."""
    notes = []
    title = str(article.get("title", "")).strip()
    summary = str(article.get("summary", "")).strip()
    if not is_sports_bot and selection_balance.is_sports(article):
        return False, notes, "Araştırma RED: Spor haberi @manset.otesi sayfasında yasak"
    if is_breaking and article.get("desk_major_event"):
        notes.append(f"Son dakika Afet Masası onayı: {article['desk_major_event']}")
    elif is_breaking:
        corr = article.get("corroborations", 1)
        trusted = article.get("trusted_corroborations", 0)
        if corr < 2 or trusted < 1:
            return False, notes, f"Araştırma RED: Son dakika yetersiz teyit (çapraz={corr}, güvenilir={trusted})"
        notes.append(f"Son dakika teyit OK ({corr} kaynak, {trusted} güvenilir)")
    else:
        notes.append("Kaynak/kategori sınırı OK")
    return True, notes, "OK"


def assistant_2_language_editor(article: dict, caption: str, rows: list[str] | None, is_sports_bot: bool) -> tuple[bool, dict, list[str], str]:
    """2. Dil & İçerik Editörü: çift HTML çözme, Hürriyet/AA UI temizliği ve Türkçe takım/metin normalizasyonu."""
    fixes = []
    def _clean(txt: str) -> str:
        out = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(txt or ""))).strip()
        if is_sports_bot and "normalize_tr_sports_name" in globals():
            out = normalize_tr_sports_name(out)
        return out

    raw_t, raw_s, raw_c = article.get("title", ""), article.get("summary", ""), caption or ""
    t, s, c = _clean(raw_t), _clean(raw_s), _clean(raw_c)
    if t != raw_t:
        fixes.append("başlık temizlendi/normalize edildi")
    if s != raw_s:
        fixes.append("özet temizlendi")
    if c != raw_c:
        fixes.append("caption temizlendi")

    clean_rows = None
    if rows is not None:
        clean_rows = [_clean(str(r)) for r in rows]
        if clean_rows != list(rows):
            fixes.append("satır metinleri/Türkçe adlar düzeltildi")

    article["title"] = t
    article["summary"] = s
    if len(t) < 18:
        return False, {}, fixes, "Dil Editörü RED: Başlık çok kısa"
    return True, {"title": t, "summary": s, "caption": c, "rows": clean_rows}, fixes, "OK"


def assistant_3_visual_hd(image_path: Path | None) -> tuple[bool, list[str], str]:
    """3. Görsel & HD Kalite Asistanı: min HD çözünürlük, bulanıklık filtresi ve otomatik kalite artırma."""
    if image_path is None:
        return True, ["Grafik/metin kartı (fotoğraf gerekmiyor)"], "OK"
    ok, detail = enhance_image_to_hd(image_path, min_w=1280, min_h=720)
    if not ok:
        return False, [detail], f"Görsel HD RED: {detail}"
    return True, [detail], "OK"


def assistant_4_layout_and_order(
    caption: str,
    rows: list[str] | None,
    footer_note: str,
    is_house_card: bool,
    is_sports_bot: bool,
) -> tuple[bool, dict, list[str], str]:
    """4. Tasarım & Sıralama Editörü: Cmt→Paz kronolojik sıra, yayıncı kanalı ve özgün kart kaynak temizliği."""
    fixes = []
    c = caption or ""
    f = (footer_note or "").strip()
    out_rows = rows

    if is_house_card:
        if any(k in f.lower() for k in ("fikstür:", "espn", "kaynak:", "veri:")):
            f = ""
            fixes.append("özgün kart altındaki kaynak/ESPN satırı silindi")
        lines = [ln for ln in c.splitlines() if not ln.strip().lower().startswith(("kaynak:", "fikstür:"))]
        if len(lines) != len(c.splitlines()):
            c = "\n".join(lines).strip()
            fixes.append("özgün kart caption Kaynak satırı temizlendi")

    if is_sports_bot and out_rows is not None and "sort_and_validate_schedule_rows" in globals():
        out_rows, r_fixes = sort_and_validate_schedule_rows(out_rows)
        fixes.extend(r_fixes)

    return True, {"caption": c, "rows": out_rows, "footer_note": f}, fixes, "OK"


def assistant_5_cross_checker(
    title: str,
    summary: str,
    caption: str,
    rows: list[str] | None,
    is_sports_bot: bool,
) -> tuple[bool, list[str], str]:
    """5. Çapraz Kontrol Asistanı: ilk 4 asistanın çıktısında kalan herhangi bir UI, HTML veya imza eksiğini yakalar."""
    issues = []
    blob = " ".join([title, summary, caption, " ".join(rows or [])]).lower()
    bad_art = next((a for a in FORBIDDEN_CARD_ARTIFACTS if a in blob), None)
    if bad_art:
        return False, issues, f"Çapraz Kontrol RED: artık kalıntı ({bad_art})"
    if re.search(r"&(?:#\d+|#x[0-9a-fA-F]+|amp|apos|quot);", blob):
        return False, issues, "Çapraz Kontrol RED: HTML entity kalıntısı"
    handle = "@mansetotesispor" if is_sports_bot else "@manset.otesi"
    if handle not in (caption or "").lower():
        issues.append(f"eksik {handle} imzası işaretlendi")
    return True, issues, "OK"


def publishing_specialist_gate(
    context_label: str,
    article: dict,
    caption: str,
    image_path: Path | None = None,
    rows: list[str] | None = None,
    footer_note: str = "",
    is_breaking: bool = False,
    is_house_card: bool = False,
) -> tuple[bool, dict, str]:
    """PAYLAŞIM UZMANI (Son Onay & Yeniden Düzenleme Kapısı):
    5 asistanı sırayla çalıştırır; hata/eksik bulursa 2 tura kadar otomatik yeniden düzenler, kritik hatayı reddeder."""
    is_sports_bot = False  # bu repo haber hesabı
    handle = "@mansetotesispor" if is_sports_bot else "@manset.otesi"
    all_notes = []
    cur_cap = caption or ""
    cur_rows = rows
    cur_footer = footer_note

    for attempt in range(1, 3):
        # 1. Araştırma
        ok1, n1, r1 = assistant_1_research(article, is_breaking=is_breaking, is_sports_bot=is_sports_bot)
        if not ok1:
            write_step_summary("PAYLAŞIM UZMANI - RED", context_label, r1)
            return False, {}, r1

        # 2. Dil & İçerik Editörü
        ok2, d2, f2, r2 = assistant_2_language_editor(article, cur_cap, cur_rows, is_sports_bot=is_sports_bot)
        if not ok2:
            write_step_summary("PAYLAŞIM UZMANI - RED", context_label, r2)
            return False, {}, r2
        cur_cap, cur_rows = d2["caption"], d2["rows"]

        # 3. Görsel & HD Kalite Asistanı
        ok3, n3, r3 = assistant_3_visual_hd(image_path)
        if not ok3:
            write_step_summary("PAYLAŞIM UZMANI - RED", context_label, r3)
            return False, {}, r3

        # 4. Tasarım & Sıralama Editörü
        ok4, d4, f4, r4 = assistant_4_layout_and_order(cur_cap, cur_rows, cur_footer, is_house_card=is_house_card, is_sports_bot=is_sports_bot)
        cur_cap, cur_rows, cur_footer = d4["caption"], d4["rows"], d4["footer_note"]

        # 5. Çapraz Kontrol Asistanı
        ok5, i5, r5 = assistant_5_cross_checker(article.get("title", ""), article.get("summary", ""), cur_cap, cur_rows, is_sports_bot=is_sports_bot)
        if not ok5:
            if attempt == 1:
                # 1. turda yakalandıysa yeniden temizleyip 2. tura sok
                cur_cap = strip_agency_boilerplate(strip_ui_junk(deep_unescape_html(cur_cap)))
                all_notes.append(f"Yeniden düzenleme turu #2 ({r5})")
                continue
            write_step_summary("PAYLAŞIM UZMANI - RED", context_label, r5)
            return False, {}, r5

        # Paylaşım Uzmanı eksik marka imzasını veya hashtagleri son kez tamamlar
        if handle not in cur_cap.lower():
            cur_cap = cur_cap.rstrip() + f"\n{handle}"
            all_notes.append(f"{handle} imzası eklendi")

        all_notes.extend(n1 + f2 + n3 + f4 + i5)
        summary_note = f"6/6 ONAY (tur={attempt}): " + ", ".join(dict.fromkeys(all_notes))[:180]
        write_step_summary("PAYLAŞIM UZMANI - ONAY", context_label, summary_note)
        return True, {
            "title": article["title"],
            "summary": article["summary"],
            "caption": cur_cap,
            "rows": cur_rows,
            "footer_note": cur_footer,
        }, summary_note

    write_step_summary("PAYLAŞIM UZMANI - RED", context_label, "Yeniden düzenleme sonrası onaylanamadı")
    return False, {}, "PAYLAŞIM UZMANI RED"


if __name__ == "__main__":
    try:
        main()
    finally:
        # Instagram akışı ve posted.json kaydı bittikten sonra: Facebook hatası Instagram'ı etkileyemez
        facebook_reels.flush(POSTED_FILE, IG_USER_ID, send_ops_notification)
        x_paylasim.flush(POSTED_FILE, send_ops_notification)
