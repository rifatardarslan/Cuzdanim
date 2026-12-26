DROP TABLE IF EXISTS islemler;

-- C6 (Cihan): kullanici_id işlemin sahibi; herkes sadece kendi işlemlerini görür. Uygulama her işlemi
-- bir kullanıcıya bağlar, sahibi olmayan (NULL) işlem kimseye görünmez.
CREATE TABLE islemler (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    kullanici_id INTEGER REFERENCES kullanicilar (id),
    tur       TEXT    NOT NULL CHECK (tur IN ('gelir', 'gider')),
    tutar     REAL    NOT NULL CHECK (tutar > 0),
    kategori  TEXT    NOT NULL,
    aciklama  TEXT,
    tarih     TEXT    NOT NULL  -- YYYY-MM-DD
);

CREATE INDEX islemler_kullanici_tarih ON islemler (kullanici_id, tarih);

DROP TABLE IF EXISTS butce;

-- C4 (Cihan): her kullanıcının her ay için en fazla bir harcama limiti (kullanıcı C6'da eklendi).
CREATE TABLE butce (
    kullanici_id INTEGER NOT NULL REFERENCES kullanicilar (id),
    ay           TEXT NOT NULL,  -- YYYY-MM
    limit_tutar  REAL NOT NULL CHECK (limit_tutar > 0),
    PRIMARY KEY (kullanici_id, ay)
);

DROP TABLE IF EXISTS kullanicilar;

-- C5 (Cihan): kayıtlı kullanıcılar. E-posta küçük harfle saklanır ve tekrar edemez.
CREATE TABLE kullanicilar (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ad          TEXT NOT NULL,
    soyad       TEXT NOT NULL,
    eposta      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    sifre_hash  TEXT NOT NULL  -- werkzeug.security ile, şifrenin kendisi saklanmaz
);
