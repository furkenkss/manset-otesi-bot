"""furkan 30.12.2026: "Sana ne kadar?" zam hesabı ve pazartesi "son başvuru tarihleri" listesi."""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import son_basvuru as sb
import zam_hesabi as z

TR = timezone(timedelta(hours=3))


def test_oran_iki_kaynak():
    a = "SSK ve Bağ-Kur emeklilerinin zam oranı yüzde 12,19 oldu, memur ve memur emeklisinin zammı yüzde 10,45 olarak belirlendi."
    b = "Açıklandı: SSK, Bağ-Kur emeklisi yüzde 12,19 zam alacak. Memur emeklisinin zammı ise yüzde 10,45 oldu."
    assert z.agreed([("A", a), ("B", b)]) == {"emekli": 12.19, "memur": 10.45}
    assert z.agreed([("A", a)]) == {}                                   # tek kaynak yetmez
    assert z.agreed([("A", a), ("A", b)]) == {}                         # aynı kaynak iki kez sayılmaz


def test_tahmin_ve_bilesen_sayilmaz():
    for s in ("SSK emeklisinin 5 aylık enflasyon farkı yüzde 11 olarak kesinleşti.",
              "SSK emeklisi için yüzde 13 zam beklentisi belli oldu.",
              "Memur emeklisine yüzde 5'lik toplu sözleşme zammı kesinleşti.",
              "SSK ve Bağ-Kur emeklisi yüzde 12 zam alacak mı? Açıklandı."):
        assert not any(z.rates_in(s).values()), s


def test_celisen_oran_atlanir():
    arts = [(n, f"SSK emeklisinin zammı yüzde {v} oldu.") for n, v in (("A", 12), ("B", 12), ("C", 13), ("D", 13))]
    assert z.agreed(arts) == {}


def test_enflasyon_aciklanmadan_calismaz():
    assert not z.due({}, datetime(2027, 1, 2, 15, tzinfo=TR))
    assert not z.due({}, datetime(2027, 1, 4, 9, tzinfo=TR))            # 3 Ocak 2027 pazar: açıklama 4'ünde 10.00
    assert z.due({}, datetime(2027, 1, 4, 11, tzinfo=TR))
    assert not z.due({"zam_hesabi": {"done": ["2027-1"]}}, datetime(2027, 1, 5, 11, tzinfo=TR))
    assert not z.due({}, datetime(2027, 3, 5, 11, tzinfo=TR))


def test_hesap():
    c = z.content({"emekli": 10.0}, datetime(2027, 1, 5, tzinfo=TR))
    assert "30.000 TL → 33.000 TL" in c["caption"] and "36.521,10 TL" in c["caption"]
    assert z.content({"memur": 10.0}, datetime(2027, 1, 5, tzinfo=TR)) is None


def test_son_gun_okuma():
    d = date(2026, 12, 30)
    assert sb.deadline("KPSS başvuruları 8 Ocak'ta sona eriyor.", d) == date(2027, 1, 8)
    assert sb.deadline("Başvurular 1-15 Ocak tarihleri arasında, 15 Ocak'a kadar alınacak.", d) == date(2027, 1, 15)
    assert sb.deadline("Başvurular 2 Ocak'ta başladı.", d) is None
    assert sb.deadline("Ödeme 8 Ocak'ta sona eriyor.", d) is None


def test_havuz_ve_liste():
    data, now = {}, datetime(2027, 1, 4, 12, tzinfo=TR)
    for i, t in enumerate(("ALES başvuruları 8 Ocak'ta sona eriyor", "KOSGEB destek başvurusu 10 Ocak'a kadar",
                           "Öğrenci bursu başvuruları 12 Ocak'ta bitiyor", "Başvurular ne zaman sona eriyor?")):
        sb.see(t, "", f"K{i}", 1)
    sb.see("ALES başvuruları 8 Ocak günü sona erecek", "", "B", 1)      # aynı konu ikinci kez girmez
    sb.harvest(data, now)
    items = sb.pick(data, now)
    assert [p["d"] for p in items] == ["2027-01-08", "2027-01-10", "2027-01-12"]
    assert len(sb.content(items)["scenes"]) == 4
    assert sb.content(items[:2]) is None
    assert sb.due(data, now) and not sb.due(data, now + timedelta(days=1))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
