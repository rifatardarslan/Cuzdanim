"""Bütün testlerin ortak hazırlıkları.

- Her test kendi boş, geçici veritabanıyla çalışır; gerçek cuzdan.sqlite'a dokunulmaz.
- "Bugün" her zaman 15 Aralık 2026 Salı kabul edilir, testler hangi gün çalışırsa çalışsın aynı sonucu verir.
"""
import html
import re
from datetime import date

import pytest

import app as app_modulu
import db
import ozet

BUGUN = date(2026, 12, 15)  # Salı. Bu hafta: 14–20 Aralık 2026, bu ay: Aralık 2026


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
def app(tmp_path):
    uygulama = app_modulu.create_app()
    uygulama.config.update(TESTING=True, DATABASE=str(tmp_path / "test.sqlite"))
    with uygulama.app_context():
        db.init_db()
    return uygulama


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def ekle(app):
    """Veritabanına formu kullanmadan işlem ekler: ekle("gider", 120.5, "Market", "2026-12-14")."""

    def _ekle(tur, tutar, kategori="Market", tarih="2026-12-15", aciklama=""):
        with app.app_context():
            conn = db.get_db()
            conn.execute(
                "INSERT INTO islemler (tur, tutar, kategori, aciklama, tarih) VALUES (?, ?, ?, ?, ?)",
                (tur, tutar, kategori, aciklama, tarih),
            )
            conn.commit()

    return _ekle


@pytest.fixture
def islemler(app):
    """Veritabanındaki bütün işlemler, id sırasıyla, sözlük olarak."""

    def _islemler():
        with app.app_context():
            return [dict(r) for r in db.get_db().execute("SELECT * FROM islemler ORDER BY id")]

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
