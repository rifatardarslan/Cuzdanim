"""İşlem listesinde kategori ve tür filtresi (A6, app.py)."""
import re

import pytest

HEPSI = ["fatura-gideri", "maas-geliri", "market-gideri", "market-iadesi"]


@pytest.fixture
def ornek(ekle):
    ekle("gider", 100, "Market", aciklama="market-gideri")
    ekle("gider", 200, "Fatura", aciklama="fatura-gideri")
    ekle("gelir", 300, "Maaş", aciklama="maas-geliri")
    ekle("gelir", 50, "Market", aciklama="market-iadesi")


def gorunen(sayfa):
    """Listede görünen işlemlerin açıklamaları, alfabetik."""
    return sorted(re.findall(r"<td>([a-z]+-[a-z]+)</td>", sayfa))


@pytest.mark.parametrize(
    "filtre, beklenen",
    [
        ({}, HEPSI),
        ({"tur": "gider"}, ["fatura-gideri", "market-gideri"]),
        ({"tur": "gelir"}, ["maas-geliri", "market-iadesi"]),
        ({"kategori": "Market"}, ["market-gideri", "market-iadesi"]),
        ({"kategori": "Market", "tur": "gider"}, ["market-gideri"]),
        ({"kategori": "Maaş", "tur": "gelir"}, ["maas-geliri"]),
        ({"tur": "hepsi"}, HEPSI),  # geçersiz tür yok sayılır
        ({"kategori": "", "tur": ""}, HEPSI),  # boş filtre uygulanmaz
    ],
)
def test_filtre(client, ornek, filtre, beklenen):
    assert gorunen(client.get("/", query_string=filtre).text) == beklenen


def test_sonucsuz_filtre_mesaji(client, ornek):
    sayfa = client.get("/", query_string={"kategori": "Eğlence"}).text
    assert "Bu filtreye uyan işlem yok." in sayfa
    assert "Henüz işlem yok." not in sayfa
    assert gorunen(sayfa) == []


def test_hic_islem_yokken_filtre_mesaji_degil_bos_liste_mesaji(client):
    sayfa = client.get("/").text
    assert "Henüz işlem yok." in sayfa
    assert "Bu filtreye uyan işlem yok." not in sayfa


@pytest.mark.parametrize(
    "filtre, temizle_var",
    [({}, False), ({"tur": "gider"}, True), ({"kategori": "Market"}, True), ({"tur": "hepsi"}, False)],
)
def test_temizle_linki_sadece_filtre_varken(client, ornek, filtre, temizle_var):
    sayfa = client.get("/", query_string=filtre).text
    assert ('<a href="/">Temizle</a>' in sayfa) is temizle_var


def test_secili_filtre_formda_isaretli_kalir(client, ornek):
    sayfa = client.get("/", query_string={"tur": "gider", "kategori": "Fatura"}).text
    assert '<option value="gider" selected>Gider</option>' in sayfa
    assert "<option selected>Fatura</option>" in sayfa


def test_filtre_formu_get_ile_ana_sayfaya_gider(client):
    assert '<form method="get" action="/" class="filtre">' in client.get("/").text


def test_sql_enjeksiyonu_calismaz(client, ornek, islemler):
    sayfa = client.get("/", query_string={"kategori": "' OR 1=1 --"}).text
    assert "Bu filtreye uyan işlem yok." in sayfa
    assert len(islemler()) == 4


def test_filtre_degerleri_html_olarak_calismaz(client, ornek):
    sayfa = client.get("/", query_string={"kategori": '"><script>alert(1)</script>'}).text
    assert "<script>alert(1)</script>" not in sayfa
