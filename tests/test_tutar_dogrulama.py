"""Tutar alanı: float() ile sayıya çevrilebilen ama gerçek bir tutar olmayan değerler reddedilir."""
import pytest

SAYI_OLMAYAN_TUTARLAR = ["inf", "-inf", "nan", "NaN", "Infinity", "1e999"]


def form(**degisen):
    veri = {"tur": "gider", "tutar": "50", "kategori": "Market", "tarih": "2026-12-15", "aciklama": ""}
    veri.update(degisen)
    return veri


@pytest.mark.parametrize("tutar", SAYI_OLMAYAN_TUTARLAR)
def test_ekle_sayi_olmayan_tutari_reddeder(client, islemler, tutar):
    cevap = client.post("/ekle", data=form(tutar=tutar), follow_redirects=True)
    assert "Tutar sıfırdan büyük bir sayı olmalı." in cevap.text
    assert islemler() == []


@pytest.mark.parametrize("tutar", SAYI_OLMAYAN_TUTARLAR)
def test_duzenle_sayi_olmayan_tutari_reddeder(client, ekle, islemler, tutar):
    ekle("gider", 50, "Market", "2026-12-15")
    cevap = client.post("/duzenle/1", data=form(tutar=tutar))
    assert cevap.status_code == 200
    assert "Tutar sıfırdan büyük bir sayı olmalı." in cevap.text
    assert islemler()[0]["tutar"] == 50


def test_buyuk_ama_sonlu_tutar_kabul_edilir(client, islemler):
    client.post("/ekle", data=form(tutar="1e9"), follow_redirects=True)
    assert islemler()[0]["tutar"] == 1e9
