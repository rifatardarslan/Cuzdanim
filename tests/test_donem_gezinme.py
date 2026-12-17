"""C2: önceki / sonraki hafta ve ay arasında gezinme (ozet.py). Bugün: 15 Aralık 2026 Salı."""
from datetime import date, timedelta

import pytest

from ozet import donem_araligi, komsu_donemler, sekme_gunu, tarih_oku

D = date.fromisoformat
BUGUN = D("2026-12-15")


# --- ?tarih= parametresi


@pytest.mark.parametrize(
    "metin, beklenen",
    [
        ("2026-11-01", "2026-11-01"),
        ("2025-02-28", "2025-02-28"),
        (None, "2026-12-15"),  # parametre yok
        ("", "2026-12-15"),
        ("abc", "2026-12-15"),
        ("2026-02-30", "2026-12-15"),  # olmayan gün
        ("2026-13-01", "2026-12-15"),
        ("0001-01-01", "2026-12-15"),  # bir gün geri gidilemeyecek kadar uç
        ("9999-12-31", "2026-12-15"),
    ],
)
def test_tarih_oku(metin, beklenen):
    assert tarih_oku(metin) == D(beklenen)


# --- Komşu dönemler


def komsu(donem, gun):
    return komsu_donemler(donem, *donem_araligi(donem, D(gun)))


@pytest.mark.parametrize(
    "donem, gun, onceki, sonraki",
    [
        ("ay", "2026-12-15", "2026-11-01", "2027-01-01"),  # yıl geçişi
        ("ay", "2026-01-31", "2025-12-01", "2026-02-01"),  # geri yıl geçişi
        ("ay", "2026-03-31", "2026-02-01", "2026-04-01"),  # 28 çeken şubat
        ("ay", "2028-03-15", "2028-02-01", "2028-04-01"),  # artık yıl
        ("hafta", "2026-12-15", "2026-12-07", "2026-12-21"),
        ("hafta", "2026-12-20", "2026-12-07", "2026-12-21"),  # pazar
        ("hafta", "2026-01-01", "2025-12-22", "2026-01-05"),  # yıl sınırındaki hafta
    ],
)
def test_komsu_donemler(donem, gun, onceki, sonraki):
    assert komsu(donem, gun) == (D(onceki), D(sonraki))


@pytest.mark.parametrize("donem", ["hafta", "ay"])
def test_komsu_donemler_bosluksuz_ve_ust_uste_binmeden(donem):
    gun = date(2026, 1, 1)
    while gun.year == 2026:
        baslangic, bitis = donem_araligi(donem, gun)
        onceki, sonraki = komsu_donemler(donem, baslangic, bitis)
        onceki_bas, onceki_bit = donem_araligi(donem, onceki)
        assert onceki == onceki_bas and onceki_bit + timedelta(days=1) == baslangic
        assert sonraki == donem_araligi(donem, sonraki)[0] == bitis + timedelta(days=1)
        gun += timedelta(days=1)


# --- Sekme geçişinde açılacak gün


@pytest.mark.parametrize(
    "donem, baslangic, gun",
    [
        ("hafta", "2026-12-14", "2026-12-17"),  # haftanın perşembesi
        ("hafta", "2026-10-26", "2026-10-29"),  # 26 Eki – 1 Kas: çoğu ekimde
        ("hafta", "2026-11-30", "2026-12-03"),  # 30 Kas – 6 Ara: çoğu aralıkta
        ("ay", "2026-11-01", "2026-11-05"),  # ayın ilk perşembesi
        ("ay", "2027-01-01", "2027-01-07"),
        ("ay", "2026-10-01", "2026-10-01"),  # 1 Ekim zaten perşembe
    ],
)
def test_sekme_gunu(donem, baslangic, gun):
    assert sekme_gunu(donem, D(baslangic)) == D(gun)


# --- Sayfada linklerle gezinme


def test_bugunun_doneminde_bugune_don_linki_yok(ac):
    assert "Bu aya dön" not in ac("/ozet?donem=ay").linkler
    assert "Bu haftaya dön" not in ac("/ozet?donem=hafta").linkler


def test_onceki_ve_sonraki_linkleri_temiz_tarih_kullanir(ac):
    linkler = ac("/ozet?donem=ay&tarih=2026-12-15").linkler
    assert linkler["← Önceki"] == "/ozet?donem=ay&tarih=2026-11-01"
    assert linkler["Sonraki →"] == "/ozet?donem=ay&tarih=2027-01-01"


def test_aylar_arasinda_gezinme(ac, ekle):
    ekle("gider", 250, "Market", "2026-11-10")
    ekle("gelir", 900, "Burs", "2026-11-30")
    ekle("gider", 40, "Market", "2027-01-02")
    kasim = ac("/ozet?donem=ay").git("← Önceki")
    assert kasim.baslik == "Kasım 2026"
    assert kasim.kutular["Bakiye"] == ("gelir", "650.00 ₺")
    assert "Bu aya dön" in kasim.linkler
    ocak = kasim.git("Sonraki →").git("Sonraki →")
    assert ocak.baslik == "Ocak 2027"
    assert ocak.kutular["Gider"] == ("gider", "40.00 ₺")
    assert ocak.git("Bu aya dön").baslik == "Aralık 2026"


def test_haftalar_arasinda_gezinme(ac, ekle):
    ekle("gelir", 100, "Burs", "2025-12-31")
    sayfa = ac("/ozet?donem=hafta")
    assert sayfa.baslik == "14–20 Aralık 2026"
    onceki = sayfa.git("← Önceki")
    assert onceki.baslik == "7–13 Aralık 2026"
    assert onceki.git("Bu haftaya dön").baslik == "14–20 Aralık 2026"
    yil_siniri = ac("/ozet?donem=hafta&tarih=2026-01-07").git("← Önceki")
    assert yil_siniri.baslik == "29 Aralık 2025 – 4 Ocak 2026"
    assert yil_siniri.kutular["Gelir"] == ("gelir", "100.00 ₺")


def test_ileri_ve_geri_gidince_ayni_doneme_donulur(ac):
    for donem, adim in [("hafta", 60), ("ay", 20)]:
        sayfa = ac(f"/ozet?donem={donem}")
        baslik = sayfa.baslik
        for _ in range(adim):
            sayfa = sayfa.git("Sonraki →")
        for _ in range(adim):
            sayfa = sayfa.git("← Önceki")
        assert sayfa.baslik == baslik


@pytest.mark.parametrize("tarih", ["abc", "2026-02-30", "9999-12-31"])
def test_hatali_tarih_bugunu_acar(ac, tarih):
    sayfa = ac(f"/ozet?donem=hafta&tarih={tarih}")
    assert sayfa.durum == 200
    assert sayfa.baslik == "14–20 Aralık 2026"


def test_gecmis_donemin_ortasindaki_gun_de_ayni_donemi_acar(ac):
    assert ac("/ozet?donem=ay&tarih=2026-11-17").baslik == "Kasım 2026"
    assert ac("/ozet?donem=hafta&tarih=2026-11-12").baslik == "9–15 Kasım 2026"


# --- Haftalık ↔ Aylık geçişi


def test_bugunun_doneminden_sekme_gecisi_bugune_gider(ac):
    assert ac("/ozet?donem=ay").git("Haftalık").baslik == "14–20 Aralık 2026"
    assert ac("/ozet?donem=hafta").git("Aylık").baslik == "Aralık 2026"
    assert ac("/ozet?donem=ay").linkler["Haftalık"] == "/ozet?donem=hafta"


@pytest.mark.parametrize(
    "url, sekme, baslik",
    [
        ("/ozet?donem=ay&tarih=2026-11-01", "Haftalık", "2–8 Kasım 2026"),
        ("/ozet?donem=ay&tarih=2027-01-01", "Haftalık", "4–10 Ocak 2027"),
        ("/ozet?donem=hafta&tarih=2026-10-28", "Aylık", "Ekim 2026"),
        ("/ozet?donem=hafta&tarih=2026-12-02", "Aylık", "Aralık 2026"),
        ("/ozet?donem=hafta&tarih=2026-01-01", "Aylık", "Ocak 2026"),
    ],
)
def test_gecmis_donemden_sekme_gecisi_donemi_korur(ac, url, sekme, baslik):
    assert ac(url).git(sekme).baslik == baslik


@pytest.mark.parametrize("ay", range(1, 13))
def test_aylik_haftalik_aylik_ayni_aya_doner(ac, ay):
    sayfa = ac(f"/ozet?donem=ay&tarih=2026-{ay:02d}-01")
    assert sayfa.git("Haftalık").git("Aylık").baslik == sayfa.baslik
