"""C6 (ikinci yarı): giriş zorunlu ve herkes sadece kendi verisini görür (hesap.py, app.py, ozet.py, schema.sql).

Bu dosya kendi kullanıcılarını (Ayşe, Mehmet) ve istemcilerini kurar; conftest'teki test kullanıcısına bağlı değildir.
Sayfaların biçimine değil, adreslere, durum kodlarına, mesajlara ve hangi verinin kime göründüğüne bakar.
"""
import re
import sqlite3
from datetime import date
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from flask import g
from werkzeug.security import generate_password_hash

import db
from ozet import butce_durumu, donem_araligi, kategori_dagilimi, toplamlar

SIFRE = "gizli-sifre-1"
ARALIK = donem_araligi("ay", date(2026, 12, 15))


@pytest.fixture
def kullanici_ekle(app):
    """Veritabanına formu kullanmadan kullanıcı ekler, id'sini döner."""

    def _ekle(ad, soyad, eposta):
        with app.app_context():
            conn = db.get_db()
            imlec = conn.execute(
                "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES (?, ?, ?, ?)",
                (ad, soyad, eposta, generate_password_hash(SIFRE, method="pbkdf2:sha256:1000")),
            )
            conn.commit()
            return imlec.lastrowid

    return _ekle


@pytest.fixture
def ayse(kullanici_ekle):
    return kullanici_ekle("Ayşe", "Yılmaz", "ayse@example.com")


@pytest.fixture
def mehmet(kullanici_ekle):
    return kullanici_ekle("Mehmet", "Kaya", "mehmet@example.com")


def giris_yapmis_istemci(app, eposta):
    istemci = app.test_client()
    assert istemci.post("/giris", data={"eposta": eposta, "sifre": SIFRE}).status_code == 302
    return istemci


@pytest.fixture
def ayse_ile(app, ayse):
    """Ayşe olarak giriş yapmış istemci."""
    return giris_yapmis_istemci(app, "ayse@example.com")


@pytest.fixture
def mehmet_ile(app, mehmet):
    """Mehmet olarak giriş yapmış istemci."""
    return giris_yapmis_istemci(app, "mehmet@example.com")


@pytest.fixture
def girissiz(app):
    return app.test_client()


@pytest.fixture
def islem_ekle(app):
    """islem_ekle(kullanici_id, "gider", 50, "Market", "2026-12-14", "açıklama") → işlemin id'si."""

    def _ekle(kullanici_id, tur, tutar, kategori="Market", tarih="2026-12-15", aciklama=""):
        with app.app_context():
            conn = db.get_db()
            imlec = conn.execute(
                "INSERT INTO islemler (kullanici_id, tur, tutar, kategori, aciklama, tarih) VALUES (?, ?, ?, ?, ?, ?)",
                (kullanici_id, tur, tutar, kategori, aciklama, tarih),
            )
            conn.commit()
            return imlec.lastrowid

    return _ekle


@pytest.fixture
def islem(app):
    """islem(id) → işlem satırı (sözlük), yoksa None."""

    def _islem(islem_id):
        with app.app_context():
            satir = db.get_db().execute("SELECT * FROM islemler WHERE id = ?", (islem_id,)).fetchone()
            return dict(satir) if satir else None

    return _islem


@pytest.fixture
def sorgu(app):
    """sorgu("SELECT ...", parametreler) → satırlar (sözlük listesi)."""

    def _sorgu(sql, parametreler=()):
        with app.app_context():
            return [dict(r) for r in db.get_db().execute(sql, parametreler)]

    return _sorgu


def form(**degisen):
    return {"tur": "gider", "tutar": "100", "kategori": "Market", "tarih": "2026-12-15", "aciklama": ""} | degisen


def yol(cevap):
    """Yönlendirmenin gittiği yol, sorgu kısmı olmadan."""
    assert cevap.status_code == 302
    return urlsplit(cevap.headers["Location"]).path


def kutu(metin, etiket):
    """Özet kutusundaki ya da ana sayfadaki bakiye yazısı: kutu(metin, "Gelir") → "3000.00 ₺"."""
    bulunan = re.search(rf'<span class="etiket">{etiket}</span>\s*<strong[^>]*>([^<]*)</strong>', metin)
    assert bulunan, f"{etiket} kutusu yok"
    return bulunan.group(1).strip()


def dagilim(metin):
    """Özet sayfasındaki kategori dağılımı tablosu: {"Market": "500.00 ₺", ...}"""
    tablo = re.search(r'<table class="dagilim">(.*?)</table>', metin, re.S)
    if not tablo:
        return {}
    return dict(re.findall(r'<td>([^<]*)</td>\s*<td class="sag">([^<]*)</td>', tablo.group(1)))


# --- Giriş zorunlu


@pytest.mark.parametrize(
    "adres",
    ["/", "/?kategori=Market&tur=gider", "/ozet", "/ozet?donem=hafta&tarih=2026-11-02", "/duzenle/1", "/ayarlar"],
)
def test_girissiz_sayfalar_girise_yonlenir(girissiz, adres):
    assert yol(girissiz.get(adres)) == "/giris"


@pytest.mark.parametrize(
    "adres", ["/ekle", "/duzenle/1", "/sil/1", "/ozet/butce", "/ayarlar/bilgiler", "/ayarlar/sifre"]
)
def test_girissiz_form_gonderimleri_girise_yonlenir(girissiz, adres):
    assert yol(girissiz.post(adres, data=form())) == "/giris"


def test_girissiz_istekler_veriyi_degistirmez(girissiz, ayse, islem_ekle, islem, sorgu):
    islem_id = islem_ekle(ayse, "gider", 50, aciklama="ayşenin işlemi")
    once = islem(islem_id)
    girissiz.post("/ekle", data=form(aciklama="girissiz-eklenen"))
    girissiz.post(f"/duzenle/{islem_id}", data=form(tutar="999"))
    girissiz.post(f"/sil/{islem_id}")
    girissiz.post("/ozet/butce", data={"ay": "2026-12", "limit": "100"})
    assert sorgu("SELECT id FROM islemler") == [{"id": islem_id}]
    assert islem(islem_id) == once
    assert sorgu("SELECT * FROM butce") == []


@pytest.mark.parametrize("adres", ["/giris", "/kayit"])
def test_giris_ve_kayit_sayfalari_girissiz_acilir(girissiz, adres):
    assert girissiz.get(adres).status_code == 200


def test_stil_dosyasi_girissiz_acilir(girissiz):
    cevap = girissiz.get("/static/style.css")
    assert cevap.status_code == 200
    cevap.close()


def test_girissiz_acilan_sayfada_uyari_mesaji(girissiz):
    metin = girissiz.get("/ozet", follow_redirects=True).text
    assert "Bu sayfa için giriş yapın." in metin
    assert 'name="eposta"' in metin  # giriş sayfası


def test_siteyi_ilk_acana_uyari_gosterilmez(girissiz):
    metin = girissiz.get("/", follow_redirects=True).text
    assert 'name="eposta"' in metin
    assert "Bu sayfa için giriş yapın." not in metin


@pytest.mark.parametrize("adres", ["/ozet?donem=hafta&tarih=2026-11-02", "/ozet", "/?kategori=Market", "/ayarlar"])
def test_giristen_sonra_istenen_sayfaya_donulur(girissiz, ayse, adres):
    giris_adresi = girissiz.get(adres).headers["Location"]
    assert parse_qs(urlsplit(giris_adresi).query)["next"] == [adres]
    cevap = girissiz.post(giris_adresi, data={"eposta": "ayse@example.com", "sifre": SIFRE})
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == adres


def test_form_gonderiminden_sonra_geri_donulmez(girissiz):
    """POST tekrarlanamaz; girişten sonra o adrese (GET ile) gitmek 405 verirdi."""
    giris_adresi = girissiz.post("/ekle", data=form()).headers["Location"]
    assert "next" not in parse_qs(urlsplit(giris_adresi).query)


@pytest.mark.parametrize(
    "kotu",
    [
        "//evil.example/ozet",
        "https://evil.example/",
        "http:evil.example",
        "/\\evil.example",
        "\\\\evil.example",
        "/\t/evil.example",
        "/\n/evil.example",
        " //evil.example",
        "javascript:alert(1)",
        "evil.example/ozet",
        "",
    ],
)
def test_baska_siteye_yonlendirilmez(girissiz, ayse, kotu):
    cevap = girissiz.post("/giris?" + urlencode({"next": kotu}), data={"eposta": "ayse@example.com", "sifre": SIFRE})
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/"


def test_hatali_giristen_sonra_da_istenen_sayfaya_donulur(girissiz, ayse):
    adres = "/giris?" + urlencode({"next": "/ozet?donem=hafta"})
    assert girissiz.post(adres, data={"eposta": "ayse@example.com", "sifre": "yanlis-sifre-1"}).status_code == 400
    cevap = girissiz.post(adres, data={"eposta": "ayse@example.com", "sifre": SIFRE})
    assert cevap.headers["Location"] == "/ozet?donem=hafta"


def test_giris_formu_donulecek_adresi_kaybetmez(girissiz):
    """Form action'sız gönderilirse tarayıcı adresteki ?next='i korur; action varsa next'i taşımalı."""
    metin = girissiz.get("/giris?" + urlencode({"next": "/ozet"})).text
    [etiket] = [e for e in re.findall(r"<form\b[^>]*>", metin) if 'action="/cikis"' not in e]
    action = re.search(r'\baction="([^"]*)"', etiket)
    assert action is None or "next=" in action.group(1)


def test_giris_yapmisken_giris_sayfasi_istenen_sayfaya_gider(ayse_ile):
    assert ayse_ile.get("/giris?next=/ozet").headers["Location"] == "/ozet"
    assert ayse_ile.get("/giris?next=//evil.example").headers["Location"] == "/"


# --- İşlem listesi


def test_islem_listesinde_sadece_kendi_islemleri(ayse_ile, mehmet_ile, ayse, mehmet, islem_ekle):
    islem_ekle(ayse, "gider", 40, aciklama="ayse-market-alisverisi")
    islem_ekle(mehmet, "gider", 900, "Fatura", aciklama="mehmet-kira-odemesi")
    ayse_sayfasi, mehmet_sayfasi = ayse_ile.get("/").text, mehmet_ile.get("/").text
    assert "ayse-market-alisverisi" in ayse_sayfasi
    assert "mehmet-kira-odemesi" not in ayse_sayfasi
    assert "mehmet-kira-odemesi" in mehmet_sayfasi
    assert "ayse-market-alisverisi" not in mehmet_sayfasi


def test_filtre_baskasinin_islemlerini_gostermez(ayse_ile, ayse, mehmet, islem_ekle):
    islem_ekle(ayse, "gider", 40, "Market", aciklama="ayse-market")
    islem_ekle(mehmet, "gider", 60, "Market", aciklama="mehmet-market")
    metin = ayse_ile.get("/?kategori=Market&tur=gider").text
    assert "ayse-market" in metin
    assert "mehmet-market" not in metin


def test_mevcut_bakiye_sadece_kendi_islemleri(ayse_ile, ayse, mehmet, islem_ekle):
    islem_ekle(ayse, "gelir", 1000, "Maaş", "2026-12-01")
    islem_ekle(mehmet, "gelir", 5000, "Maaş", "2026-12-01")
    islem_ekle(mehmet, "gider", 70, "Market", "2027-01-05")  # Mehmet'in ileri tarihli işlemi
    metin = ayse_ile.get("/").text
    assert kutu(metin, "Mevcut bakiye") == "1000.00 ₺"
    assert "İleri tarihli" not in metin


def test_yeni_kullanici_bos_baslar(app, ayse, islem_ekle):
    islem_ekle(ayse, "gelir", 1000, "Maaş", aciklama="ayse-maasi")
    yeni = app.test_client()
    yeni.post(
        "/kayit",
        data={"ad": "Zeynep", "soyad": "Demir", "eposta": "zeynep@example.com", "sifre": SIFRE, "sifre_tekrar": SIFRE},
    )
    metin = yeni.get("/").text
    assert "ayse-maasi" not in metin
    assert kutu(metin, "Mevcut bakiye") == "0.00 ₺"
    assert kutu(yeni.get("/ozet").text, "Gelir") == "0.00 ₺"


def test_sahibi_olmayan_islem_kimseye_gorunmez(ayse_ile, islem_ekle):
    islem_id = islem_ekle(None, "gider", 30, aciklama="sahipsiz-islem")
    assert "sahipsiz-islem" not in ayse_ile.get("/").text
    assert ayse_ile.get(f"/duzenle/{islem_id}").status_code == 404


# --- Ekleme, düzenleme, silme


def test_eklenen_islem_ekleyenin_olur(ayse_ile, ayse, sorgu):
    ayse_ile.post("/ekle", data=form(aciklama="yeni-islem"))
    assert sorgu("SELECT kullanici_id FROM islemler WHERE aciklama = 'yeni-islem'") == [{"kullanici_id": ayse}]


def test_formdaki_kullanici_id_dikkate_alinmaz(ayse_ile, mehmet_ile, ayse, mehmet, islem_ekle, islem, sorgu):
    ayse_ile.post("/ekle", data=form(aciklama="ayse-ekledi", kullanici_id=str(mehmet)))
    assert sorgu("SELECT kullanici_id FROM islemler WHERE aciklama = 'ayse-ekledi'") == [{"kullanici_id": ayse}]
    assert "ayse-ekledi" not in mehmet_ile.get("/").text

    islem_id = islem_ekle(ayse, "gider", 10)
    ayse_ile.post(f"/duzenle/{islem_id}", data=form(kullanici_id=str(mehmet)))
    assert islem(islem_id)["kullanici_id"] == ayse


def test_baskasinin_islemi_acilamaz(mehmet_ile, ayse, islem_ekle):
    islem_id = islem_ekle(ayse, "gider", 50)
    assert mehmet_ile.get(f"/duzenle/{islem_id}").status_code == 404
    assert mehmet_ile.get("/duzenle/9999").status_code == 404  # olmayan işlemle aynı cevap


def test_baskasinin_islemi_duzenlenemez(mehmet_ile, ayse, islem_ekle, islem):
    islem_id = islem_ekle(ayse, "gider", 50, aciklama="ayşenin")
    once = islem(islem_id)
    assert mehmet_ile.post(f"/duzenle/{islem_id}", data=form(tutar="1", aciklama="mehmet-degistirdi")).status_code == 404
    assert islem(islem_id) == once


def test_baskasinin_islemi_silinemez(mehmet_ile, ayse, islem_ekle, islem):
    islem_id = islem_ekle(ayse, "gider", 50)
    assert mehmet_ile.post(f"/sil/{islem_id}").status_code == 404
    assert islem(islem_id) is not None


def test_kendi_islemi_duzenlenir_ve_silinir(ayse_ile, mehmet, ayse, islem_ekle, islem):
    islem_ekle(mehmet, "gider", 75)  # başka birinin işlemi de varken
    islem_id = islem_ekle(ayse, "gider", 50)
    assert ayse_ile.post(f"/duzenle/{islem_id}", data=form(tutar="60")).status_code == 302
    assert islem(islem_id)["tutar"] == 60
    assert ayse_ile.post(f"/sil/{islem_id}").status_code == 302
    assert islem(islem_id) is None


# --- Özet ve bütçe


def test_ozet_toplamlari_sadece_kendi_islemleri(ayse_ile, ayse, mehmet, islem_ekle):
    islem_ekle(ayse, "gelir", 3000, "Maaş", "2026-12-01")
    islem_ekle(ayse, "gider", 500, "Market", "2026-12-10")
    islem_ekle(mehmet, "gelir", 10000, "Maaş", "2026-12-01")
    islem_ekle(mehmet, "gider", 7000, "Fatura", "2026-12-10")
    metin = ayse_ile.get("/ozet?donem=ay").text
    assert kutu(metin, "Gelir") == "3000.00 ₺"
    assert kutu(metin, "Gider") == "500.00 ₺"
    assert kutu(metin, "Bakiye") == "2500.00 ₺"


def test_kategori_dagilimi_sadece_kendi_giderleri(ayse_ile, ayse, mehmet, islem_ekle):
    islem_ekle(ayse, "gider", 500, "Market", "2026-12-10")
    islem_ekle(mehmet, "gider", 300, "Eğlence", "2026-12-10")
    islem_ekle(mehmet, "gider", 200, "Market", "2026-12-11")
    assert dagilim(ayse_ile.get("/ozet?donem=ay").text) == {"Market": "500.00 ₺"}


def test_baskasinin_islemi_varken_bos_donem_bos_gorunur(ayse_ile, mehmet, islem_ekle):
    islem_ekle(mehmet, "gider", 300, "Market", "2026-12-10")
    metin = ayse_ile.get("/ozet?donem=ay").text
    assert "Bu dönemde işlem yok." in metin
    assert dagilim(metin) == {}


def test_butce_limiti_kaydedenin_olur(ayse_ile, mehmet_ile, ayse, sorgu):
    ayse_ile.post("/ozet/butce", data={"ay": "2026-12", "limit": "5000"})
    assert sorgu("SELECT kullanici_id, ay, limit_tutar FROM butce") == [
        {"kullanici_id": ayse, "ay": "2026-12", "limit_tutar": 5000}
    ]
    assert "Aralık 2026 için bütçe limiti yok." in mehmet_ile.get("/ozet?donem=ay").text


def test_iki_kullanicinin_ayni_ay_icin_ayri_limiti(ayse_ile, mehmet_ile, ayse, mehmet, sorgu):
    ayse_ile.post("/ozet/butce", data={"ay": "2026-12", "limit": "5000"})
    mehmet_ile.post("/ozet/butce", data={"ay": "2026-12", "limit": "3000"})
    ayse_ile.post("/ozet/butce", data={"ay": "2026-12", "limit": "4000"})  # Ayşe günceller
    limitler = {r["kullanici_id"]: r["limit_tutar"] for r in sorgu("SELECT * FROM butce WHERE ay = '2026-12'")}
    assert limitler == {ayse: 4000, mehmet: 3000}


def test_butce_formundaki_kullanici_id_dikkate_alinmaz(ayse_ile, ayse, mehmet, sorgu):
    ayse_ile.post("/ozet/butce", data={"ay": "2026-12", "limit": "5000", "kullanici_id": str(mehmet)})
    assert sorgu("SELECT kullanici_id FROM butce") == [{"kullanici_id": ayse}]


def test_butcede_sadece_kendi_harcamasi_sayilir(ayse_ile, ayse, mehmet, islem_ekle):
    ayse_ile.post("/ozet/butce", data={"ay": "2026-12", "limit": "1000"})
    islem_ekle(ayse, "gider", 100, "Market", "2026-12-10")
    islem_ekle(mehmet, "gider", 5000, "Fatura", "2026-12-10")
    metin = ayse_ile.get("/ozet?donem=ay").text
    assert "bütçe limiti aşıldı" not in metin
    assert re.search(r"Harcanan <strong>100\.00 ₺</strong> / 1000\.00 ₺", metin)


# --- Özet fonksiyonları istek içinde


def test_istekte_kullanici_yoksa_hicbir_veri_donmez(app, ayse, islem_ekle):
    islem_ekle(ayse, "gider", 500, "Market", "2026-12-10")
    with app.app_context():
        conn = db.get_db()
        conn.execute("INSERT INTO butce (kullanici_id, ay, limit_tutar) VALUES (?, '2026-12', 1000)", (ayse,))
        conn.commit()
    with app.test_request_context():
        g.kullanici = None
        assert toplamlar(*ARALIK)["adet"] == 0
        assert kategori_dagilimi(*ARALIK) == []
        assert butce_durumu(ARALIK[0]) is None


def test_istekte_sadece_oturumdaki_kullanicinin_verisi(app, ayse, mehmet, islem_ekle):
    islem_ekle(ayse, "gider", 500, "Market", "2026-12-10")
    islem_ekle(mehmet, "gider", 300, "Eğlence", "2026-12-10")
    with app.test_request_context():
        g.kullanici = {"id": mehmet, "ad": "Mehmet", "soyad": "Kaya", "eposta": "mehmet@example.com"}
        assert toplamlar(*ARALIK)["gider"] == 300
        assert [k["kategori"] for k in kategori_dagilimi(*ARALIK)] == ["Eğlence"]


# --- Tablolar


def test_islemler_tablosunda_sahip_sutunu_var(sorgu):
    assert "kullanici_id" in {r["name"] for r in sorgu("PRAGMA table_info(islemler)")}


def test_bir_kullanici_ayni_ay_icin_iki_limit_koyamaz(app, ayse, mehmet):
    with app.app_context():
        conn = db.get_db()
        conn.execute("INSERT INTO butce (kullanici_id, ay, limit_tutar) VALUES (?, '2026-12', 100)", (ayse,))
        conn.execute("INSERT INTO butce (kullanici_id, ay, limit_tutar) VALUES (?, '2026-12', 200)", (mehmet,))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO butce (kullanici_id, ay, limit_tutar) VALUES (?, '2026-12', 300)", (ayse,))


def test_butce_sahipsiz_kaydedilemez(app):
    with app.app_context(), pytest.raises(sqlite3.IntegrityError):
        db.get_db().execute("INSERT INTO butce (ay, limit_tutar) VALUES ('2026-12', 100)")
