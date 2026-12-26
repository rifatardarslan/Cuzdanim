import math
import os
import secrets
from datetime import date

from flask import Flask, abort, flash, g, redirect, render_template, request, url_for

import db
from hesap import bp as hesap_bp
from ozet import bp as ozet_bp
from ozet import mevcut_bakiye

KATEGORILER = ["Market", "Fatura", "Ulaşım", "Yemek", "Eğlence", "Maaş", "Burs", "Diğer"]


def gizli_anahtar(klasor):
    """Oturum çerezlerini imzalayan anahtar. Repoda durmaz, yoksa çerezler taklit edilebilir.

    Önce SECRET_KEY ortam değişkenine bakar. Yoksa `klasor`/secret_key dosyasını okur;
    o da yoksa ilk çalıştırmada rastgele bir anahtar üretip oraya yazar. Böylece uygulama
    yeniden başlayınca anahtar değişmez, açık oturumlar kapanmaz.
    """
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]

    dosya = os.path.join(klasor, "secret_key")
    try:
        with open(dosya, encoding="utf-8") as f:
            anahtar = f.read().strip()
        if anahtar:
            return anahtar
    except FileNotFoundError:
        pass

    anahtar = secrets.token_hex(32)
    os.makedirs(klasor, exist_ok=True)
    with open(dosya, "w", encoding="utf-8") as f:
        f.write(anahtar)
    return anahtar


def formu_oku(form):
    """Formdaki işlemi okur. (veri, hata) döner; hata yoksa hata None olur."""
    veri = {
        "tur": form.get("tur"),
        "kategori": form.get("kategori", "").strip(),
        "aciklama": form.get("aciklama", "").strip(),
        "tarih": form.get("tarih") or date.today().isoformat(),
    }
    try:
        veri["tutar"] = float(form.get("tutar", "").replace(",", "."))
    except ValueError:
        veri["tutar"] = 0

    if veri["tur"] not in ("gelir", "gider"):
        return veri, "Tür gelir ya da gider olmalı."
    # "inf" ve "nan" da float() ile sayıya çevrilebiliyor, onları da reddet.
    if not math.isfinite(veri["tutar"]) or veri["tutar"] <= 0:
        return veri, "Tutar sıfırdan büyük bir sayı olmalı."
    if not veri["kategori"]:
        return veri, "Kategori seçin."
    return veri, None


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=gizli_anahtar(app.instance_path),  # instance/secret_key, .gitignore'da
        DATABASE=os.path.join(app.root_path, "cuzdan.sqlite"),
    )

    db.init_app(app)
    app.register_blueprint(ozet_bp)
    app.register_blueprint(hesap_bp)

    @app.route("/")
    def index():
        # Filtre: /?kategori=Market&tur=gider (boş bırakılan filtre uygulanmaz)
        secili_kategori = request.args.get("kategori", "")
        secili_tur = request.args.get("tur", "")

        # C6 (Cihan): herkes sadece kendi işlemlerini görür. Sayfalar giriş ister (hesap.giris_zorunlu).
        kosullar, degerler = ["kullanici_id = ?"], [g.kullanici["id"]]
        if secili_kategori:
            kosullar.append("kategori = ?")
            degerler.append(secili_kategori)
        if secili_tur in ("gelir", "gider"):
            kosullar.append("tur = ?")
            degerler.append(secili_tur)

        sorgu = "SELECT * FROM islemler WHERE " + " AND ".join(kosullar) + " ORDER BY tarih DESC, id DESC"

        islemler = db.get_db().execute(sorgu, degerler).fetchall()
        return render_template(
            "index.html",
            islemler=islemler,
            kategoriler=KATEGORILER,
            bugun=date.today().isoformat(),
            secili_kategori=secili_kategori,
            secili_tur=secili_tur,
            filtre_var=len(kosullar) > 1,  # ilk koşul kullanıcı, filtre değil
            bakiye=mevcut_bakiye(date.today()),  # filtreden bağımsız, kullanıcının bütün işlemleri
        )

    @app.route("/ekle", methods=["POST"])
    def ekle():
        veri, hata = formu_oku(request.form)
        if hata:
            flash(hata)
        else:
            conn = db.get_db()
            conn.execute(
                "INSERT INTO islemler (kullanici_id, tur, tutar, kategori, aciklama, tarih)"
                " VALUES (:kullanici_id, :tur, :tutar, :kategori, :aciklama, :tarih)",
                veri | {"kullanici_id": g.kullanici["id"]},
            )
            conn.commit()
            flash("İşlem eklendi.")

        return redirect(url_for("index"))

    def islem_getir(islem_id):
        """Kullanıcının kendi işlemi; yoksa ya da başkasınınsa 404 (başkasının işlemi var mı, belli olmasın)."""
        islem = db.get_db().execute(
            "SELECT * FROM islemler WHERE id = ? AND kullanici_id = ?", (islem_id, g.kullanici["id"])
        ).fetchone()
        if islem is None:
            abort(404)
        return islem

    @app.route("/duzenle/<int:islem_id>", methods=["GET", "POST"])
    def duzenle(islem_id):
        islem = islem_getir(islem_id)

        if request.method == "POST":
            veri, hata = formu_oku(request.form)
            if hata:
                flash(hata)
                return render_template(
                    "duzenle.html", islem=veri | {"id": islem_id}, kategoriler=KATEGORILER
                )
            conn = db.get_db()
            conn.execute(
                "UPDATE islemler SET tur = :tur, tutar = :tutar, kategori = :kategori,"
                " aciklama = :aciklama, tarih = :tarih WHERE id = :id AND kullanici_id = :kullanici_id",
                veri | {"id": islem_id, "kullanici_id": g.kullanici["id"]},
            )
            conn.commit()
            flash("İşlem güncellendi.")
            return redirect(url_for("index"))

        return render_template("duzenle.html", islem=islem, kategoriler=KATEGORILER)

    @app.route("/sil/<int:islem_id>", methods=["POST"])
    def sil(islem_id):
        islem_getir(islem_id)
        conn = db.get_db()
        conn.execute("DELETE FROM islemler WHERE id = ? AND kullanici_id = ?", (islem_id, g.kullanici["id"]))
        conn.commit()
        flash("İşlem silindi.")
        return redirect(url_for("index"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
