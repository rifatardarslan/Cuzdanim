"""İşlem düzenleme ve silme (A5, app.py)."""
import pytest


def form(**degisen):
    veri = {"tur": "gider", "tutar": "100", "kategori": "Market", "tarih": "2026-12-15", "aciklama": ""}
    veri.update(degisen)
    return veri


def test_listede_her_islemin_duzenle_ve_sil_butonu_var(client, ekle):
    ekle("gider", 10)
    ekle("gelir", 20, "Burs")
    sayfa = client.get("/").text
    for islem_id in (1, 2):
        assert f'href="/duzenle/{islem_id}"' in sayfa
        assert f'action="/sil/{islem_id}"' in sayfa


# --- Düzenleme


def test_duzenleme_formu_mevcut_degerlerle_acilir(client, ekle):
    ekle("gider", 125.5, "Yemek", "2026-12-13", "simit")
    cevap = client.get("/duzenle/1")
    assert cevap.status_code == 200
    sayfa = cevap.text
    assert "İşlemi düzenle" in sayfa
    assert '<option value="gider" selected>Gider</option>' in sayfa
    assert 'name="tutar" step="0.01" min="0.01" value="125.5"' in sayfa
    assert "<option selected>Yemek</option>" in sayfa
    assert 'value="2026-12-13"' in sayfa
    assert 'value="simit"' in sayfa


def test_duzenleme_kaydedilir(client, ekle, islemler):
    ekle("gider", 10, "Market", "2026-12-01", "eski")
    cevap = client.post(
        "/duzenle/1",
        data=form(tur="gelir", tutar="20,5", kategori="Burs", tarih="2026-12-02", aciklama="yeni"),
        follow_redirects=True,
    )
    assert "İşlem güncellendi." in cevap.text
    assert islemler() == [
        {"id": 1, "tur": "gelir", "tutar": 20.5, "kategori": "Burs", "aciklama": "yeni", "tarih": "2026-12-02"}
    ]


def test_duzenlemeden_sonra_ana_sayfaya_doner(client, ekle):
    ekle("gider", 10)
    cevap = client.post("/duzenle/1", data=form())
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/"


def test_sadece_secilen_islem_degisir(client, ekle, islemler):
    ekle("gider", 10, aciklama="birinci")
    ekle("gider", 20, aciklama="ikinci")
    client.post("/duzenle/2", data=form(tutar="99", aciklama="ikinci-degisti"))
    assert [(i["tutar"], i["aciklama"]) for i in islemler()] == [(10, "birinci"), (99, "ikinci-degisti")]


@pytest.mark.parametrize(
    "degisen, mesaj",
    [
        ({"tutar": "0"}, "Tutar sıfırdan büyük bir sayı olmalı."),
        ({"tur": "x"}, "Tür gelir ya da gider olmalı."),
        ({"kategori": ""}, "Kategori seçin."),
    ],
)
def test_hatali_duzenleme_kaydedilmez_ve_form_acik_kalir(client, ekle, islemler, degisen, mesaj):
    ekle("gider", 10, "Market", "2026-12-01", "ilk hali")
    cevap = client.post("/duzenle/1", data=form(aciklama="yazilan", **degisen))
    assert cevap.status_code == 200
    assert mesaj in cevap.text
    assert "İşlemi düzenle" in cevap.text
    assert 'value="yazilan"' in cevap.text  # kullanıcının yazdığı kaybolmaz
    assert islemler()[0]["aciklama"] == "ilk hali"


# --- Silme


def test_silme(client, ekle, islemler):
    ekle("gider", 10, aciklama="kalacak")
    ekle("gider", 20, aciklama="silinecek")
    cevap = client.post("/sil/2", follow_redirects=True)
    assert "İşlem silindi." in cevap.text
    assert [i["aciklama"] for i in islemler()] == ["kalacak"]


def test_silmeden_sonra_ana_sayfaya_doner(client, ekle):
    ekle("gider", 10)
    cevap = client.post("/sil/1")
    assert cevap.status_code == 302
    assert cevap.headers["Location"] == "/"


def test_silme_adres_cubugundan_yapilamaz(client, ekle, islemler):
    ekle("gider", 10)
    assert client.get("/sil/1").status_code == 405
    assert len(islemler()) == 1


def test_silmeden_once_onay_sorulur(client, ekle):
    ekle("gider", 10)
    assert "return confirm('Bu işlem silinsin mi?')" in client.get("/").text


# --- Olmayan işlem


@pytest.mark.parametrize(
    "metot, yol",
    [("get", "/duzenle/99"), ("post", "/duzenle/99"), ("post", "/sil/99")],
)
def test_olmayan_islem_404(client, ekle, islemler, metot, yol):
    ekle("gider", 10)
    cevap = getattr(client, metot)(yol, data=form())
    assert cevap.status_code == 404
    assert len(islemler()) == 1


def test_id_sayi_degilse_404(client):
    assert client.get("/duzenle/abc").status_code == 404
