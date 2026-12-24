"""C5: kayıt sayfası (/kayit, hesap.py) ve kullanicilar tablosu.

Arayüzle ortak isimler README "İş bölümü"nde: endpoint hesap.kayit; alanlar ad, soyad, eposta, sifre, sifre_tekrar;
giriş yapan kullanıcı g.kullanici.
"""
import re
import sqlite3

import pytest
from flask import g, url_for
from werkzeug.security import check_password_hash

import db

SIFRE = "gizli-sifre-1"
GECERLI = {"ad": "Ayşe", "soyad": "Yılmaz", "eposta": "ayse@example.com", "sifre": SIFRE, "sifre_tekrar": SIFRE}


def kayit_ol(client, **degisen):
    """Geçerli formu, verilen alanları değiştirerek gönderir: kayit_ol(client, ad="")."""
    return client.post("/kayit", data=GECERLI | degisen)


def oturumdaki_id(client):
    with client.session_transaction() as oturum:
        return oturum.get("kullanici_id")


def input_etiketi(metin, ad):
    """name="ad" olan <input ...> etiketi. Özniteliklerin sırası önemli değil (şablonu Arda yeniden tasarlayacak)."""
    bulunan = re.search(rf'<input[^>]*\bname="{ad}"[^>]*>', metin)
    assert bulunan, f"{ad} alanı bulunamadı"
    return bulunan.group(0)


def input_degeri(metin, ad):
    """Alanın value'su; value yoksa None."""
    deger = re.search(r'\bvalue="([^"]*)"', input_etiketi(metin, ad))
    return deger.group(1) if deger else None


@pytest.fixture
def kullanicilar(app):
    """Veritabanındaki bütün kullanıcılar, id sırasıyla, sözlük olarak."""

    def _kullanicilar():
        with app.app_context():
            return [dict(r) for r in db.get_db().execute("SELECT * FROM kullanicilar ORDER BY id")]

    return _kullanicilar


# --- Sayfa


def test_kayit_sayfasi_acilir(ac):
    sayfa = ac("/kayit")
    assert sayfa.durum == 200
    assert "Kayıt ol" in sayfa.metin
    assert re.search(r'<form[^>]*\bmethod="post"', sayfa.metin)


def test_endpoint_adi(app):
    with app.test_request_context():
        assert url_for("hesap.kayit") == "/kayit"


@pytest.mark.parametrize("alan", ["ad", "soyad", "eposta", "sifre", "sifre_tekrar"])
def test_form_alanlari(ac, alan):
    assert input_etiketi(ac("/kayit").metin, alan)


@pytest.mark.parametrize("alan", ["sifre", "sifre_tekrar"])
def test_sifre_alanlari_gizli(ac, alan):
    assert 'type="password"' in input_etiketi(ac("/kayit").metin, alan)


def test_bos_formla_acilir(ac):
    metin = ac("/kayit").metin
    for alan in ("ad", "soyad", "eposta"):
        assert input_degeri(metin, alan) in ("", None), alan


# --- Başarılı kayıt


def test_kayit_kullanici_olusturur(client, kullanicilar):
    cevap = kayit_ol(client)
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/"
    [kullanici] = kullanicilar()
    assert (kullanici["ad"], kullanici["soyad"], kullanici["eposta"]) == ("Ayşe", "Yılmaz", "ayse@example.com")


def test_sifre_hashlenerek_saklanir(client, kullanicilar):
    kayit_ol(client)
    [kullanici] = kullanicilar()
    assert all(SIFRE not in str(deger) for deger in kullanici.values())
    assert check_password_hash(kullanici["sifre_hash"], SIFRE)
    assert not check_password_hash(kullanici["sifre_hash"], "baska-sifre-1")


def test_ayni_sifre_iki_kullanicida_farkli_hash(client, app, kullanicilar):
    kayit_ol(client)
    kayit_ol(app.test_client(), eposta="mehmet@example.com")
    birinci, ikinci = kullanicilar()
    assert birinci["sifre_hash"] != ikinci["sifre_hash"]


def test_kayittan_sonra_giris_yapilmis_olur(client, kullanicilar):
    kayit_ol(client)
    [kullanici] = kullanicilar()
    assert oturumdaki_id(client) == kullanici["id"]


def test_hos_geldiniz_mesaji(client):
    metin = client.post("/kayit", data=GECERLI, follow_redirects=True).text
    assert "Hesabınız oluşturuldu. Hoş geldiniz, Ayşe." in metin


def test_g_kullanici_kayittan_sonra_dolu(client, kullanicilar):
    kayit_ol(client)
    [kullanici] = kullanicilar()
    with client:
        client.get("/")
        assert g.kullanici == {"id": kullanici["id"], "ad": "Ayşe", "soyad": "Yılmaz", "eposta": "ayse@example.com"}


def test_g_kullanici_giris_yoksa_none(client):
    with client:
        client.get("/")
        assert g.kullanici is None


def test_oturumdaki_hesap_silinmisse_cikis_yapilmis_sayilir(client):
    with client.session_transaction() as oturum:
        oturum["kullanici_id"] = 999
    with client:
        assert client.get("/kayit").status_code == 200  # giriş yapmış sayılsaydı ana sayfaya yönlenirdi
        assert g.kullanici is None
    assert oturumdaki_id(client) is None


def test_giris_yapmisken_sayfalar_calisir(client, ekle):
    ekle("gelir", 1000, "Maaş", "2026-12-01")
    kayit_ol(client)
    for adres in ("/", "/ozet", "/ozet?donem=ay"):
        assert client.get(adres).status_code == 200, adres


def test_eski_oturum_bilgileri_silinir(client):
    with client.session_transaction() as oturum:
        oturum["eski_bilgi"] = "x"
    kayit_ol(client)
    with client.session_transaction() as oturum:
        assert "eski_bilgi" not in oturum


# --- Girdileri temizleme


def test_ad_soyad_bosluklari_temizlenir(client, kullanicilar):
    kayit_ol(client, ad="  Ayşe   Nur ", soyad="\tYılmaz  ")
    [kullanici] = kullanicilar()
    assert (kullanici["ad"], kullanici["soyad"]) == ("Ayşe Nur", "Yılmaz")


def test_eposta_kucuk_harfle_ve_bosluksuz_saklanir(client, kullanicilar):
    kayit_ol(client, eposta="  Ayse.Yilmaz@Example.COM ")
    [kullanici] = kullanicilar()
    assert kullanici["eposta"] == "ayse.yilmaz@example.com"


def test_sifre_oldugu_gibi_saklanir(client, kullanicilar):
    """Şifrenin başındaki/sonundaki boşluklar da şifreye dahildir, kırpılmaz."""
    kayit_ol(client, sifre=" ara bosluk ", sifre_tekrar=" ara bosluk ")
    [kullanici] = kullanicilar()
    assert check_password_hash(kullanici["sifre_hash"], " ara bosluk ")
    assert not check_password_hash(kullanici["sifre_hash"], "ara bosluk")


# --- Sınır durumları


def test_sifre_tam_8_karakter_kabul(client, kullanicilar):
    kayit_ol(client, sifre="12345678", sifre_tekrar="12345678")
    assert len(kullanicilar()) == 1


def test_ad_soyad_tam_50_karakter_kabul(client, kullanicilar):
    kayit_ol(client, ad="A" * 50, soyad="B" * 50)
    [kullanici] = kullanicilar()
    assert (kullanici["ad"], kullanici["soyad"]) == ("A" * 50, "B" * 50)


def test_turkce_harfler(client, kullanicilar):
    kayit_ol(client, ad="Çağrı İlkay", soyad="Öztürk-Şahin")
    [kullanici] = kullanicilar()
    assert (kullanici["ad"], kullanici["soyad"]) == ("Çağrı İlkay", "Öztürk-Şahin")


# --- Hatalı girdiler: mesaj çıkar, kayıt yapılmaz, giriş yapılmaz


HATALAR = [
    ({"ad": ""}, "Adınızı yazın."),
    ({"ad": "   "}, "Adınızı yazın."),
    ({"soyad": ""}, "Soyadınızı yazın."),
    ({"soyad": " \t "}, "Soyadınızı yazın."),
    ({"ad": "A" * 51}, "Ad ve soyad en fazla 50 karakter olabilir."),
    ({"soyad": "B" * 51}, "Ad ve soyad en fazla 50 karakter olabilir."),
    ({"eposta": ""}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "   "}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "ayse"}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "ayse@"}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "@example.com"}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "ayse@example"}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "ayse yilmaz@example.com"}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "ayse@@example.com"}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "ayse@example.com@x.com"}, "Geçerli bir e-posta adresi yazın."),
    ({"eposta": "a" * 243 + "@example.com"}, "Geçerli bir e-posta adresi yazın."),  # 255 karakter
    ({"sifre": "", "sifre_tekrar": ""}, "Şifre en az 8 karakter olmalı."),
    ({"sifre": "1234567", "sifre_tekrar": "1234567"}, "Şifre en az 8 karakter olmalı."),
    ({"sifre_tekrar": ""}, "Şifreler aynı değil."),
    ({"sifre_tekrar": SIFRE + "x"}, "Şifreler aynı değil."),
    ({"sifre_tekrar": SIFRE.upper()}, "Şifreler aynı değil."),
]


@pytest.mark.parametrize("degisen, mesaj", HATALAR)
def test_hatali_girdi(client, kullanicilar, degisen, mesaj):
    cevap = kayit_ol(client, **degisen)
    assert cevap.status_code == 400
    assert mesaj in cevap.text
    assert kullanicilar() == []
    assert oturumdaki_id(client) is None


def test_eposta_tam_254_karakter_kabul(client, kullanicilar):
    eposta = "a" * 242 + "@example.com"
    assert len(eposta) == 254
    kayit_ol(client, eposta=eposta)
    assert len(kullanicilar()) == 1


@pytest.mark.parametrize("eksik", ["ad", "soyad", "eposta", "sifre", "sifre_tekrar"])
def test_alan_hic_gonderilmezse_500_vermez(client, kullanicilar, eksik):
    veri = {k: v for k, v in GECERLI.items() if k != eksik}
    cevap = client.post("/kayit", data=veri)
    assert cevap.status_code == 400
    assert kullanicilar() == []


def test_bos_post_500_vermez(client, kullanicilar):
    cevap = client.post("/kayit", data={})
    assert cevap.status_code == 400
    assert "Adınızı yazın." in cevap.text
    assert kullanicilar() == []


def test_ilk_hata_gosterilir(client):
    """Birden çok alan hatalıysa formdaki sıraya göre ilki söylenir."""
    cevap = kayit_ol(client, ad="", eposta="yanlis", sifre="kisa")
    assert "Adınızı yazın." in cevap.text
    assert "Geçerli bir e-posta" not in cevap.text


# --- Aynı e-posta


def test_ayni_eposta_ile_ikinci_hesap_acilamaz(client, app, kullanicilar):
    kayit_ol(client)
    ikinci = app.test_client()
    cevap = kayit_ol(ikinci, ad="Başka", soyad="Biri")
    assert cevap.status_code == 400
    assert "Bu e-posta adresiyle açılmış bir hesap var." in cevap.text
    assert [k["ad"] for k in kullanicilar()] == ["Ayşe"]
    assert oturumdaki_id(ikinci) is None


@pytest.mark.parametrize("eposta", ["AYSE@example.com", "Ayse@Example.Com", "  ayse@example.com  "])
def test_eposta_buyuk_kucuk_harf_ve_bosluk_farki_sayilmaz(client, app, kullanicilar, eposta):
    kayit_ol(client)
    cevap = kayit_ol(app.test_client(), eposta=eposta)
    assert cevap.status_code == 400
    assert "Bu e-posta adresiyle açılmış bir hesap var." in cevap.text
    assert len(kullanicilar()) == 1


def test_eski_kayitta_buyuk_harf_olsa_da_tekrar_sayilir(app, client, kullanicilar):
    """Veritabanına başka yoldan büyük harfle girilmiş bir adres de aynı adres sayılır."""
    with app.app_context():
        conn = db.get_db()
        conn.execute(
            "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES (?, ?, ?, ?)",
            ("Eski", "Kayıt", "AYSE@EXAMPLE.COM", "x"),
        )
        conn.commit()
    cevap = kayit_ol(client)
    assert cevap.status_code == 400
    assert "Bu e-posta adresiyle açılmış bir hesap var." in cevap.text
    assert len(kullanicilar()) == 1


def test_farkli_epostalarla_iki_hesap(client, app, kullanicilar):
    kayit_ol(client)
    ikinci = app.test_client()
    kayit_ol(ikinci, ad="Mehmet", soyad="Kaya", eposta="mehmet@example.com")
    birinci, iki = kullanicilar()
    assert (birinci["ad"], iki["ad"]) == ("Ayşe", "Mehmet")
    assert oturumdaki_id(client) == birinci["id"]
    assert oturumdaki_id(ikinci) == iki["id"]


# --- Hatalı formun yeniden doldurulması


def test_hatali_formda_girilenler_geri_gelir(client):
    metin = kayit_ol(client, ad="  Ayşe ", soyad="Yılmaz", eposta="Ayse@Example.com", sifre="kisa").text
    assert input_degeri(metin, "ad") == "Ayşe"
    assert input_degeri(metin, "soyad") == "Yılmaz"
    assert input_degeri(metin, "eposta") == "ayse@example.com"


def test_hatali_formda_sifreler_geri_gelmez(client):
    metin = kayit_ol(client, sifre="sifre-123456", sifre_tekrar="sifre-654321").text
    assert "Şifreler aynı değil." in metin
    assert "sifre-123456" not in metin
    assert "sifre-654321" not in metin
    assert input_degeri(metin, "sifre") is None
    assert input_degeri(metin, "sifre_tekrar") is None


def test_ayni_eposta_hatasinda_da_form_geri_gelir(client, app):
    kayit_ol(client)
    metin = kayit_ol(app.test_client(), ad="Başka", soyad="Biri").text
    assert input_degeri(metin, "ad") == "Başka"
    assert input_degeri(metin, "eposta") == "ayse@example.com"
    assert SIFRE not in metin


# --- Kullanıcı girdisi HTML olarak çalışmaz


def test_hatali_formda_html_calismaz(client):
    metin = kayit_ol(client, ad='<script>alert("x")</script>', soyad='"><b>kalin</b>', sifre="kisa").text
    assert "<script>" not in metin
    assert "<b>kalin</b>" not in metin
    assert "&lt;script&gt;" in metin
    assert "&lt;b&gt;kalin&lt;/b&gt;" in metin


def test_hos_geldiniz_mesajinda_html_calismaz(client):
    metin = client.post("/kayit", data=GECERLI | {"ad": "<i>Ayşe</i>"}, follow_redirects=True).text
    assert "<i>Ayşe</i>" not in metin
    assert "Hoş geldiniz, &lt;i&gt;Ayşe&lt;/i&gt;." in metin


def test_sql_karakterleri_veri_olarak_saklanir(client, kullanicilar):
    kayit_ol(client, ad="Ali'); DROP TABLE kullanicilar; --", eposta="o'brien@example.com")
    [kullanici] = kullanicilar()
    assert kullanici["ad"] == "Ali'); DROP TABLE kullanicilar; --"
    assert kullanici["eposta"] == "o'brien@example.com"


# --- Giriş yapmış kullanıcı


def test_giris_yapmisken_kayit_sayfasi_ana_sayfaya_yonlendirir(client):
    kayit_ol(client)
    cevap = client.get("/kayit")
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/"


def test_giris_yapmisken_ikinci_hesap_acilamaz(client, kullanicilar):
    kayit_ol(client)
    cevap = kayit_ol(client, eposta="mehmet@example.com")
    assert cevap.status_code == 302
    assert len(kullanicilar()) == 1


# --- Veritabanı (schema.sql)


def test_kullanicilar_tablosu_bos_baslar(kullanicilar):
    assert kullanicilar() == []


def test_tablo_sutunlari(app):
    with app.app_context():
        sutunlar = [r["name"] for r in db.get_db().execute("PRAGMA table_info(kullanicilar)")]
    assert {"id", "ad", "soyad", "eposta", "sifre_hash"} <= set(sutunlar)
    assert "sifre" not in sutunlar


def test_veritabani_eposta_tekrarini_harf_farkina_bakmadan_reddeder(app):
    with app.app_context():
        conn = db.get_db()
        conn.execute(
            "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES ('A', 'B', 'ayse@example.com', 'x')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES ('C', 'D', 'AYSE@example.com', 'y')"
            )


@pytest.mark.parametrize("sutun", ["ad", "soyad", "eposta", "sifre_hash"])
def test_veritabani_bos_alan_kabul_etmez(app, sutun):
    degerler = {"ad": "A", "soyad": "B", "eposta": "a@b.co", "sifre_hash": "x"} | {sutun: None}
    with app.app_context(), pytest.raises(sqlite3.IntegrityError):
        db.get_db().execute(
            "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES (:ad, :soyad, :eposta, :sifre_hash)",
            degerler,
        )


def test_init_db_kullanicilari_siler(app, client, kullanicilar):
    kayit_ol(client)
    with app.app_context():
        db.init_db()
    assert kullanicilar() == []
