DROP TABLE IF EXISTS islemler;

CREATE TABLE islemler (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    tur       TEXT    NOT NULL CHECK (tur IN ('gelir', 'gider')),
    tutar     REAL    NOT NULL CHECK (tutar > 0),
    kategori  TEXT    NOT NULL,
    aciklama  TEXT,
    tarih     TEXT    NOT NULL  -- YYYY-MM-DD
);

DROP TABLE IF EXISTS butce;

-- C4 (Cihan): her ay için en fazla bir harcama limiti.
CREATE TABLE butce (
    ay           TEXT PRIMARY KEY,  -- YYYY-MM
    limit_tutar  REAL NOT NULL CHECK (limit_tutar > 0)
);
