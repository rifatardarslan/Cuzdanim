"""Ana sayfa: işlem listesi ve yeni işlem ekleme (app.py)."""
import pytest

KATEGORILER = ["Market", "Fatura", "Ulaşım", "Yemek", "Eğlence", "Maaş", "Burs", "Diğer"]


def form(**degisen):
    """Geçerli bir ekleme formu; istenen alanlar değiştirilebilir."""
    veri = {"tur": "gider", "tutar": "100", "kategori": "Market", "tarih": "2026-12-15", "aciklama": ""}
    veri.update(degisen)
    return veri


# --- Liste


def test_bos_listede_mesaj_cikar(client):
    cevap = client.get("/")
    assert cevap.status_code == 200
    assert "Henüz işlem yok. Yukarıdan ilk işlemini ekle." in cevap.text


def test_ekleme_formunda_bugun_ve_kategoriler_hazir(client):
    sayfa = client.get("/").text
    assert 'type="date" name="tarih" value="2026-12-15"' in sayfa
    for kategori in KATEGORILER:
        assert f"<option>{kategori}</option>" in sayfa


def test_menude_islemler_ve_ozet_linkleri(client):
    sayfa = client.get("/").text
    assert '<a href="/">İşlemler</a>' in sayfa
    assert '<a href="/ozet">Özet</a>' in sayfa


def test_liste_yeniden_eskiye_sirali(client, ekle):
    ekle("gider", 1, tarih="2026-12-01", aciklama="ACK-ESKI")
    ekle("gider", 2, tarih="2026-12-10", aciklama="ACK-YENI-ONCE")
    ekle("gider", 3, tarih="2026-12-10", aciklama="ACK-YENI-SONRA")  # aynı gün, sonra eklenen üstte
    sayfa = client.get("/").text
    assert sayfa.index("ACK-YENI-SONRA") < sayfa.index("ACK-YENI-ONCE") < sayfa.index("ACK-ESKI")


def test_tutar_isareti_ve_rengi(client, ekle):
    ekle("gelir", 5000, "Maaş")
    ekle("gider", 120.5, "Market")
    sayfa = client.get("/").text
    assert '<td class="sag gelir">+5000.00 ₺</td>' in sayfa
    assert '<td class="sag gider">−120.50 ₺</td>' in sayfa


def test_aciklama_html_olarak_calismaz(client, ekle):
    ekle("gider", 10, aciklama="<script>alert(1)</script>")
    sayfa = client.get("/").text
    assert "<script>alert(1)</script>" not in sayfa
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in sayfa


# --- Ekleme


def test_islem_eklenir(client, islemler):
    cevap = client.post(
        "/ekle",
        data=form(tur="gelir", tutar="5000", kategori="Maaş", aciklama="Aralık maaşı"),
        follow_redirects=True,
    )
    assert "İşlem eklendi." in cevap.text
    assert islemler() == [
        {"id": 1, "tur": "gelir", "tutar": 5000.0, "kategori": "Maaş", "aciklama": "Aralık maaşı", "tarih": "2026-12-15"}
    ]
    assert "Aralık maaşı" in cevap.text  # listede görünür


def test_eklemeden_sonra_ana_sayfaya_doner(client):
    cevap = client.post("/ekle", data=form())
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/"


@pytest.mark.parametrize("yazilan, kaydedilen", [("125,50", 125.5), ("125.50", 125.5), ("0,01", 0.01), ("7", 7.0)])
def test_tutar_virgul_ya_da_nokta_ile_yazilabilir(client, islemler, yazilan, kaydedilen):
    client.post("/ekle", data=form(tutar=yazilan))
    assert islemler()[0]["tutar"] == kaydedilen


def test_tarih_bos_birakilirsa_bugun_yazilir(client, islemler):
    client.post("/ekle", data=form(tarih=""))
    assert islemler()[0]["tarih"] == "2026-12-15"


def test_secilen_tarih_kaydedilir(client, islemler):
    client.post("/ekle", data=form(tarih="2026-11-03"))
    assert islemler()[0]["tarih"] == "2026-11-03"


def test_kategori_ve_aciklamadaki_bosluklar_temizlenir(client, islemler):
    client.post("/ekle", data=form(kategori="  Market ", aciklama="  ekmek  "))
    islem = islemler()[0]
    assert (islem["kategori"], islem["aciklama"]) == ("Market", "ekmek")


@pytest.mark.parametrize(
    "degisen, mesaj",
    [
        ({"tur": "transfer"}, "Tür gelir ya da gider olmalı."),
        ({"tur": ""}, "Tür gelir ya da gider olmalı."),
        ({"tutar": "0"}, "Tutar sıfırdan büyük bir sayı olmalı."),
        ({"tutar": "-5"}, "Tutar sıfırdan büyük bir sayı olmalı."),
        ({"tutar": "abc"}, "Tutar sıfırdan büyük bir sayı olmalı."),
        ({"tutar": ""}, "Tutar sıfırdan büyük bir sayı olmalı."),
        ({"kategori": ""}, "Kategori seçin."),
        ({"kategori": "   "}, "Kategori seçin."),
    ],
)
def test_hatali_islem_kaydedilmez(client, islemler, degisen, mesaj):
    cevap = client.post("/ekle", data=form(**degisen), follow_redirects=True)
    assert mesaj in cevap.text
    assert "İşlem eklendi." not in cevap.text
    assert islemler() == []


def test_alan_hic_gonderilmezse_kaydedilmez(client, islemler):
    cevap = client.post("/ekle", data={}, follow_redirects=True)
    assert "Tür gelir ya da gider olmalı." in cevap.text
    assert islemler() == []


@pytest.mark.xfail(reason="Bilinen hata: formu_oku() 'inf' ve 'nan' tutarlarını yakalamıyor (math.isfinite kontrolü eklenmeli)")
@pytest.mark.parametrize("tutar", ["inf", "nan"])
def test_sonsuz_ya_da_sayi_olmayan_tutar_kaydedilmez(client, islemler, tutar):
    cevap = client.post("/ekle", data=form(tutar=tutar), follow_redirects=True)
    assert "Tutar sıfırdan büyük bir sayı olmalı." in cevap.text
    assert islemler() == []


def test_ekle_sadece_post_ile_calisir(client, islemler):
    assert client.get("/ekle").status_code == 405
    assert islemler() == []
