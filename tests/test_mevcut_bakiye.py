"""Ana sayfadaki "Mevcut bakiye" kartı (ozet.mevcut_bakiye). Bugün: 15 Aralık 2026 Salı (conftest.py)."""
import re
from datetime import date

import pytest

from ozet import mevcut_bakiye


def bakiye_karti(metin):
    """Ana sayfadaki kart: (renk sınıfı, yazı), ör. ("gelir", "749.50 ₺")."""
    bulunan = re.search(r'<span class="etiket">Mevcut bakiye</span>\s*<strong class="(\w*)">([^<]*)</strong>', metin)
    assert bulunan, "Mevcut bakiye kartı bulunamadı"
    return bulunan.group(1), bulunan.group(2)


def hesapla(app, gun="2026-12-15"):
    with app.app_context():
        return mevcut_bakiye(date.fromisoformat(gun))


# --- Hesap


def test_islem_yoksa_sifir(app):
    assert hesapla(app) == {"tutar": 0, "ileri_tarihli": 0}


def test_gelirler_eksi_giderler(app, ekle):
    ekle("gelir", 1000, "Maaş", "2026-12-01")
    ekle("gelir", 500, "Burs", "2026-11-20")
    ekle("gider", 250.5, "Market", "2026-12-10")
    ekle("gider", 100, "Fatura", "2026-12-14")
    assert hesapla(app) == {"tutar": 1149.5, "ileri_tarihli": 0}


def test_cok_eski_islemler_de_sayilir(app, ekle):
    ekle("gelir", 300, "Maaş", "1999-01-01")
    ekle("gider", 50, "Market", "2015-06-30")
    assert hesapla(app)["tutar"] == 250


def test_bugunku_islem_sayilir_yarinki_sayilmaz(app, ekle):
    ekle("gelir", 1000, "Maaş", "2026-12-15")  # bugün
    ekle("gider", 400, "Fatura", "2026-12-16")  # yarın
    ekle("gider", 300, "Fatura", "2027-01-01")  # gelecek yıl
    assert hesapla(app) == {"tutar": 1000, "ileri_tarihli": 2}


def test_gun_ilerledikce_ileri_tarihli_islem_bakiyeye_girer(app, ekle):
    ekle("gelir", 1000, "Maaş", "2026-12-15")
    ekle("gider", 400, "Fatura", "2026-12-16")
    assert hesapla(app, "2026-12-16") == {"tutar": 600, "ileri_tarihli": 0}


def test_eksiye_dusebilir(app, ekle):
    ekle("gelir", 100, "Burs", "2026-12-01")
    ekle("gider", 350.75, "Market", "2026-12-02")
    assert hesapla(app)["tutar"] == -250.75


def test_kurusa_yuvarlanir(app, ekle):
    ekle("gelir", 0.3, "Burs", "2026-12-01")
    ekle("gider", 0.1, "Market", "2026-12-01")
    assert hesapla(app)["tutar"] == 0.2  # 0.19999999999999998 değil


# --- Ana sayfa


def test_ana_sayfada_kart_var(client):
    metin = client.get("/").text
    assert '<section class="kart bakiye">' in metin
    assert bakiye_karti(metin) == ("", "0.00 ₺")
    assert "Bugüne kadarki gelirler eksi giderler." in metin
    assert "İleri tarihli" not in metin


def test_kart_formdan_once_gelir(client):
    metin = client.get("/").text
    assert metin.index("Mevcut bakiye") < metin.index("<h2>Yeni işlem</h2>")


@pytest.mark.parametrize(
    "gelir, gider, beklenen",
    [
        (1000, 250.5, ("gelir", "749.50 ₺")),
        (100, 350.75, ("gider", "−250.75 ₺")),
        (500, 500, ("", "0.00 ₺")),
    ],
)
def test_renk_ve_isaret(client, ekle, gelir, gider, beklenen):
    ekle("gelir", gelir, "Maaş", "2026-12-01")
    ekle("gider", gider, "Market", "2026-12-02")
    assert bakiye_karti(client.get("/").text) == beklenen


def test_ileri_tarihli_islem_notu(client, ekle):
    ekle("gelir", 1000, "Maaş", "2026-12-15")
    ekle("gider", 400, "Fatura", "2026-12-20")
    ekle("gider", 300, "Fatura", "2027-01-05")
    metin = client.get("/").text
    assert bakiye_karti(metin) == ("gelir", "1000.00 ₺")
    assert "İleri tarihli 2 işlem dahil değil." in metin


def test_filtre_bakiyeyi_degistirmez(client, ekle):
    ekle("gelir", 1000, "Maaş", "2026-12-01")
    ekle("gider", 200, "Market", "2026-12-02")
    ekle("gider", 300, "Fatura", "2026-12-03")
    for adres in ("/?kategori=Market", "/?tur=gider", "/?kategori=Fatura&tur=gelir"):
        assert bakiye_karti(client.get(adres).text) == ("gelir", "500.00 ₺"), adres


def test_eklenen_islem_bakiyeye_yansir(client):
    veri = {"tur": "gelir", "tutar": "1500", "kategori": "Maaş", "tarih": "2026-12-15", "aciklama": ""}
    metin = client.post("/ekle", data=veri, follow_redirects=True).text
    assert "İşlem eklendi." in metin
    assert bakiye_karti(metin) == ("gelir", "1500.00 ₺")


def test_silinen_islem_bakiyeden_duser(client, ekle, islemler):
    ekle("gelir", 1000, "Maaş", "2026-12-01")
    ekle("gider", 300, "Market", "2026-12-02")
    gider = next(i for i in islemler() if i["tur"] == "gider")
    metin = client.post(f"/sil/{gider['id']}", follow_redirects=True).text
    assert "İşlem silindi." in metin
    assert bakiye_karti(metin) == ("gelir", "1000.00 ₺")


def test_ozet_sayfasinda_kart_yok(client, ekle):
    ekle("gelir", 1000, "Maaş", "2026-12-01")
    assert "Mevcut bakiye" not in client.get("/ozet").text
