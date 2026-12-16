"""db.py ve schema.sql: bağlantı, init-db komutu ve tablo kuralları."""
import sqlite3

import pytest

import db


def tablolar(app):
    with app.app_context():
        return {r["name"] for r in db.get_db().execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def init_db_calistir(app):
    """`flask --app app init-db` gibi çalıştırır (gerçek flask komutu da uygulama bağlamını açar)."""
    with app.app_context():
        return app.test_cli_runner().invoke(args=["init-db"])


def test_init_db_komutu_calisir(app):
    sonuc = init_db_calistir(app)
    assert sonuc.exit_code == 0, sonuc.output
    assert "Veritabanı hazır." in sonuc.output
    assert "islemler" in tablolar(app)


def test_init_db_eski_verileri_siler(app, ekle, islemler):
    ekle("gider", 10)
    assert init_db_calistir(app).exit_code == 0
    assert islemler() == []


def test_istek_boyunca_tek_baglanti_kullanilir(app):
    with app.app_context():
        assert db.get_db() is db.get_db()


def test_baglanti_istek_bitince_kapanir(app):
    with app.app_context():
        baglanti = db.get_db()
    with pytest.raises(sqlite3.ProgrammingError):
        baglanti.execute("SELECT 1")


def test_satirlar_sutun_adiyla_okunur(app, ekle):
    ekle("gider", 10, "Market")
    with app.app_context():
        satir = db.get_db().execute("SELECT * FROM islemler").fetchone()
    assert (satir["tur"], satir["tutar"], satir["kategori"]) == ("gider", 10, "Market")


@pytest.mark.parametrize(
    "tur, tutar, kategori, tarih",
    [
        ("transfer", 10, "Market", "2026-12-15"),  # tür sadece gelir / gider
        ("gider", 0, "Market", "2026-12-15"),  # tutar sıfırdan büyük olmalı
        ("gider", -5, "Market", "2026-12-15"),
        ("gider", None, "Market", "2026-12-15"),  # boş bırakılamaz alanlar
        ("gider", 10, None, "2026-12-15"),
        ("gider", 10, "Market", None),
        (None, 10, "Market", "2026-12-15"),
    ],
)
def test_tablo_hatali_veriyi_kabul_etmez(app, tur, tutar, kategori, tarih):
    with app.app_context(), pytest.raises(sqlite3.IntegrityError):
        db.get_db().execute(
            "INSERT INTO islemler (tur, tutar, kategori, tarih) VALUES (?, ?, ?, ?)",
            (tur, tutar, kategori, tarih),
        )


def test_aciklama_bos_birakilabilir(app, islemler):
    with app.app_context():
        conn = db.get_db()
        conn.execute("INSERT INTO islemler (tur, tutar, kategori, tarih) VALUES ('gider', 5, 'Market', '2026-12-15')")
        conn.commit()
    assert islemler()[0]["aciklama"] is None
