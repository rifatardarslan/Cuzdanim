DROP TABLE IF EXISTS islemler;

CREATE TABLE islemler (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    tur       TEXT    NOT NULL CHECK (tur IN ('gelir', 'gider')),
    tutar     REAL    NOT NULL CHECK (tutar > 0),
    kategori  TEXT    NOT NULL,
    aciklama  TEXT,
    tarih     TEXT    NOT NULL  -- YYYY-MM-DD
);

-- C4 (Cihan): aylık bütçe limiti için 'butce' tablosu buraya eklenecek.
