"""C6 (ilk yarı): giriş, çıkış ve menüdeki hesap linkleri (hesap.py, base.html).

Arayüzle ortak isimler README "İş bölümü"nde: endpoint'ler hesap.giris ve hesap.cikis (POST formu);
alanlar eposta, sifre; menü giriş yoksa "Giriş · Kayıt ol", varsa "Ad Soyad · ... · Çıkış".
Giriş zorunluluğu (C6'nın ikinci yarısı) burada yok: bu testler ana sayfanın girişsiz açılmasına dayanmaz.
"""
import html
import re

import pytest
from flask import g, url_for
from werkzeug.security import generate_password_hash

import db
import hesap

SIFRE = "gizli-sifre-1"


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


def giris_yap(client, eposta="ayse@example.com", sifre=SIFRE, **ekstra):
    return client.post("/giris", data={"eposta": eposta, "sifre": sifre} | ekstra)


def oturumdaki_id(client):
    with client.session_transaction() as oturum:
        return oturum.get("kullanici_id")


def input_etiketi(metin, ad):
    """name="ad" olan <input ...> etiketi. Özniteliklerin sırası önemli değil (şablonu Arda yeniden tasarlayacak)."""
    bulunan = re.search(rf'<input[^>]*\bname="{ad}"[^>]*>', metin)
    assert bulunan, f"{ad} alanı bulunamadı"
    return bulunan.group(0)


def input_degeri(metin, ad):
    deger = re.search(r'\bvalue="([^"]*)"', input_etiketi(metin, ad))
    return deger.group(1) if deger else None


def linkler(metin):
    """{yazı: adres}. conftest'teki Sayfa.linkler'den farkı: href'in ilk öznitelik olması gerekmez."""
    return {
        html.unescape(re.sub(r"<[^>]+>", "", yazi)).strip(): html.unescape(adres)
        for adres, yazi in re.findall(r'<a\b[^>]*\bhref="([^"]*)"[^>]*>(.*?)</a>', metin, re.S)
    }


def cikis_formu_var(metin):
    """action="/cikis" ve method="post" olan bir <form> var mı (öznitelik sırası önemli değil)."""
    return any(
        re.search(r'\bmethod="post"', etiket, re.I) and 'action="/cikis"' in etiket
        for etiket in re.findall(r"<form\b[^>]*>", metin)
    )


# --- Sayfa


def test_giris_sayfasi_acilir(client):
    cevap = client.get("/giris")
    assert cevap.status_code == 200
    assert "Giriş" in cevap.text
    assert re.search(r'<form[^>]*\bmethod="post"', cevap.text)


def test_endpoint_adlari(app):
    with app.test_request_context():
        assert url_for("hesap.giris") == "/giris"
        assert url_for("hesap.cikis") == "/cikis"


@pytest.mark.parametrize("alan", ["eposta", "sifre"])
def test_form_alanlari(client, alan):
    assert input_etiketi(client.get("/giris").text, alan)


def test_sifre_alani_gizli(client):
    assert 'type="password"' in input_etiketi(client.get("/giris").text, "sifre")


def test_bos_formla_acilir(client):
    metin = client.get("/giris").text
    assert input_degeri(metin, "eposta") in ("", None)
    assert input_degeri(metin, "sifre") in ("", None)


# --- Başarılı giriş


def test_dogru_bilgilerle_giris(client, ayse):
    cevap = giris_yap(client)
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/"
    assert oturumdaki_id(client) == ayse


def test_hos_geldiniz_mesaji(client, ayse):
    metin = client.post("/giris", data={"eposta": "ayse@example.com", "sifre": SIFRE}, follow_redirects=True).text
    assert "Hoş geldiniz, Ayşe." in metin


def test_g_kullanici_giristen_sonra_dolu(client, ayse):
    giris_yap(client)
    with client:
        client.get("/giris")  # giriş yapılmışsa yönlendirir; g yine de dolar
        assert g.kullanici == {"id": ayse, "ad": "Ayşe", "soyad": "Yılmaz", "eposta": "ayse@example.com"}


@pytest.mark.parametrize("eposta", ["AYSE@example.com", "Ayse@Example.Com", "  ayse@example.com  ", "\tayse@example.com\n"])
def test_eposta_buyuk_kucuk_harf_ve_bosluk_farki_sayilmaz(client, ayse, eposta):
    assert giris_yap(client, eposta=eposta).status_code == 302
    assert oturumdaki_id(client) == ayse


def test_dogru_kullanici_secilir(client, kullanici_ekle):
    kullanici_ekle()
    mehmet = kullanici_ekle("Mehmet", "Kaya", "mehmet@example.com", "mehmetin-sifresi")
    giris_yap(client, eposta="mehmet@example.com", sifre="mehmetin-sifresi")
    assert oturumdaki_id(client) == mehmet


def test_baskasinin_sifresiyle_girilemez(client, kullanici_ekle):
    kullanici_ekle()
    kullanici_ekle("Mehmet", "Kaya", "mehmet@example.com", "mehmetin-sifresi")
    cevap = giris_yap(client, eposta="ayse@example.com", sifre="mehmetin-sifresi")
    assert cevap.status_code == 400
    assert oturumdaki_id(client) is None


def test_eski_oturum_bilgileri_silinir(client, ayse):
    with client.session_transaction() as oturum:
        oturum["eski_bilgi"] = "x"
    giris_yap(client)
    with client.session_transaction() as oturum:
        assert "eski_bilgi" not in oturum
        assert oturum["kullanici_id"] == ayse


def test_kayit_olan_kullanici_giris_yapabilir(app, client):
    veri = {"ad": "Ayşe", "soyad": "Yılmaz", "eposta": "Ayse@Example.com", "sifre": SIFRE, "sifre_tekrar": SIFRE}
    app.test_client().post("/kayit", data=veri)
    assert giris_yap(client, eposta="ayse@example.com").status_code == 302
    assert oturumdaki_id(client) is not None


def test_sifredeki_bosluklar_onemli(client, kullanici_ekle):
    kullanici_ekle(sifre=" ara bosluk ")
    assert giris_yap(client, sifre="ara bosluk").status_code == 400
    assert giris_yap(client, sifre=" ara bosluk ").status_code == 302


# --- Hatalı giriş: mesaj çıkar, giriş yapılmaz


@pytest.mark.parametrize(
    "eposta, sifre",
    [
        ("ayse@example.com", "yanlis-sifre"),
        ("ayse@example.com", SIFRE.upper()),
        ("ayse@example.com", SIFRE + " "),
        ("ayse@example.com", SIFRE[:-1]),
        ("yok@example.com", SIFRE),
        ("ayse@example.co", SIFRE),
        ("ayse", SIFRE),
    ],
)
def test_hatali_bilgiler(client, ayse, eposta, sifre):
    cevap = giris_yap(client, eposta=eposta, sifre=sifre)
    assert cevap.status_code == 400
    assert "E-posta ya da şifre hatalı." in cevap.text
    assert oturumdaki_id(client) is None


def test_kayitli_olmayan_adres_belli_edilmez(client, ayse):
    """Yanlış şifre ile kayıtlı olmayan adres aynı cevabı alır: sayfadan hangi adreslerin kayıtlı olduğu öğrenilemez."""
    yanlis_sifre = giris_yap(client, eposta="ayse@example.com", sifre="yanlis-sifre")
    kayitsiz = giris_yap(client, eposta="yok@example.com", sifre="yanlis-sifre")
    assert yanlis_sifre.status_code == kayitsiz.status_code == 400
    assert yanlis_sifre.text.replace("ayse@example.com", "yok@example.com") == kayitsiz.text


def test_kayitli_olmayan_adreste_de_sifre_kontrolu_yapilir(client, monkeypatch):
    """Cevap süresi de adresi belli etmesin: adres bulunamasa da şifre bir hash ile karşılaştırılır."""
    kontroller = []
    asil = hesap.check_password_hash
    monkeypatch.setattr(hesap, "check_password_hash", lambda h, s: kontroller.append(h) or asil(h, s))
    giris_yap(client, eposta="yok@example.com")
    assert len(kontroller) == 1


@pytest.mark.parametrize(
    "veri",
    [
        {"eposta": "", "sifre": ""},
        {"eposta": "ayse@example.com", "sifre": ""},
        {"eposta": "", "sifre": SIFRE},
        {"eposta": "   ", "sifre": SIFRE},
        {},
        {"eposta": "ayse@example.com"},
        {"sifre": SIFRE},
    ],
)
def test_bos_alanlar(client, ayse, veri):
    cevap = client.post("/giris", data=veri)
    assert cevap.status_code == 400
    assert "E-posta ve şifrenizi yazın." in cevap.text
    assert oturumdaki_id(client) is None


def test_hatali_giriste_eposta_geri_gelir_sifre_gelmez(client, ayse):
    metin = giris_yap(client, eposta="  Ayse@Example.com ", sifre="yanlis-sifre-123").text
    assert input_degeri(metin, "eposta") == "ayse@example.com"
    assert input_degeri(metin, "sifre") in ("", None)
    assert "yanlis-sifre-123" not in metin


def test_hatali_giriste_html_calismaz(client):
    metin = giris_yap(client, eposta='"><script>alert(1)</script>', sifre="x").text
    assert "<script>alert(1)</script>" not in metin
    assert "&lt;script&gt;" in metin


def test_sql_karakterleri_giris_yaptirmaz(client, ayse):
    for eposta in ("' OR '1'='1", "ayse@example.com' --", "' OR 1=1 --"):
        cevap = giris_yap(client, eposta=eposta, sifre="' OR '1'='1")
        assert cevap.status_code == 400, eposta
        assert oturumdaki_id(client) is None, eposta


def test_bozuk_hash_500_vermez(app, client):
    with app.app_context():
        conn = db.get_db()
        conn.execute(
            "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES ('A', 'B', 'bozuk@example.com', 'x')"
        )
        conn.commit()
    cevap = giris_yap(client, eposta="bozuk@example.com", sifre="x")
    assert cevap.status_code == 400
    assert oturumdaki_id(client) is None


# --- Giriş yapmış kullanıcı


def test_giris_yapmisken_giris_sayfasi_ana_sayfaya_yonlendirir(client, ayse):
    giris_yap(client)
    cevap = client.get("/giris")
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/"


def test_giris_yapmisken_baska_hesaba_gecilmez(client, ayse, kullanici_ekle):
    """Başka hesaba geçmek için önce çıkış yapılır."""
    kullanici_ekle("Mehmet", "Kaya", "mehmet@example.com", "mehmetin-sifresi")
    giris_yap(client)
    cevap = giris_yap(client, eposta="mehmet@example.com", sifre="mehmetin-sifresi")
    assert cevap.status_code == 302
    assert oturumdaki_id(client) == ayse


# --- Çıkış


def test_cikis_oturumu_kapatir(client, ayse):
    giris_yap(client)
    cevap = client.post("/cikis")
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/giris"
    assert oturumdaki_id(client) is None


def test_cikis_mesaji(client, ayse):
    giris_yap(client)
    metin = client.post("/cikis", follow_redirects=True).text
    assert "Çıkış yaptınız." in metin
    assert input_etiketi(metin, "eposta")  # giriş sayfasına döndü


def test_cikistan_sonra_g_kullanici_none(client, ayse):
    giris_yap(client)
    client.post("/cikis")
    with client:
        client.get("/giris")
        assert g.kullanici is None


def test_cikis_butun_oturum_bilgilerini_siler(client, ayse):
    giris_yap(client)
    with client.session_transaction() as oturum:
        oturum["baska_bilgi"] = "x"
    client.post("/cikis")
    with client.session_transaction() as oturum:
        assert dict(oturum).keys() <= {"_flashes"}


def test_cikis_get_ile_yapilamaz(client, ayse):
    """Çıkış link değil form: başka bir sitedeki <img src="/cikis"> kullanıcıyı çıkaramasın."""
    giris_yap(client)
    assert client.get("/cikis").status_code == 405
    assert oturumdaki_id(client) == ayse


def test_giris_yokken_cikis_hata_vermez(client):
    cevap = client.post("/cikis")
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/giris"


def test_cikistan_sonra_tekrar_giris(client, ayse):
    giris_yap(client)
    client.post("/cikis")
    assert giris_yap(client).status_code == 302
    assert oturumdaki_id(client) == ayse


def test_cikistan_sonra_kayit_sayfasi_acilir(client, ayse):
    giris_yap(client)
    assert client.get("/kayit").status_code == 302
    client.post("/cikis")
    assert client.get("/kayit").status_code == 200


# --- Menü (base.html)


def test_giris_yokken_giris_ve_kayit_sayfalari_birbirine_link_verir(client):
    """Menüde ya da sayfanın içinde olabilir; giriş yokken açılabilen sayfalar sadece bu ikisi."""
    giris, kayit = client.get("/giris").text, client.get("/kayit").text
    assert "/kayit" in linkler(giris).values()
    assert "/giris" in linkler(kayit).values()


@pytest.mark.parametrize("adres", ["/giris", "/kayit"])
def test_giris_yokken_menude_cikis_ve_ad_yok(client, ayse, adres):
    metin = client.get(adres).text
    assert not cikis_formu_var(metin)
    assert "Ayşe Yılmaz" not in metin


@pytest.mark.parametrize("adres", ["/", "/ozet", "/ozet?donem=ay"])
def test_giris_varken_menude_ad_soyad_ve_cikis(client, ayse, adres):
    giris_yap(client)
    metin = client.get(adres).text
    assert "Ayşe Yılmaz" in metin
    assert cikis_formu_var(metin)
    assert "Giriş" not in linkler(metin)
    assert "Kayıt ol" not in linkler(metin)


def test_menudeki_ad_html_olarak_calismaz(client, kullanici_ekle):
    kullanici_ekle(ad="<b>Ayşe</b>", soyad="<i>Yılmaz</i>", eposta="html@example.com")
    giris_yap(client, eposta="html@example.com")
    metin = client.get("/ozet").text
    assert "<b>Ayşe</b>" not in metin
    assert "<i>Yılmaz</i>" not in metin
    assert "&lt;b&gt;Ayşe&lt;/b&gt;" in metin


def test_cikistan_sonra_menu_eski_haline_doner(client, ayse):
    giris_yap(client)
    metin = client.post("/cikis", follow_redirects=True).text
    assert "Ayşe Yılmaz" not in metin
    assert "/kayit" in linkler(metin).values()
    assert not cikis_formu_var(metin)
