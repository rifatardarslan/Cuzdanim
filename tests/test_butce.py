"""C4: aylık bütçe limiti ve aşım uyarısı (ozet.py, schema.sql). Bugün: 15 Aralık 2026 Salı (conftest.py)."""
import re
import sqlite3
from datetime import date

import pytest

import db
from ozet import ay_oku, butce_durumu

D = date.fromisoformat


@pytest.fixture
def limit_koy(app, test_kullanicisi):
    """butce tablosuna formu kullanmadan, test kullanıcısının limiti olarak yazar: limit_koy("2026-12", 5000)."""

    def _limit_koy(ay, tutar):
        with app.app_context():
            conn = db.get_db()
            conn.execute(
                "INSERT INTO butce (kullanici_id, ay, limit_tutar) VALUES (?, ?, ?)", (test_kullanicisi, ay, tutar)
            )
            conn.commit()

    return _limit_koy


@pytest.fixture
def butceler(app):
    """Kayıtlı limitler: {"2026-12": 5000.0, ...}"""

    def _butceler():
        with app.app_context():
            return {r["ay"]: r["limit_tutar"] for r in db.get_db().execute("SELECT * FROM butce")}

    return _butceler


def durum(app, gun):
    with app.app_context():
        return butce_durumu(D(gun))


# --- Tablo


def test_butce_tablosu_bos_baslar(butceler):
    assert butceler() == {}


def test_her_ay_icin_tek_limit_olur(app, limit_koy):
    limit_koy("2026-12", 100)
    with pytest.raises(sqlite3.IntegrityError):
        limit_koy("2026-12", 200)


@pytest.mark.parametrize("tutar", [0, -5, None])
def test_tablo_hatali_limiti_kabul_etmez(app, limit_koy, tutar):
    with pytest.raises(sqlite3.IntegrityError):
        limit_koy("2026-12", tutar)


def test_init_db_butceleri_de_siler(app, limit_koy, butceler):
    limit_koy("2026-12", 100)
    with app.app_context():
        assert app.test_cli_runner().invoke(args=["init-db"]).exit_code == 0
    assert butceler() == {}


# --- Formdaki ay


@pytest.mark.parametrize(
    "metin, beklenen",
    [
        ("2026-12", date(2026, 12, 1)),
        ("2027-01", date(2027, 1, 1)),
        (None, None),
        ("", None),
        ("abc", None),
        ("2026-13", None),
        ("2026-00", None),
        ("2026-12-15", None),  # gün değil ay bekleniyor
        ("0001-01", None),
        ("9999-12", None),
    ],
)
def test_ay_oku(metin, beklenen):
    assert ay_oku(metin) == beklenen


# --- Bütçe durumu


def test_limit_yoksa_durum_yok(app, ekle):
    ekle("gider", 100, tarih="2026-12-10")
    assert durum(app, "2026-12-15") is None


def test_durum_sadece_o_ayin_giderlerini_sayar(app, ekle, limit_koy):
    limit_koy("2026-12", 5000)
    ekle("gider", 3000, "Fatura", "2026-12-01")  # ayın ilk günü
    ekle("gider", 1000, "Market", "2026-12-31")  # ayın son günü
    ekle("gelir", 9000, "Maaş", "2026-12-10")  # gelir sayılmaz
    ekle("gider", 7777, "Market", "2026-11-30")  # önceki ay
    ekle("gider", 7777, "Market", "2027-01-01")  # sonraki ay
    assert durum(app, "2026-12-15") == {
        "limit": 5000,
        "harcanan": 4000,
        "kalan": 1000,
        "yuzde": 80.0,
        "asildi": False,
        "yaklasti": True,
    }


def test_ayin_hangi_gunuyle_bakilirsa_bakilsin_ayni_durum(app, ekle, limit_koy):
    limit_koy("2026-12", 5000)
    ekle("gider", 1234, tarih="2026-12-20")
    assert durum(app, "2026-12-01") == durum(app, "2026-12-15") == durum(app, "2026-12-31")


@pytest.mark.parametrize(
    "harcanan, asildi, yaklasti",
    [
        (0, False, False),
        (3999.99, False, False),  # %79.99
        (4000, False, True),  # %80: yaklaşıyor
        (5000, False, True),  # limite tam eşit: aşılmadı
        (5000.01, True, False),
        (9000, True, False),
    ],
)
def test_asim_ve_yaklasma_esikleri(app, ekle, limit_koy, harcanan, asildi, yaklasti):
    limit_koy("2026-12", 5000)
    if harcanan:
        ekle("gider", harcanan, tarih="2026-12-10")
    sonuc = durum(app, "2026-12-15")
    assert (sonuc["asildi"], sonuc["yaklasti"]) == (asildi, yaklasti)


def test_asimda_kalan_eksiye_duser(app, ekle, limit_koy):
    limit_koy("2026-12", 1000)
    ekle("gider", 1250.5, tarih="2026-12-10")
    assert durum(app, "2026-12-15")["kalan"] == -250.5


def test_kalan_kurusa_yuvarlanir(app, ekle, limit_koy):
    limit_koy("2026-12", 0.3)
    ekle("gider", 0.1, tarih="2026-12-01")
    assert durum(app, "2026-12-15")["kalan"] == 0.2  # 0.19999999999999998 değil


# --- Limit kaydetme


def test_limit_kaydedilir_ve_o_aya_donulur(client, butceler):
    cevap = client.post("/ozet/butce", data={"ay": "2026-12", "limit": "5000"})
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/ozet?donem=ay&tarih=2026-12-01"
    assert butceler() == {"2026-12": 5000}


def test_kaydedince_mesaj_cikar(client):
    cevap = client.post("/ozet/butce", data={"ay": "2026-12", "limit": "5000"}, follow_redirects=True)
    assert "Bütçe limiti kaydedildi." in cevap.text


def test_limit_guncellenir(client, butceler):
    client.post("/ozet/butce", data={"ay": "2026-12", "limit": "5000"})
    client.post("/ozet/butce", data={"ay": "2026-12", "limit": "4500,50"})
    assert butceler() == {"2026-12": 4500.5}


def test_her_ayin_limiti_ayri(client, butceler):
    client.post("/ozet/butce", data={"ay": "2026-12", "limit": "5000"})
    client.post("/ozet/butce", data={"ay": "2027-01", "limit": "3000"})
    assert butceler() == {"2026-12": 5000, "2027-01": 3000}


def test_limit_kurusa_yuvarlanir(client, butceler):
    client.post("/ozet/butce", data={"ay": "2026-12", "limit": "99.999"})
    assert butceler() == {"2026-12": 100.0}


@pytest.mark.parametrize("limit", ["0", "-5", "abc", "", "inf", "-inf", "nan", "1e999", "0.001"])
def test_hatali_limit_kaydedilmez(client, butceler, limit):
    cevap = client.post("/ozet/butce", data={"ay": "2026-12", "limit": limit}, follow_redirects=True)
    assert "Limit sıfırdan büyük bir sayı olmalı." in cevap.text
    assert "Bütçe limiti kaydedildi." not in cevap.text
    assert butceler() == {}


def test_hatali_limit_eski_limiti_bozmaz(client, limit_koy, butceler):
    limit_koy("2026-12", 5000)
    client.post("/ozet/butce", data={"ay": "2026-12", "limit": "abc"})
    assert butceler() == {"2026-12": 5000}


@pytest.mark.parametrize("ay", ["", "abc", "2026-13", "2026-12-15", "0001-01"])
def test_hatali_ay_kaydedilmez(client, butceler, ay):
    cevap = client.post("/ozet/butce", data={"ay": ay, "limit": "100"})
    assert cevap.headers["Location"] == "/ozet?donem=ay"
    assert "Ay geçersiz." in client.get(cevap.headers["Location"]).text
    assert butceler() == {}


def test_ay_ya_da_limit_gonderilmezse_kaydedilmez(client, butceler):
    assert "Ay geçersiz." in client.post("/ozet/butce", data={"limit": "100"}, follow_redirects=True).text
    assert "Limit sıfırdan" in client.post("/ozet/butce", data={"ay": "2026-12"}, follow_redirects=True).text
    assert butceler() == {}


def test_kaydetme_sadece_post_ile(client, butceler):
    assert client.get("/ozet/butce?ay=2026-12&limit=100").status_code == 405
    assert butceler() == {}


# --- Aylık görünüm


def test_limitsiz_ayda_bos_kart_ve_form(ac):
    metin = ac("/ozet?donem=ay").metin
    assert "<h2>Aylık bütçe</h2>" in metin
    assert "Aralık 2026 için bütçe limiti yok." in metin
    assert '<form method="post" action="/ozet/butce" class="butce-form">' in metin
    assert '<input type="hidden" name="ay" value="2026-12">' in metin
    assert 'name="limit" step="0.01" min="0.01" value=""' in metin
    assert ">Limiti kaydet</button>" in metin
    assert 'class="uyari' not in metin


def test_limitli_ayda_durum_ve_dolu_form(ac, ekle, limit_koy):
    limit_koy("2026-12", 5000)
    ekle("gider", 1250.5, "Market", "2026-12-10")
    metin = ac("/ozet?donem=ay").metin
    assert "Harcanan <strong>1250.50 ₺</strong> / 5000.00 ₺" in metin
    assert 'Kalan <strong class="gelir">3749.50 ₺</strong>' in metin
    assert '<div class="cubuk">\n    <div style="width: 25.0%">' in metin
    assert 'value="5000.00"' in metin
    assert ">Limiti güncelle</button>" in metin
    assert "bütçe limiti yok" not in metin
    assert 'class="uyari' not in metin


def test_asim_uyarisi(ac, ekle, limit_koy):
    limit_koy("2026-12", 1000)
    ekle("gider", 1250.5, "Market", "2026-12-10")
    metin = ac("/ozet?donem=ay").metin
    assert '<p class="uyari">' in metin
    assert "Aralık 2026 bütçe limiti aşıldı: 250.50 ₺ fazla harcandı." in metin
    assert 'Kalan <strong class="gider">−250.50 ₺</strong>' in metin
    assert '<div class="cubuk asildi">\n    <div style="width: 100.0%">' in metin  # çubuk taşmaz
    assert "Aylık bütçe</a>" not in metin  # aylık görünümde zaten bütçe kartı var


def test_yaklasma_uyarisi(ac, ekle, limit_koy):
    limit_koy("2026-12", 1000)
    ekle("gider", 850, "Market", "2026-12-10")
    metin = ac("/ozet?donem=ay").metin
    assert '<p class="uyari yaklasti">' in metin
    assert "Aralık 2026 bütçesinin %85.0 kısmı kullanıldı, kalan 150.00 ₺." in metin
    assert '<div class="cubuk yaklasti">' in metin


def test_yuzde_80_altinda_uyari_yok(ac, ekle, limit_koy):
    limit_koy("2026-12", 1000)
    ekle("gider", 799.99, "Market", "2026-12-10")
    assert 'class="uyari' not in ac("/ozet?donem=ay").metin


def test_baska_ayin_limiti_bu_ayi_etkilemez(ac, ekle, limit_koy):
    limit_koy("2026-11", 10)
    ekle("gider", 500, "Market", "2026-12-10")
    metin = ac("/ozet?donem=ay").metin
    assert "Aralık 2026 için bütçe limiti yok." in metin
    assert 'class="uyari' not in metin


def test_gezinince_o_ayin_butcesi_gosterilir(ac, limit_koy):
    limit_koy("2027-01", 3000)
    ocak = ac("/ozet?donem=ay").git("Sonraki →")
    assert ocak.baslik == "Ocak 2027"
    assert '<input type="hidden" name="ay" value="2027-01">' in ocak.metin
    assert 'value="3000.00"' in ocak.metin


def test_gelecek_ay_icin_onceden_limit_girilebilir(client, ac, butceler):
    ocak = ac("/ozet?donem=ay").git("Sonraki →")
    ay = re.search(r'name="ay" value="([^"]+)"', ocak.metin).group(1)
    cevap = client.post("/ozet/butce", data={"ay": ay, "limit": "3000"}, follow_redirects=True)
    assert butceler() == {"2027-01": 3000}
    assert "<h2>Ocak 2027</h2>" in cevap.text


# --- Haftalık görünüm


def test_haftalik_gorunumde_butce_karti_yok(ac, limit_koy):
    limit_koy("2026-12", 5000)
    metin = ac("/ozet?donem=hafta").metin
    assert "<h2>Aylık bütçe</h2>" not in metin
    assert 'name="limit"' not in metin


def test_haftalik_gorunumde_ayin_asim_uyarisi_ve_linki(ac, ekle, limit_koy):
    limit_koy("2026-12", 1000)
    ekle("gider", 1500, "Fatura", "2026-12-02")  # bu haftanın dışında ama aynı ayda
    hafta = ac("/ozet?donem=hafta")
    assert hafta.baslik == "14–20 Aralık 2026"
    assert "Aralık 2026 bütçe limiti aşıldı: 500.00 ₺ fazla harcandı." in hafta.metin
    assert hafta.git("Aylık bütçe").baslik == "Aralık 2026"


def test_haftalik_gorunumde_yaklasma_uyarisi(ac, ekle, limit_koy):
    limit_koy("2026-12", 1000)
    ekle("gider", 900, "Fatura", "2026-12-02")
    hafta = ac("/ozet?donem=hafta")
    assert "Aralık 2026 bütçesinin %90.0 kısmı kullanıldı, kalan 100.00 ₺." in hafta.metin
    assert "Aylık bütçe" in hafta.linkler


def test_haftalik_gorunumde_uyari_yoksa_link_de_yok(ac, limit_koy):
    limit_koy("2026-12", 1000)
    assert "Aylık bütçe" not in ac("/ozet?donem=hafta").linkler


@pytest.mark.parametrize(
    "hafta_tarihi, beklenen_ay, gider_tarihi",
    [
        ("2026-12-02", "Aralık 2026", "2026-12-05"),  # 30 Kas – 6 Ara: çoğu aralıkta
        ("2026-10-28", "Ekim 2026", "2026-10-27"),  # 26 Eki – 1 Kas: çoğu ekimde
    ],
)
def test_iki_aya_yayilan_haftada_gunlerin_cogunun_oldugu_ay(ac, ekle, limit_koy, hafta_tarihi, beklenen_ay, gider_tarihi):
    for ay in ("2026-10", "2026-11", "2026-12"):
        limit_koy(ay, 100)
    ekle("gider", 500, "Market", gider_tarihi)
    metin = ac(f"/ozet?donem=hafta&tarih={hafta_tarihi}").metin
    assert f"{beklenen_ay} bütçe limiti aşıldı" in metin
    assert metin.count('class="uyari') == 1
