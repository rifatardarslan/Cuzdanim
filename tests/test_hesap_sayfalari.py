"""A7 ve A8: kayıt ve giriş sayfalarının arayüzü, hesap menüsü (kayit.html, giris.html, base.html)."""
import html
import re

import pytest

SIFRE = "guvenli-sifre-1"
KAYIT = {"ad": "Ayşe", "soyad": "Yılmaz", "eposta": "ayse@example.com", "sifre": SIFRE, "sifre_tekrar": SIFRE}


def input_etiketi(metin, ad):
    bulunan = re.search(rf'<input[^>]*\bname="{ad}"[^>]*>', metin)
    assert bulunan, f'name="{ad}" alanı yok'
    return bulunan.group(0)


def oznitelik(etiket, ad):
    bulunan = re.search(rf'\b{ad}="([^"]*)"', etiket)
    return html.unescape(bulunan.group(1)) if bulunan else None


def linkler(metin):
    """{yazı: adres}, içteki etiketler atılır."""
    return {
        html.unescape(re.sub(r"<[^>]+>", "", yazi)).strip(): html.unescape(adres)
        for adres, yazi in re.findall(r'<a\b[^>]*\bhref="([^"]*)"[^>]*>(.*?)</a>', metin, re.S)
    }


def menu(metin):
    bulunan = re.search(r'<div class="hesap-menu">(.*?)</div>', metin, re.S)
    assert bulunan, "hesap menüsü yok"
    return bulunan.group(1)


def kayit_ol(client, **degisen):
    return client.post("/kayit", data=KAYIT | degisen, follow_redirects=True)


# --- Kayıt sayfası (A7)


@pytest.mark.parametrize(
    "ad, tur, otomatik",
    [
        ("ad", "text", "given-name"),
        ("soyad", "text", "family-name"),
        ("eposta", "email", "email"),
        ("sifre", "password", "new-password"),
        ("sifre_tekrar", "password", "new-password"),
    ],
)
def test_kayit_alanlari(client, ad, tur, otomatik):
    etiket = input_etiketi(client.get("/kayit").text, ad)
    assert oznitelik(etiket, "type") == tur
    assert oznitelik(etiket, "autocomplete") == otomatik
    assert re.search(r"\brequired\b", etiket)


def test_kayit_sifre_alanlari_tarayicida_da_en_az_8_karakter(client):
    metin = client.get("/kayit").text
    for ad in ("sifre", "sifre_tekrar"):
        assert oznitelik(input_etiketi(metin, ad), "minlength") == "8"
    assert "En az 8 karakter." in metin


def test_kayit_sayfasi_bos_acilir_ve_ilk_alan_odaklanir(client):
    metin = client.get("/kayit").text
    for ad in ("ad", "soyad", "eposta"):
        assert oznitelik(input_etiketi(metin, ad), "value") == ""
    assert re.search(r"\bautofocus\b", input_etiketi(metin, "ad"))


def test_kayit_sayfasinda_baslik_ve_giris_linki(ac):
    sayfa = ac("/kayit")
    assert sayfa.baslik == "Kayıt ol"
    assert linkler(sayfa.metin)["Giriş yap"] == "/giris"
    assert "Hesabın var mı?" in sayfa.metin


def test_hatali_kayitta_bilgiler_geri_gelir_sifreler_gelmez(client):
    metin = kayit_ol(client, sifre_tekrar="baska-sifre-1").text
    assert "Şifreler aynı değil." in metin
    assert oznitelik(input_etiketi(metin, "ad"), "value") == "Ayşe"
    assert oznitelik(input_etiketi(metin, "soyad"), "value") == "Yılmaz"
    assert oznitelik(input_etiketi(metin, "eposta"), "value") == "ayse@example.com"
    for ad in ("sifre", "sifre_tekrar"):
        assert oznitelik(input_etiketi(metin, ad), "value") is None
    assert SIFRE not in metin


def test_hatali_kayitta_odak_ilk_alana_zorla_gitmez(client):
    metin = kayit_ol(client, sifre_tekrar="baska-sifre-1").text
    assert not re.search(r"\bautofocus\b", input_etiketi(metin, "ad"))


def test_kayit_formunda_geri_gelen_deger_html_olarak_calismaz(client):
    metin = kayit_ol(client, ad='"><script>alert(1)</script>', sifre_tekrar="baska-sifre-1").text
    assert "<script>alert(1)</script>" not in metin
    assert oznitelik(input_etiketi(metin, "ad"), "value") == '"><script>alert(1)</script>'


# --- Giriş sayfası (A8)


def test_giris_alanlari(client):
    metin = client.get("/giris").text
    eposta, sifre = input_etiketi(metin, "eposta"), input_etiketi(metin, "sifre")
    assert oznitelik(eposta, "type") == "email"
    assert oznitelik(eposta, "autocomplete") == "email"
    assert oznitelik(sifre, "type") == "password"
    assert oznitelik(sifre, "autocomplete") == "current-password"


def test_giris_sayfasinda_baslik_ve_kayit_linki(ac):
    sayfa = ac("/giris")
    assert sayfa.baslik == "Giriş yap"
    assert "Hesabın yok mu?" in sayfa.metin
    assert "/kayit" in linkler(sayfa.metin).values()


def test_giris_sayfasi_acilinca_odak_epostada(client):
    metin = client.get("/giris").text
    assert re.search(r"\bautofocus\b", input_etiketi(metin, "eposta"))
    assert not re.search(r"\bautofocus\b", input_etiketi(metin, "sifre"))


def test_hatali_giriste_eposta_kalir_odak_sifreye_gecer(client):
    kayit_ol(client)
    client.post("/cikis")
    metin = client.post("/giris", data={"eposta": "ayse@example.com", "sifre": "yanlis-sifre-1"}).text
    assert "E-posta ya da şifre hatalı." in metin
    assert oznitelik(input_etiketi(metin, "eposta"), "value") == "ayse@example.com"
    assert oznitelik(input_etiketi(metin, "sifre"), "value") is None
    assert re.search(r"\bautofocus\b", input_etiketi(metin, "sifre"))
    assert not re.search(r"\bautofocus\b", input_etiketi(metin, "eposta"))


# --- Hesap menüsü (A8, base.html)


@pytest.mark.parametrize("adres", ["/giris", "/kayit"])  # C6'dan beri / ve /ozet girişsiz açılmıyor
def test_giris_yokken_menude_giris_ve_kayit_ol(client, adres):
    hesap = menu(client.get(adres).text)
    assert linkler(hesap) == {"Giriş": "/giris", "Kayıt ol": "/kayit"}
    assert "<form" not in hesap


@pytest.mark.parametrize("adres", ["/", "/ozet", "/ozet?donem=hafta"])
def test_giris_varken_menude_ad_soyad_ve_cikis_dugmesi(client, adres):
    kayit_ol(client)
    hesap = menu(client.get(adres).text)
    assert re.search(r'<span class="kullanici">Ayşe Yılmaz</span>', hesap)
    assert linkler(hesap) == {}
    assert re.search(r'<form method="post" action="/cikis"[^>]*>\s*<button type="submit">Çıkış</button>', hesap)


def test_menudeki_cikis_dugmesi_calisir(client):
    kayit_ol(client)
    metin = client.post("/cikis", follow_redirects=True).text
    assert "Çıkış yaptınız." in metin
    assert "Kayıt ol" in linkler(menu(metin))


def test_menu_islemler_ve_ozet_linklerini_korur(client):
    kayit_ol(client)
    metin = client.get("/").text
    tum = linkler(metin)
    assert tum["İşlemler"] == "/"
    assert tum["Özet"] == "/ozet"
