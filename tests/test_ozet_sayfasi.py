"""C1: haftalık / aylık özet sayfası (ozet.py). Bugün: 15 Aralık 2026 Salı (conftest.py)."""
from datetime import date, timedelta

import pytest

from ozet import donem_araligi, donem_basligi, toplamlar

D = date.fromisoformat


# --- Dönem aralığı


@pytest.mark.parametrize(
    "donem, gun, baslangic, bitis",
    [
        ("hafta", "2026-12-14", "2026-12-14", "2026-12-20"),  # pazartesi kendi haftası
        ("hafta", "2026-12-16", "2026-12-14", "2026-12-20"),
        ("hafta", "2026-12-20", "2026-12-14", "2026-12-20"),  # pazar, önceki pazartesiye bağlı
        ("hafta", "2026-12-03", "2026-11-30", "2026-12-06"),  # iki aya yayılan hafta
        ("hafta", "2026-01-01", "2025-12-29", "2026-01-04"),  # iki yıla yayılan hafta
        ("ay", "2026-12-15", "2026-12-01", "2026-12-31"),
        ("ay", "2026-01-31", "2026-01-01", "2026-01-31"),
        ("ay", "2026-04-30", "2026-04-01", "2026-04-30"),  # 30 çeken ay
        ("ay", "2026-02-15", "2026-02-01", "2026-02-28"),
        ("ay", "2028-02-10", "2028-02-01", "2028-02-29"),  # artık yıl
    ],
)
def test_donem_araligi(donem, gun, baslangic, bitis):
    assert donem_araligi(donem, D(gun)) == (D(baslangic), D(bitis))


@pytest.mark.parametrize("yil", [2026, 2028])
def test_yilin_her_gunu_dogru_haftada_ve_ayda(yil):
    gun = date(yil, 1, 1)
    while gun.year == yil:
        hb, hs = donem_araligi("hafta", gun)
        assert hb <= gun <= hs and hb.weekday() == 0 and (hs - hb).days == 6
        ab, as_ = donem_araligi("ay", gun)
        assert ab <= gun <= as_ and ab.day == 1 and (as_ + timedelta(days=1)).day == 1
        gun += timedelta(days=1)


# --- Dönem başlığı


@pytest.mark.parametrize(
    "donem, gun, baslik",
    [
        ("ay", "2026-12-15", "Aralık 2026"),
        ("ay", "2026-02-01", "Şubat 2026"),
        ("ay", "2026-08-31", "Ağustos 2026"),
        ("hafta", "2026-12-15", "14–20 Aralık 2026"),
        ("hafta", "2026-12-03", "30 Kasım – 6 Aralık 2026"),
        ("hafta", "2026-01-01", "29 Aralık 2025 – 4 Ocak 2026"),
    ],
)
def test_donem_basligi(donem, gun, baslik):
    assert donem_basligi(donem, *donem_araligi(donem, D(gun))) == baslik


# --- Toplamlar


def test_bos_donemde_toplamlar_sifir(app):
    with app.app_context():
        assert toplamlar(D("2026-12-01"), D("2026-12-31")) == {"gelir": 0, "gider": 0, "bakiye": 0, "adet": 0}


def test_toplamlar_sadece_donemi_sayar(app, ekle):
    ekle("gelir", 5000, "Maaş", "2026-12-01")  # ilk gün dahil
    ekle("gider", 120.5, "Market", "2026-12-31")  # son gün dahil
    ekle("gider", 79.5, "Fatura", "2026-12-10")
    ekle("gider", 999, "Market", "2026-11-30")  # önceki ay
    ekle("gelir", 999, "Burs", "2027-01-01")  # sonraki ay
    with app.app_context():
        assert toplamlar(D("2026-12-01"), D("2026-12-31")) == {"gelir": 5000, "gider": 200, "bakiye": 4800, "adet": 3}


def test_toplamlar_kurusa_yuvarlanir(app, ekle):
    ekle("gider", 0.1, tarih="2026-12-01")
    ekle("gider", 0.2, tarih="2026-12-02")
    ekle("gelir", 0.3, tarih="2026-12-03")
    with app.app_context():
        sonuc = toplamlar(D("2026-12-01"), D("2026-12-31"))
    assert (sonuc["gelir"], sonuc["gider"], sonuc["bakiye"]) == (0.3, 0.3, 0)
    assert str(sonuc["bakiye"]) == "0.0"  # "-0.0" değil


def test_bakiye_kurusa_yuvarlanir(app, ekle):
    ekle("gelir", 0.3, "Burs", "2026-12-01")
    ekle("gider", 0.1, "Market", "2026-12-02")
    with app.app_context():
        assert toplamlar(D("2026-12-01"), D("2026-12-31"))["bakiye"] == 0.2  # 0.19999999999999998 değil


# --- Sayfa


def test_varsayilan_aylik_ozet(ac):
    sayfa = ac("/ozet")
    assert sayfa.durum == 200
    assert sayfa.baslik == "Aralık 2026"
    assert 'aria-current="page">Aylık</a>' in sayfa.metin


def test_haftalik_ozet(ac, ekle):
    ekle("gelir", 5000, "Maaş", "2026-12-14")  # haftanın ilk günü
    ekle("gider", 120.5, "Market", "2026-12-20")  # haftanın son günü
    ekle("gider", 79.5, "Fatura", "2026-12-15")
    ekle("gider", 1000, "Fatura", "2026-12-13")  # önceki hafta
    sayfa = ac("/ozet?donem=hafta")
    assert sayfa.baslik == "14–20 Aralık 2026"
    assert sayfa.kutular == {
        "Gelir": ("gelir", "5000.00 ₺"),
        "Gider": ("gider", "200.00 ₺"),
        "Bakiye": ("gelir", "4800.00 ₺"),
    }
    assert 'aria-current="page">Haftalık</a>' in sayfa.metin


def test_aylik_ozet(ac, ekle):
    ekle("gelir", 5000, "Maaş", "2026-12-01")
    ekle("gider", 1200, "Fatura", "2026-12-31")
    ekle("gider", 300, "Market", "2026-11-30")  # önceki ay
    assert ac("/ozet?donem=ay").kutular["Gider"] == ("gider", "1200.00 ₺")


def test_sadece_secili_sekme_isaretli(ac):
    metin = ac("/ozet?donem=hafta").metin
    assert metin.count('class="secili"') == 1
    assert 'class="secili" aria-current="page">Haftalık</a>' in metin


@pytest.mark.parametrize("donem", ["yil", "", "HAFTA", "<script>"])
def test_gecersiz_donem_aylik_acilir(ac, donem):
    sayfa = ac(f"/ozet?donem={donem}")
    assert sayfa.durum == 200
    assert sayfa.baslik == "Aralık 2026"


@pytest.mark.parametrize(
    "gelir, gider, sinif, yazi",
    [
        (80, 50, "gelir", "30.00 ₺"),
        (50, 80, "gider", "−30.00 ₺"),
        (50, 50, "", "0.00 ₺"),
    ],
)
def test_bakiye_rengi_ve_isareti(ac, ekle, gelir, gider, sinif, yazi):
    ekle("gelir", gelir, "Maaş")
    ekle("gider", gider, "Market")
    assert ac("/ozet?donem=hafta").kutular["Bakiye"] == (sinif, yazi)


def test_islem_olmayan_donem(ac):
    sayfa = ac("/ozet?donem=hafta")
    assert "Bu dönemde işlem yok." in sayfa.metin
    assert sayfa.kutular == {
        "Gelir": ("gelir", "0.00 ₺"),
        "Gider": ("gider", "0.00 ₺"),
        "Bakiye": ("", "0.00 ₺"),
    }


def test_islem_varken_bos_mesaji_cikmaz(ac, ekle):
    ekle("gelir", 10, "Burs")
    assert "Bu dönemde işlem yok." not in ac("/ozet?donem=hafta").metin
