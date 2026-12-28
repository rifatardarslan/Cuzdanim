"""C7: ayarlar sayfası (/ayarlar, hesap.py): bilgileri güncelleme ve şifre değiştirme.

Arayüzle ortak isimler README "İş bölümü"nde: endpoint'ler hesap.ayarlar, hesap.bilgileri_guncelle, hesap.sifre_degistir;
alanlar ad, soyad, eposta ve mevcut_sifre, yeni_sifre, yeni_sifre_tekrar. Şablonu Arda yeniden tasarlayacak (A9), bu yüzden
testler biçime değil alan adlarına, form adreslerine, mesajlara ve davranışa bakar.
"""
import html
import re
from urllib.parse import urlsplit

import pytest
from flask import g, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db

SIFRE = "eski-sifre-1"
YENI = "yeni-sifre-12"
AYSE = {"ad": "Ayşe", "soyad": "Yılmaz", "eposta": "ayse@example.com"}


@pytest.fixture
def kullanici_ekle(app):
    """Veritabanına formu kullanmadan kullanıcı ekler, id'sini döner."""

    def _ekle(ad="Ayşe", soyad="Yılmaz", eposta="ayse@example.com", sifre=SIFRE):
        with app.app_context():
            conn = db.get_db()
            imlec = conn.execute(
                "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES (?, ?, ?, ?)",
                (ad, soyad, eposta, generate_password_hash(sifre)),
            )
            conn.commit()
            return imlec.lastrowid

    return _ekle


@pytest.fixture
def ayse(kullanici_ekle):
    return kullanici_ekle()


@pytest.fixture
def mehmet(kullanici_ekle):
    return kullanici_ekle("Mehmet", "Kaya", "mehmet@example.com", "mehmetin-sifresi")


@pytest.fixture
def hesap(app):
    """hesap(id) → kullanicilar tablosundaki satır, sözlük olarak."""

    def _hesap(kullanici_id):
        with app.app_context():
            satir = db.get_db().execute("SELECT * FROM kullanicilar WHERE id = ?", (kullanici_id,)).fetchone()
            return dict(satir)

    return _hesap


def giris_yap(client, eposta="ayse@example.com", sifre=SIFRE):
    return client.post("/giris", data={"eposta": eposta, "sifre": sifre})


@pytest.fixture
def girisli(client, ayse):
    """Ayşe olarak giriş yapmış test istemcisi."""
    assert giris_yap(client).status_code == 302
    return client


def bilgileri_gonder(client, **degisen):
    """Ayşe'nin şimdiki bilgilerini, verilen alanları değiştirerek gönderir: bilgileri_gonder(client, ad="Ayşe Nur")."""
    return client.post("/ayarlar/bilgiler", data=AYSE | degisen)


def sifre_gonder(client, mevcut=SIFRE, yeni=YENI, tekrar=None):
    tekrar = yeni if tekrar is None else tekrar
    return client.post("/ayarlar/sifre", data={"mevcut_sifre": mevcut, "yeni_sifre": yeni, "yeni_sifre_tekrar": tekrar})


def adres(cevap):
    """Yönlendirmenin gittiği yol (?next= gibi eklerden bağımsız)."""
    assert cevap.status_code == 302
    return urlsplit(cevap.headers["Location"]).path


def oturumdaki_id(client):
    with client.session_transaction() as oturum:
        return oturum.get("kullanici_id")


def input_etiketi(metin, ad):
    """name="ad" olan <input ...> etiketi. Özniteliklerin sırası önemli değil."""
    bulunan = re.search(rf'<input[^>]*\bname="{ad}"[^>]*>', metin)
    assert bulunan, f"{ad} alanı bulunamadı"
    return bulunan.group(0)


def input_degeri(metin, ad):
    """Alanın value'su; value yoksa None."""
    deger = re.search(r'\bvalue="([^"]*)"', input_etiketi(metin, ad))
    return html.unescape(deger.group(1)) if deger else None


def post_formlari(metin):
    """{action: formun içi}, sadece method="post" olan formlar."""
    formlar = {}
    for etiket, govde in re.findall(r"(<form\b[^>]*>)(.*?)</form>", metin, re.S):
        action = re.search(r'\baction="([^"]*)"', etiket)
        if action and re.search(r'\bmethod="post"', etiket, re.I):
            formlar[html.unescape(action.group(1))] = govde
    return formlar


# --- Giriş gerekli


def test_endpoint_adlari(app):
    with app.test_request_context():
        assert url_for("hesap.ayarlar") == "/ayarlar"
        assert url_for("hesap.bilgileri_guncelle") == "/ayarlar/bilgiler"
        assert url_for("hesap.sifre_degistir") == "/ayarlar/sifre"


@pytest.mark.parametrize(
    "yontem, url", [("get", "/ayarlar"), ("post", "/ayarlar/bilgiler"), ("post", "/ayarlar/sifre")]
)
def test_giris_yapmadan_giris_sayfasina_yonlenir(client, yontem, url):
    assert adres(getattr(client, yontem)(url)) == "/giris"


def test_giris_yapmadan_acilinca_mesaj_gosterilir(client):
    metin = client.get("/ayarlar", follow_redirects=True).text
    assert "Bu sayfa için giriş yapın." in metin
    assert input_etiketi(metin, "eposta")  # giriş sayfası


def test_giris_yapmadan_bilgi_ve_sifre_degismez(client, ayse, hesap):
    once = hesap(ayse)
    bilgileri_gonder(client, ad="Saldırgan", eposta="saldirgan@example.com")
    sifre_gonder(client)
    assert hesap(ayse) == once


def test_cikistan_sonra_ayarlar_acilmaz(girisli):
    girisli.post("/cikis")
    assert adres(girisli.get("/ayarlar")) == "/giris"


def test_sadece_kullanici_id_yazilmis_oturum_giris_sayilmaz(client, ayse):
    """Oturumu giriş açar. Çerezde sadece kullanici_id olması (ör. eski ya da elle yazılmış çerez) yetmez."""
    with client.session_transaction() as oturum:
        oturum["kullanici_id"] = ayse
    with client:
        assert adres(client.get("/ayarlar")) == "/giris"
        assert g.kullanici is None
    assert oturumdaki_id(client) is None


@pytest.mark.parametrize("url", ["/ayarlar/bilgiler", "/ayarlar/sifre"])
def test_form_adresleri_get_ile_calismaz(girisli, url):
    assert girisli.get(url).status_code == 405


# --- Sayfa


def test_ayarlar_sayfasi_acilir(girisli):
    cevap = girisli.get("/ayarlar")
    assert cevap.status_code == 200
    assert "Bilgilerim" in cevap.text
    assert "Şifre değiştir" in cevap.text


def test_bilgilerim_formu_dogru_adrese_gider(girisli):
    form = post_formlari(girisli.get("/ayarlar").text)["/ayarlar/bilgiler"]
    for alan in ("ad", "soyad", "eposta"):
        assert input_etiketi(form, alan)


def test_sifre_formu_dogru_adrese_gider(girisli):
    form = post_formlari(girisli.get("/ayarlar").text)["/ayarlar/sifre"]
    for alan in ("mevcut_sifre", "yeni_sifre", "yeni_sifre_tekrar"):
        assert input_etiketi(form, alan)


def test_bilgilerim_formu_kullanicinin_bilgileriyle_dolu(girisli):
    metin = girisli.get("/ayarlar").text
    assert input_degeri(metin, "ad") == "Ayşe"
    assert input_degeri(metin, "soyad") == "Yılmaz"
    assert input_degeri(metin, "eposta") == "ayse@example.com"


@pytest.mark.parametrize("alan", ["mevcut_sifre", "yeni_sifre", "yeni_sifre_tekrar"])
def test_sifre_alanlari_gizli_ve_bos(girisli, alan):
    etiket = input_etiketi(girisli.get("/ayarlar").text, alan)
    assert 'type="password"' in etiket
    assert input_degeri(etiket, alan) in ("", None)


def test_sifre_hashi_sayfada_gorunmez(girisli, ayse, hesap):
    assert hesap(ayse)["sifre_hash"] not in girisli.get("/ayarlar").text


def test_baskasinin_bilgileri_gorunmez(girisli, mehmet):
    metin = girisli.get("/ayarlar").text
    assert "mehmet@example.com" not in metin
    assert "Mehmet" not in metin


def test_bilgiler_html_olarak_calismaz(client, kullanici_ekle):
    kullanici_ekle(ad="<script>alert(1)</script>", soyad='"><b>x</b>')
    giris_yap(client)
    metin = client.get("/ayarlar").text
    assert "<script>alert(1)</script>" not in metin
    assert "<b>x</b>" not in metin
    assert input_degeri(metin, "ad") == "<script>alert(1)</script>"
    assert input_degeri(metin, "soyad") == '"><b>x</b>'


# --- Bilgileri güncelleme


def test_bilgiler_guncellenir(girisli, ayse, hesap):
    cevap = bilgileri_gonder(girisli, ad="Ayşe Nur", soyad="Demir", eposta="ayse.nur@example.com")
    assert adres(cevap) == "/ayarlar"
    satir = hesap(ayse)
    assert (satir["ad"], satir["soyad"], satir["eposta"]) == ("Ayşe Nur", "Demir", "ayse.nur@example.com")


def test_guncelleme_mesaji(girisli):
    metin = girisli.post("/ayarlar/bilgiler", data=AYSE | {"ad": "Ayşe Nur"}, follow_redirects=True).text
    assert "Bilgileriniz güncellendi." in metin


def test_guncellenen_bilgiler_sayfaya_ve_g_kullaniciya_gelir(girisli, ayse):
    bilgileri_gonder(girisli, ad="Ayşe Nur", soyad="Demir", eposta="ayse.nur@example.com")
    with girisli:
        metin = girisli.get("/ayarlar").text
        assert g.kullanici == {"id": ayse, "ad": "Ayşe Nur", "soyad": "Demir", "eposta": "ayse.nur@example.com"}
    assert input_degeri(metin, "ad") == "Ayşe Nur"
    assert input_degeri(metin, "eposta") == "ayse.nur@example.com"


def test_bosluklar_ve_buyuk_harfler_temizlenir(girisli, ayse, hesap):
    bilgileri_gonder(girisli, ad="  Ayşe   Nur ", soyad="\tDemir\n", eposta="  Ayse.Nur@Example.COM ")
    satir = hesap(ayse)
    assert (satir["ad"], satir["soyad"], satir["eposta"]) == ("Ayşe Nur", "Demir", "ayse.nur@example.com")


def test_e_posta_degismeden_kaydedilebilir(girisli, ayse, hesap):
    assert adres(bilgileri_gonder(girisli, soyad="Demir")) == "/ayarlar"
    assert hesap(ayse)["soyad"] == "Demir"
    assert hesap(ayse)["eposta"] == "ayse@example.com"


def test_kendi_e_postasi_buyuk_harfle_yazilabilir(girisli, ayse, hesap):
    assert adres(bilgileri_gonder(girisli, eposta="AYSE@EXAMPLE.COM")) == "/ayarlar"
    assert hesap(ayse)["eposta"] == "ayse@example.com"


@pytest.mark.parametrize("eposta", ["mehmet@example.com", "MEHMET@example.com", "  Mehmet@Example.com "])
def test_baskasinin_e_postasi_alinamaz(girisli, ayse, mehmet, hesap, eposta):
    ayse_once, mehmet_once = hesap(ayse), hesap(mehmet)
    cevap = bilgileri_gonder(girisli, ad="Ayşe Nur", eposta=eposta)
    assert cevap.status_code == 400
    assert "Bu e-posta adresiyle açılmış bir hesap var." in cevap.text
    assert hesap(ayse) == ayse_once
    assert hesap(mehmet) == mehmet_once
    assert girisli.get("/ayarlar").status_code == 200  # oturum açık kalır


@pytest.mark.parametrize(
    "alan, deger, mesaj",
    [
        ("ad", "", "Adınızı yazın."),
        ("ad", "   ", "Adınızı yazın."),
        ("soyad", "", "Soyadınızı yazın."),
        ("soyad", " \t ", "Soyadınızı yazın."),
        ("ad", "a" * 51, "Ad ve soyad en fazla 50 karakter olabilir."),
        ("soyad", "b" * 51, "Ad ve soyad en fazla 50 karakter olabilir."),
        ("eposta", "", "Geçerli bir e-posta adresi yazın."),
        ("eposta", "ayse", "Geçerli bir e-posta adresi yazın."),
        ("eposta", "ayse@example", "Geçerli bir e-posta adresi yazın."),
        ("eposta", "ayse@@example.com", "Geçerli bir e-posta adresi yazın."),
        ("eposta", "ay se@example.com", "Geçerli bir e-posta adresi yazın."),
        ("eposta", "a" * 243 + "@example.com", "Geçerli bir e-posta adresi yazın."),  # 255 karakter
    ],
)
def test_hatali_bilgiler_kaydedilmez(girisli, ayse, hesap, alan, deger, mesaj):
    once = hesap(ayse)
    cevap = bilgileri_gonder(girisli, **{alan: deger})
    assert cevap.status_code == 400
    assert mesaj in cevap.text
    assert hesap(ayse) == once


def test_50_karakterlik_ad_ve_254_karakterlik_e_posta_kabul_edilir(girisli, ayse, hesap):
    eposta = "a" * 242 + "@example.com"
    assert len(eposta) == 254
    assert adres(bilgileri_gonder(girisli, ad="a" * 50, soyad="b" * 50, eposta=eposta)) == "/ayarlar"
    assert hesap(ayse)["eposta"] == eposta


def test_hatali_formda_girilen_degerler_geri_gelir(girisli):
    metin = bilgileri_gonder(girisli, ad="Ayşe Nur", soyad="Demir", eposta="hatali-adres").text
    assert input_degeri(metin, "ad") == "Ayşe Nur"
    assert input_degeri(metin, "soyad") == "Demir"
    assert input_degeri(metin, "eposta") == "hatali-adres"


def test_hatali_formda_geri_gelen_deger_html_olarak_calismaz(girisli):
    metin = bilgileri_gonder(girisli, ad='"><script>alert(1)</script>', eposta="hatali-adres").text
    assert "<script>alert(1)</script>" not in metin
    assert input_degeri(metin, "ad") == '"><script>alert(1)</script>'


def test_bos_gonderilen_form_sunucu_hatasi_vermez(girisli, ayse, hesap):
    once = hesap(ayse)
    cevap = girisli.post("/ayarlar/bilgiler", data={})
    assert cevap.status_code == 400
    assert "Adınızı yazın." in cevap.text
    assert hesap(ayse) == once


def test_sadece_kendi_hesabi_degisir(girisli, ayse, mehmet, hesap):
    mehmet_once = hesap(mehmet)
    bilgileri_gonder(girisli, ad="Ayşe Nur", id=str(mehmet), kullanici_id=str(mehmet))
    assert hesap(ayse)["ad"] == "Ayşe Nur"
    assert hesap(mehmet) == mehmet_once


def test_bilgi_guncelleme_sifreye_dokunmaz(girisli, ayse, hesap):
    sifre_hash = hesap(ayse)["sifre_hash"]
    bilgileri_gonder(girisli, ad="Ayşe Nur", sifre="baska-sifre-1", sifre_hash="x")
    assert hesap(ayse)["sifre_hash"] == sifre_hash


def test_yeni_e_postayla_giris_yapilir_eskisiyle_yapilamaz(girisli, ayse):
    bilgileri_gonder(girisli, eposta="ayse.nur@example.com")
    girisli.post("/cikis")
    assert giris_yap(girisli, eposta="ayse@example.com").status_code == 400
    assert giris_yap(girisli, eposta="ayse.nur@example.com").status_code == 302
    assert oturumdaki_id(girisli) == ayse


def test_bilgi_guncelleme_baska_oturumlari_kapatmaz(app, girisli):
    diger = app.test_client()
    giris_yap(diger)
    bilgileri_gonder(girisli, ad="Ayşe Nur")
    assert diger.get("/ayarlar").status_code == 200


# --- Şifre değiştirme


def test_sifre_degisir(girisli, ayse, hesap):
    assert adres(sifre_gonder(girisli)) == "/ayarlar"
    sifre_hash = hesap(ayse)["sifre_hash"]
    assert check_password_hash(sifre_hash, YENI)
    assert not check_password_hash(sifre_hash, SIFRE)


def test_sifre_mesaji(girisli):
    metin = girisli.post(
        "/ayarlar/sifre",
        data={"mevcut_sifre": SIFRE, "yeni_sifre": YENI, "yeni_sifre_tekrar": YENI},
        follow_redirects=True,
    ).text
    assert "Şifreniz değiştirildi." in metin


def test_yeni_sifre_duz_yazilmaz(girisli, ayse, hesap):
    sifre_gonder(girisli)
    assert all(YENI not in str(deger) for deger in hesap(ayse).values())


def test_sifreyi_degistiren_oturum_acik_kalir(girisli, ayse):
    sifre_gonder(girisli)
    assert girisli.get("/ayarlar").status_code == 200
    assert oturumdaki_id(girisli) == ayse


def test_yeni_sifreyle_giris_yapilir_eskisiyle_yapilamaz(girisli, ayse):
    sifre_gonder(girisli)
    girisli.post("/cikis")
    assert giris_yap(girisli, sifre=SIFRE).status_code == 400
    assert giris_yap(girisli, sifre=YENI).status_code == 302
    assert oturumdaki_id(girisli) == ayse


def test_baska_yerde_acik_oturum_kapanir(app, girisli):
    """Şifresi çalınan kullanıcı şifresini değiştirince, çalan kişinin açık oturumu da kapanmalı."""
    diger = app.test_client()
    giris_yap(diger)
    assert diger.get("/ayarlar").status_code == 200

    sifre_gonder(girisli)
    with diger:
        assert adres(diger.get("/ayarlar")) == "/giris"
        assert g.kullanici is None
    assert oturumdaki_id(diger) is None


def test_eski_oturum_yeni_sifreyle_giris_yapinca_acilir(app, girisli, ayse):
    diger = app.test_client()
    giris_yap(diger)
    sifre_gonder(girisli)
    assert giris_yap(diger, sifre=YENI).status_code == 302
    assert diger.get("/ayarlar").status_code == 200


def test_hatali_sifre_denemesi_baska_oturumu_kapatmaz(app, girisli):
    diger = app.test_client()
    giris_yap(diger)
    sifre_gonder(girisli, mevcut="yanlis-sifre-1")
    assert diger.get("/ayarlar").status_code == 200


def test_sifre_ust_uste_degistirilebilir(girisli, ayse, hesap):
    sifre_gonder(girisli)
    assert adres(sifre_gonder(girisli, mevcut=YENI, yeni="ucuncu-sifre-1")) == "/ayarlar"
    assert check_password_hash(hesap(ayse)["sifre_hash"], "ucuncu-sifre-1")


def test_baska_kullanicinin_sifresi_degismez(girisli, mehmet, hesap):
    once = hesap(mehmet)
    sifre_gonder(girisli)
    assert hesap(mehmet) == once


@pytest.mark.parametrize(
    "mevcut, yeni, tekrar, mesaj",
    [
        ("", YENI, YENI, "Mevcut şifrenizi yazın."),
        ("yanlis-sifre-1", YENI, YENI, "Mevcut şifreniz hatalı."),
        (SIFRE.upper(), YENI, YENI, "Mevcut şifreniz hatalı."),
        (" " + SIFRE, YENI, YENI, "Mevcut şifreniz hatalı."),
        ("mehmetin-sifresi", YENI, YENI, "Mevcut şifreniz hatalı."),
        (SIFRE, "", "", "Yeni şifre en az 8 karakter olmalı."),
        (SIFRE, "1234567", "1234567", "Yeni şifre en az 8 karakter olmalı."),
        (SIFRE, YENI, YENI + "x", "Yeni şifreler aynı değil."),
        (SIFRE, YENI, "", "Yeni şifreler aynı değil."),
        (SIFRE, SIFRE, SIFRE, "Yeni şifre eskisiyle aynı olamaz."),
    ],
)
def test_hatali_sifre_degisikligi_yapilmaz(girisli, ayse, mehmet, hesap, mevcut, yeni, tekrar, mesaj):
    once = hesap(ayse)
    cevap = sifre_gonder(girisli, mevcut=mevcut, yeni=yeni, tekrar=tekrar)
    assert cevap.status_code == 400
    assert mesaj in cevap.text
    assert hesap(ayse) == once
    assert girisli.get("/ayarlar").status_code == 200  # oturum açık kalır


def test_tam_8_karakterlik_yeni_sifre_kabul_edilir(girisli, ayse, hesap):
    assert adres(sifre_gonder(girisli, yeni="12345678")) == "/ayarlar"
    assert check_password_hash(hesap(ayse)["sifre_hash"], "12345678")


@pytest.mark.parametrize("yeni", ["  boşluklu şifre  ", "şifre-çok-gizli-ğüİ"])
def test_yeni_sifre_oldugu_gibi_saklanir(girisli, ayse, hesap, yeni):
    sifre_gonder(girisli, yeni=yeni)
    assert check_password_hash(hesap(ayse)["sifre_hash"], yeni)
    girisli.post("/cikis")
    assert giris_yap(girisli, sifre=yeni).status_code == 302


def test_hatali_sifre_formunda_sifreler_sayfaya_yazilmaz(girisli):
    metin = sifre_gonder(girisli, mevcut="yanlis-sifre-1", yeni="gizli-yeni-1", tekrar="gizli-yeni-2").text
    for sifre in ("yanlis-sifre-1", "gizli-yeni-1", "gizli-yeni-2"):
        assert sifre not in metin
    for alan in ("mevcut_sifre", "yeni_sifre", "yeni_sifre_tekrar"):
        assert input_degeri(metin, alan) in ("", None)


def test_hatali_sifre_formunda_bilgilerim_dolu_kalir(girisli):
    metin = sifre_gonder(girisli, mevcut="yanlis-sifre-1").text
    assert input_degeri(metin, "ad") == "Ayşe"
    assert input_degeri(metin, "soyad") == "Yılmaz"
    assert input_degeri(metin, "eposta") == "ayse@example.com"


def test_bos_gonderilen_sifre_formu_sunucu_hatasi_vermez(girisli, ayse, hesap):
    once = hesap(ayse)
    cevap = girisli.post("/ayarlar/sifre", data={})
    assert cevap.status_code == 400
    assert "Mevcut şifrenizi yazın." in cevap.text
    assert hesap(ayse) == once
