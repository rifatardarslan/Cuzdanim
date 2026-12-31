"""Bütün testlerin ortak hazırlıkları.

- Her test kendi boş, geçici veritabanıyla çalışır; gerçek cuzdan.sqlite'a dokunulmaz.
- "Bugün" her zaman 15 Aralık 2026 Salı kabul edilir, testler hangi gün çalışırsa çalışsın aynı sonucu verir.
- C6'dan beri sayfalar giriş istiyor. `client` test kullanıcısıyla giriş yapmış olarak başlar, `ekle` işlemleri
  onun adına ekler. Hesapların kendisini test eden dosyalar (HESAP_TESTLERI) girişsiz ve kullanıcısız başlar.
"""
import html
import re
from datetime import date

import pytest
from werkzeug.security import generate_password_hash

import app as app_modulu
import db
import ozet

BUGUN = date(2026, 12, 15)  # Salı. Bu hafta: 14–20 Aralık 2026, bu ay: Aralık 2026

TEST_KULLANICI = {"ad": "Test", "soyad": "Kullanıcı", "eposta": "test@example.com", "sifre": "test-sifresi-1"}
# Hash bir kez ve hızlı bir yöntemle üretilir; her testte scrypt hesaplamak testleri çok yavaşlatırdı.
TEST_SIFRE_HASH = generate_password_hash(TEST_KULLANICI["sifre"], method="pbkdf2:sha256:1000")
# Bu dosyalar kayıt, giriş ve ayarları test eder: boş kullanıcı tablosu ve girişsiz istemciyle başlar.
HESAP_TESTLERI = {
    "test_kayit",
    "test_giris",
    "test_ayarlar",
    "test_ayarlar_sayfasi",
    "test_hesap_sayfalari",
    "test_gizli_anahtar",
    "test_sahte_cerez",
}


def hesap_testi(request):
    return request.node.path.stem in HESAP_TESTLERI


class SabitTarih(date):
    """date.today() hep BUGUN'ü döner."""

    @classmethod
    def today(cls):
        return cls(BUGUN.year, BUGUN.month, BUGUN.day)


@pytest.fixture(autouse=True)
def sabit_bugun(monkeypatch):
    monkeypatch.setattr(app_modulu, "date", SabitTarih)
    monkeypatch.setattr(ozet, "date", SabitTarih)


@pytest.fixture
def app(tmp_path, request):
    uygulama = app_modulu.create_app()
    uygulama.config.update(TESTING=True, DATABASE=str(tmp_path / "test.sqlite"))
    with uygulama.app_context():
        db.init_db()
        if not hesap_testi(request):
            conn = db.get_db()
            conn.execute(
                "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES (?, ?, ?, ?)",
                (TEST_KULLANICI["ad"], TEST_KULLANICI["soyad"], TEST_KULLANICI["eposta"], TEST_SIFRE_HASH),
            )
            conn.commit()
    return uygulama


@pytest.fixture
def test_kullanicisi(app):
    """Test kullanıcısının id'si; hesap testlerinde (kullanıcı yok) None."""
    with app.app_context():
        satir = db.get_db().execute(
            "SELECT id FROM kullanicilar WHERE eposta = ?", (TEST_KULLANICI["eposta"],)
        ).fetchone()
    return satir["id"] if satir else None


@pytest.fixture
def client(app, request):
    """Test istemcisi. Hesap testleri dışında test kullanıcısıyla giriş yapmış olarak başlar."""
    istemci = app.test_client()
    if not hesap_testi(request):
        cevap = istemci.post("/giris", data={"eposta": TEST_KULLANICI["eposta"], "sifre": TEST_KULLANICI["sifre"]})
        assert cevap.status_code == 302, "test kullanıcısı giriş yapamadı"
        with istemci.session_transaction() as oturum:
            oturum.pop("_flashes", None)  # "Hoş geldiniz" mesajı testin açtığı ilk sayfada çıkmasın
    return istemci


@pytest.fixture
def ekle(app, test_kullanicisi):
    """Veritabanına formu kullanmadan, test kullanıcısının işlemi olarak ekler: ekle("gider", 120.5, "Market", "2026-12-14")."""

    def _ekle(tur, tutar, kategori="Market", tarih="2026-12-15", aciklama=""):
        with app.app_context():
            conn = db.get_db()
            conn.execute(
                "INSERT INTO islemler (kullanici_id, tur, tutar, kategori, aciklama, tarih) VALUES (?, ?, ?, ?, ?, ?)",
                (test_kullanicisi, tur, tutar, kategori, aciklama, tarih),
            )
            conn.commit()

    return _ekle


@pytest.fixture
def islemler(app):
    """Veritabanındaki bütün işlemler, id sırasıyla, sözlük olarak (kullanici_id hariç)."""

    def _islemler():
        with app.app_context():
            satirlar = db.get_db().execute("SELECT id, tur, tutar, kategori, aciklama, tarih FROM islemler ORDER BY id")
            return [dict(r) for r in satirlar]

    return _islemler


class Sayfa:
    """Açılmış bir sayfa. Linkleri yazısından bulup tıklar gibi takip edebilir."""

    def __init__(self, client, url):
        cevap = client.get(url)
        self.client = client
        self.url = url
        self.durum = cevap.status_code
        self.metin = cevap.text
        bulunan = re.search(r"<h2>([^<]*)</h2>", self.metin)
        self.baslik = html.unescape(bulunan.group(1)) if bulunan else None
        self.linkler = {
            html.unescape(yazi).strip(): html.unescape(adres)
            for adres, yazi in re.findall(r'<a href="([^"]*)"[^>]*>([^<]*)</a>', self.metin)
        }

    def git(self, link_yazisi):
        return Sayfa(self.client, self.linkler[link_yazisi])

    @property
    def kutular(self):
        """Özet kutuları: {"Gelir": ("gelir", "5000.00 ₺"), ...} → (renk sınıfı, yazı)."""
        return {
            etiket: (sinif or "", deger)
            for etiket, sinif, deger in re.findall(
                r'<span class="etiket">(\w+)</span>\s*<strong(?: class="(\w*)")?>([^<]*)</strong>', self.metin
            )
        }


@pytest.fixture
def ac(client):
    """ac("/ozet?donem=ay") → Sayfa"""
    return lambda url: Sayfa(client, url)
