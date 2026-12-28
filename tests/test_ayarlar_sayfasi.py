"""A9: ayarlar sayfasının arayüzü (ayarlar.html) ve üst menüdeki Ayarlar linki (base.html)."""

import html
import re

import pytest

SIFRE = "guvenli-sifre-1"
KAYIT = {"ad": "Ayşe", "soyad": "Yılmaz", "eposta": "ayse@example.com", "sifre": SIFRE, "sifre_tekrar": SIFRE}


def kayit_ol(client, **degisen):
    return client.post("/kayit", data=KAYIT | degisen, follow_redirects=True)


def input_etiketi(metin, ad):
    bulunan = re.search(rf'<input[^>]*\bname="{ad}"[^>]*>', metin)
    assert bulunan, f'name="{ad}" alanı yok'
    return bulunan.group(0)


def oznitelik(etiket, ad):
    bulunan = re.search(rf'\b{ad}="([^"]*)"', etiket)
    return html.unescape(bulunan.group(1)) if bulunan else None


def formlar(metin):
    """{action: formun içi}"""
    return {
        html.unescape(adres): ic
        for adres, ic in re.findall(r'<form\b[^>]*\baction="([^"]*)"[^>]*>(.*?)</form>', metin, re.S)
    }


def ust_menu(metin):
    """<nav> içinde, hesap menüsünden önceki kısım: İşlemler, Özet, ..."""
    bulunan = re.search(r"<nav>(.*?)<div class=\"hesap-menu\">", metin, re.S)
    assert bulunan, "üst menü yok"
    return bulunan.group(1)


@pytest.fixture
def ayarlar(client):
    """Giriş yapılmış hâlde ayarlar sayfasının HTML'i."""
    kayit_ol(client)
    return client.get("/ayarlar").get_data(as_text=True)


# --- Üst menüdeki Ayarlar linki


def test_giris_varken_ust_menude_ayarlar_linki(client, ac):
    kayit_ol(client)
    sayfa = ac("/")
    assert sayfa.linkler["Ayarlar"] == "/ayarlar"
    assert "Bilgilerim" in sayfa.git("Ayarlar").metin


@pytest.mark.parametrize("adres", ["/", "/ozet", "/ayarlar"])
def test_ayarlar_linki_her_sayfada(client, adres):
    kayit_ol(client)
    assert 'href="/ayarlar"' in ust_menu(client.get(adres).get_data(as_text=True))


def test_girisi_yokken_ayarlar_linki_yok(client):
    metin = client.get("/giris").get_data(as_text=True)
    assert 'href="/ayarlar"' not in metin
    assert ">Ayarlar<" not in metin


def test_ayarlar_sayfasinda_link_etkin_gorunur(client):
    kayit_ol(client)
    menu = ust_menu(client.get("/ayarlar").get_data(as_text=True))
    assert re.search(r'<a href="/ayarlar"[^>]*aria-current="page"', menu)
    menu = ust_menu(client.get("/").get_data(as_text=True))
    assert "aria-current" not in menu


# --- Sayfanın kendisi


def test_baslik_ve_bolumler(ayarlar):
    assert "<title>Ayarlar · Cüzdanım</title>" in ayarlar
    assert ayarlar.index("Bilgilerim") < ayarlar.index("Şifre değiştir")
    assert ayarlar.count('<section class="kart') == 2


def test_formlar_dogru_adreslere_post_eder(ayarlar):
    bulunan = formlar(ayarlar)
    assert set(bulunan) >= {"/ayarlar/bilgiler", "/ayarlar/sifre"}
    for adres in ("/ayarlar/bilgiler", "/ayarlar/sifre"):
        assert re.search(rf'<form\b[^>]*method="post"[^>]*action="{adres}"', ayarlar)
    assert {"ad", "soyad", "eposta"} <= set(re.findall(r'name="(\w+)"', bulunan["/ayarlar/bilgiler"]))
    assert set(re.findall(r'name="(\w+)"', bulunan["/ayarlar/sifre"])) == {
        "mevcut_sifre",
        "yeni_sifre",
        "yeni_sifre_tekrar",
    }


@pytest.mark.parametrize(
    "ad, tur, otomatik",
    [
        ("ad", "text", "given-name"),
        ("soyad", "text", "family-name"),
        ("eposta", "email", "email"),
        ("mevcut_sifre", "password", "current-password"),
        ("yeni_sifre", "password", "new-password"),
        ("yeni_sifre_tekrar", "password", "new-password"),
    ],
)
def test_alan_turu_ve_otomatik_doldurma(ayarlar, ad, tur, otomatik):
    etiket = input_etiketi(ayarlar, ad)
    assert oznitelik(etiket, "type") == tur
    assert oznitelik(etiket, "autocomplete") == otomatik
    assert re.search(r"\brequired\b", etiket)


@pytest.mark.parametrize("ad", ["yeni_sifre", "yeni_sifre_tekrar"])
def test_yeni_sifre_en_az_8_karakter(ayarlar, ad):
    assert oznitelik(input_etiketi(ayarlar, ad), "minlength") == "8"


def test_yeni_sifre_ipucu_alana_bagli(ayarlar):
    ipucu_id = oznitelik(input_etiketi(ayarlar, "yeni_sifre"), "aria-describedby")
    assert ipucu_id
    assert re.search(rf'id="{ipucu_id}"[^>]*>En az 8 karakter\.', ayarlar)


def test_mevcut_bilgiler_doldurulmus_gelir(ayarlar):
    assert oznitelik(input_etiketi(ayarlar, "ad"), "value") == "Ayşe"
    assert oznitelik(input_etiketi(ayarlar, "soyad"), "value") == "Yılmaz"
    assert oznitelik(input_etiketi(ayarlar, "eposta"), "value") == "ayse@example.com"


@pytest.mark.parametrize("ad", ["mevcut_sifre", "yeni_sifre", "yeni_sifre_tekrar"])
def test_sifre_alanlari_bos_gelir(ayarlar, ad):
    assert oznitelik(input_etiketi(ayarlar, ad), "value") is None


def test_yanlis_sifreden_sonra_sifre_alanlari_doldurulmaz(client):
    kayit_ol(client)
    yanit = client.post(
        "/ayarlar/sifre",
        data={"mevcut_sifre": "yanlis-sifre-9", "yeni_sifre": "yeni-sifre-12", "yeni_sifre_tekrar": "yeni-sifre-12"},
        follow_redirects=True,
    )
    metin = yanit.get_data(as_text=True)
    for ad in ("mevcut_sifre", "yeni_sifre", "yeni_sifre_tekrar"):
        assert oznitelik(input_etiketi(metin, ad), "value") is None
    assert "yanlis-sifre-9" not in metin
    assert "yeni-sifre-12" not in metin


def test_hatali_bilgiler_formda_kalir(client):
    kayit_ol(client)
    yanit = client.post(
        "/ayarlar/bilgiler", data={"ad": "Ayşe Nur", "soyad": "", "eposta": "ayse@example.com"}, follow_redirects=True
    )
    metin = yanit.get_data(as_text=True)
    assert oznitelik(input_etiketi(metin, "ad"), "value") == "Ayşe Nur"
    assert oznitelik(input_etiketi(metin, "soyad"), "value") == ""


def test_ad_html_olarak_calismaz(client):
    kayit_ol(client, ad='"><script>alert(1)</script>')
    metin = client.get("/ayarlar").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in metin
    assert oznitelik(input_etiketi(metin, "ad"), "value") == '"><script>alert(1)</script>'


def test_girisi_yokken_sayfa_acilmaz(client):
    yanit = client.get("/ayarlar")
    assert yanit.status_code == 302
    assert yanit.headers["Location"].startswith("/giris")
