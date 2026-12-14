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
        # Filtre: /?kategori=Market&tur=gider (boş bırakılan filtre uygulanmaz)
        secili_kategori = request.args.get("kategori", "")
        secili_tur = request.args.get("tur", "")

        kosullar, degerler = [], []
        if secili_kategori:
            kosullar.append("kategori = ?")
            degerler.append(secili_kategori)
        if secili_tur in ("gelir", "gider"):
            kosullar.append("tur = ?")
            degerler.append(secili_tur)

        sorgu = "SELECT * FROM islemler"
        if kosullar:
            sorgu += " WHERE " + " AND ".join(kosullar)
        sorgu += " ORDER BY tarih DESC, id DESC"

        islemler = db.get_db().execute(sorgu, degerler).fetchall()
        return render_template(
            "index.html",
            islemler=islemler,
            kategoriler=KATEGORILER,
            bugun=date.today().isoformat(),
            secili_kategori=secili_kategori,
            secili_tur=secili_tur,
            filtre_var=bool(kosullar),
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
