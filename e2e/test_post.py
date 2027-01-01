"""POST isteklerini gerçek tarayıcıda dener (Playwright): kayıt olma, işlem ekleme, işlem silme.

Hatalı girdiler ve sınır durumları tests/ klasöründe; burada sadece formların tarayıcıda çalıştığına bakılır.
"""
from playwright.sync_api import expect

SIFRE = "tarayici-sifresi-1"


def gonder(page, adres, dugme):
    """Düğmeye basar, tarayıcının o adrese POST gönderdiğini ve sunucunun yönlendirdiğini kontrol eder."""
    with (
        page.expect_event("load"),
        page.expect_response(lambda cevap: adres in cevap.url and cevap.request.method == "POST") as bilgi,
    ):
        dugme.click()
    assert bilgi.value.status == 302


def kayit_ol(page, eposta):
    page.goto("/kayit")
    page.locator("[name=ad]").fill("Ayşe")
    page.locator("[name=soyad]").fill("Yılmaz")
    page.locator("[name=eposta]").fill(eposta)
    page.locator("[name=sifre]").fill(SIFRE)
    page.locator("[name=sifre_tekrar]").fill(SIFRE)
    gonder(page, "/kayit", page.get_by_role("button", name="Kayıt ol"))


def islem_ekle(page, tur, tutar, aciklama):
    page.locator("form.form [name=tur]").select_option(tur)
    page.locator("form.form [name=tutar]").fill(tutar)
    page.locator("form.form [name=aciklama]").fill(aciklama)
    gonder(page, "/ekle", page.get_by_role("button", name="Ekle"))


def test_kayit_ol(page):
    kayit_ol(page, "kayit@example.com")
    expect(page.locator(".hesap-menu .kullanici")).to_have_text("Ayşe Yılmaz")


def test_islem_ekle(page):
    kayit_ol(page, "ekle@example.com")
    islem_ekle(page, "gelir", "1000", "Aralık bursu")
    islem_ekle(page, "gider", "250.50", "Haftalık alışveriş")
    page.reload()  # kayıt kalıcı mı, sayfa yenilenince de görünmeli
    expect(page.get_by_role("row").filter(has_text="Haftalık alışveriş")).to_contain_text("250.50 ₺")
    expect(page.locator(".bakiye strong")).to_have_text("749.50 ₺")


def test_islem_sil(page):
    kayit_ol(page, "sil@example.com")
    islem_ekle(page, "gider", "30", "Otobüs kartı")
    satir = page.get_by_role("row").filter(has_text="Otobüs kartı")
    page.once("dialog", lambda pencere: pencere.accept())  # "Bu işlem silinsin mi?" → Tamam
    gonder(page, "/sil/", satir.get_by_role("button", name="Sil"))
    expect(page.locator(".flash")).to_have_text("İşlem silindi.")
    expect(satir).to_have_count(0)
