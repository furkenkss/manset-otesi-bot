# -*- coding: utf-8 -*-
"""Aynı olay kuralı (ağ yok). 2.01.2027: ABD ve İsrail İran'ı vurdu; 60'tan fazla haber, dünkü "ABD gemileri" haberiyle
"abd / iran / füze" ortak diye tekrar sayılıp elendi. "2027 / ocak / zam", "nin / dan / yılda" da eşleşme sayılıyordu.

Kural: genel sözcükler ve savaşın tarafları sayılmaz. Bir haberin BAŞLIĞINDAKİ en az 3 ayırt edici sözcük ötekinin
başlık + özetinde geçiyorsa (bütün metinde de en az 4) olay aynıdır. Savaş haberlerinde başlıklar hep benzediği için
gelişmenin türüne (saldırı, misilleme, nükleer, petrol...) bakılır: aynı türden gelişme 24 saatte bir kez çıkar.
"""
from __future__ import annotations

import re

import local_focus

SUMMARY_CHARS = 400
# 5 harflik kök: takı farkı önemsiz
_GENERIC = {w[:5] for w in (
    "ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık pazartesi salı çarşamba perşembe cuma cumartesi pazar "
    "bugün yarın dün günü günün yılı yılda yılında yılının yıllık hafta haftası ayında saat gece sabah akşam yeni yeniden eski "
    "için ile olan olarak oldu olduğu olduğunu olacak olabilir olması göre kadar daha çok son sonra önce ise tek ilk kez öne dahil "
    "karşı devam nedeniyle dolayısıyla kapsamında tarafından ilişkin itibarıyla yönelik yapılan yapılacak yapıldı edildi edilen etti "
    "ettiği eden ediyor açıkladı açıklandı açıklama açıklaması açıklanacak duyurdu bildirdi bildirildi belirtti belirten söyledi dedi "
    "ifade belli istifa resmen resmi karar kararı şartını haber haberi dakika türkiye türk bakan bakanı bakanlığı bakanlık "
    "cumhurbaşkanı başkanı başkan kurumu genel müdürlüğü merkez bin milyon milyar lira liralık yüzde yaklaşık fazla "
    "bulundu bulunan verdi veren aldı alan gelen geldi büyük küçük önemli dikkat çeken işte nasıl neden hangi mehmet ahmet mustafa "
    "ülke ülkenin arasında üzerinde içinde birlikte diğer bazı tüm bütün yer yerine"
).split()}

_WAR = {w[:5] for w in ("iran israil amerika trump donald saldırı saldırdı füze füzeler savaş ordusu devrim muhafızları hava askeri orta "
                         "doğu tahran pentagon balistik başkenti").split()}

# Gelişmenin türü: sıra önemli, ilk eşleşen alınır
_ANGLES = [(name, re.compile(rx)) for name, rx in (
    ("lider", r"hamaney|dini lider"),
    ("nükleer", r"fordo|natanz|nükleer|uranyum|radyoaktif"),
    ("ulaşım", r"hava saha|uçuş|uçak\w* .*(?:dön|iptal)|seyahat uyarı|tahliye"),
    ("petrol", r"petrol|tanker|hürmüz|brent|altın|borsa|piyasa"),
    ("deniz", r"abluka|gemi|donanma"),
    ("diplomasi", r"ateşkes|müzakere|anlaşma|diplomas|arabulucu|masa"),
    ("misilleme_abd", r"(?:abd|amerika)\w* (?:üs|büyükelçi)|üsler"),
    ("misilleme", r"misilleme|imha|iran['’]?(?:dan)? (?:israil|abd|tel aviv)\w*(?:['’]\w+)? .*(?:füze|saldır|vurdu)"),
    ("söz", r"yanıt|karşılık(?!lı)|ezici|uyarı|tehdit|mesaj"),
    ("saldırı", r"saldır|vurdu|vuruldu|bomba|hedef al"),
)]


def _low(text) -> str:
    return local_focus._tr_lower(str(text or "")).replace("i̇", "i").replace("’", "'")


def words(text: str) -> set:
    """Ayırt edici sözcük kökleri; kesme işaretinden sonraki ek ve yalnız rakamdan oluşan yıl/gün atılır."""
    out = set()
    for w in re.findall(r"[a-zçğıöşüâîû0-9]+(?:'[a-zçğıöşü]+)?", _low(text)):
        stem = w.split("'")[0]
        if len(stem) >= 4 and not stem.isdigit() and stem[:5] not in _GENERIC and stem[:5] not in _WAR:
            out.add(stem[:5])
    return out


def angle(title: str) -> str:
    low = _low(title)
    return next((name for name, rx in _ANGLES if rx.search(low)), "")


def same_event(title_a: str, summary_a: str, title_b: str, summary_b: str) -> str:
    """Aynı olaysa nedeni, değilse boş."""
    a, b = {"title": title_a, "summary": summary_a}, {"title": title_b, "summary": summary_b}
    if local_focus.is_hot(a) and local_focus.is_hot(b):
        kind = angle(title_a)
        if kind and kind == angle(title_b):
            return f"savaş gündemi, aynı tür: {kind}"
    wa, wb = (words(f"{t or ''} {(s or '')[:SUMMARY_CHARS]}") for t, s in ((title_a, summary_a), (title_b, summary_b)))
    in_title = max(words(title_a) & wb, words(title_b) & wa, key=len)
    if len(in_title) >= 3 and len(wa & wb) >= 4:
        return f"ortak: {sorted(in_title)[:5]}"
    if len(in_title) >= 2 and len(wa & wb) >= 6:  # kısa başlık, aynı metin
        return f"ortak metin: {sorted(wa & wb)[:6]}"
    return ""
