import os
from datetime import date

from flask import Flask, flash, redirect, render_template, request, url_for

import db
from ozet import bp as ozet_bp

KATEGORILER = ["Market", "Fatura", "Ulaşım", "Yemek", "Eğlence", "Maaş", "Burs", "Diğer"]


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY="gelistirme-anahtari",
        DATABASE=os.path.join(app.root_path, "cuzdan.sqlite"),
    )

    db.init_app(app)
    app.register_blueprint(ozet_bp)

    @app.route("/")
    def index():
        islemler = db.get_db().execute(
            "SELECT * FROM islemler ORDER BY tarih DESC, id DESC"
        ).fetchall()
        return render_template(
            "index.html",
            islemler=islemler,
            kategoriler=KATEGORILER,
            bugun=date.today().isoformat(),
        )

    @app.route("/ekle", methods=["POST"])
    def ekle():
        tur = request.form.get("tur")
        kategori = request.form.get("kategori", "").strip()
        aciklama = request.form.get("aciklama", "").strip()
        tarih = request.form.get("tarih") or date.today().isoformat()

        try:
            tutar = float(request.form.get("tutar", "").replace(",", "."))
        except ValueError:
            tutar = 0

        if tur not in ("gelir", "gider"):
            flash("Tür gelir ya da gider olmalı.")
        elif tutar <= 0:
            flash("Tutar sıfırdan büyük bir sayı olmalı.")
        elif not kategori:
            flash("Kategori seçin.")
        else:
            conn = db.get_db()
            conn.execute(
                "INSERT INTO islemler (tur, tutar, kategori, aciklama, tarih)"
                " VALUES (?, ?, ?, ?, ?)",
                (tur, tutar, kategori, aciklama, tarih),
            )
            conn.commit()
            flash("İşlem eklendi.")

        return redirect(url_for("index"))

    # A5 (Arda): işlem silme ve düzenleme route'ları buraya gelecek.

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
