"""Kullanıcı hesapları: kayıt, giriş, ayarlar. Bu dosya Cihan'a ait.

Yapılacaklar (README "İş bölümü", 2. aşama):
  C5  /kayit          : yeni hesap, kayıttan sonra otomatik giriş
  C6  /giris, /cikis  : oturum, giriş yapmadan sayfaların açılmaması
  C7  /ayarlar        : ad, soyad, e-posta ve şifre değiştirme

Şablonlar (kayit.html, giris.html, ayarlar.html) Arda'ya ait. Şablonlarda giriş yapan
kullanıcı g.kullanici'dır ({"id", "ad", "soyad", "eposta"}); giriş yoksa None.
"""
import re
import sqlite3

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db

bp = Blueprint("hesap", __name__)

EN_KISA_SIFRE = 8
EN_UZUN_AD = 50  # ad ve soyad için ayrı ayrı
EN_UZUN_EPOSTA = 254
# Kaba bir kontrol: boşluksuz, tek @, @'den sonra en az bir nokta. Adresin gerçekten var olduğunu
# ancak oraya e-posta göndererek anlayabiliriz; burada sadece yazım hatalarını yakalıyoruz.
EPOSTA_KALIBI = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
# Girişte e-posta bulunamazsa şifre bununla karşılaştırılır. Böylece cevabın süresinden
# adresin kayıtlı olup olmadığı anlaşılmaz (hash hesaplamak zaman alıyor).
SAHTE_HASH = generate_password_hash("kayitli-olmayan-hesap")


@bp.before_app_request
def kullaniciyi_yukle():
    """Her istekten önce oturumdaki kullanıcıyı g.kullanici'ya koyar; giriş yoksa None."""
    g.kullanici = None
    kullanici_id = session.get("kullanici_id")
    if kullanici_id is None:
        return
    satir = get_db().execute(
        "SELECT id, ad, soyad, eposta FROM kullanicilar WHERE id = ?", (kullanici_id,)
    ).fetchone()
    if satir is None:
        session.clear()  # hesap artık yok (ör. init-db sonrası)
    else:
        g.kullanici = dict(satir)


def eposta_duzelt(metin):
    """E-postalar küçük harfle ve boşluksuz saklanır: " Ayse@Example.com " → "ayse@example.com" """
    return metin.strip().lower()


def tek_bosluk(metin):
    """Baştaki, sondaki ve aradaki fazla boşlukları atar: "  Ayşe   Nur " → "Ayşe Nur" """
    return " ".join(metin.split())


def kayit_formunu_oku(form):
    """Kayıt formunu okur. (veri, sifre, hata) döner; hata yoksa hata None olur.

    veri şifreleri içermez, hatalı formu yeniden doldurmak için olduğu gibi kullanılabilir.
    """
    veri = {
        "ad": tek_bosluk(form.get("ad", "")),
        "soyad": tek_bosluk(form.get("soyad", "")),
        "eposta": eposta_duzelt(form.get("eposta", "")),
    }
    sifre = form.get("sifre", "")

    if not veri["ad"]:
        return veri, sifre, "Adınızı yazın."
    if not veri["soyad"]:
        return veri, sifre, "Soyadınızı yazın."
    if len(veri["ad"]) > EN_UZUN_AD or len(veri["soyad"]) > EN_UZUN_AD:
        return veri, sifre, f"Ad ve soyad en fazla {EN_UZUN_AD} karakter olabilir."
    if len(veri["eposta"]) > EN_UZUN_EPOSTA or not EPOSTA_KALIBI.fullmatch(veri["eposta"]):
        return veri, sifre, "Geçerli bir e-posta adresi yazın."
    if len(sifre) < EN_KISA_SIFRE:
        return veri, sifre, f"Şifre en az {EN_KISA_SIFRE} karakter olmalı."
    if sifre != form.get("sifre_tekrar", ""):
        return veri, sifre, "Şifreler aynı değil."
    return veri, sifre, None


def oturum_ac(kullanici_id):
    """Kullanıcıyı giriş yapmış sayar. Eski oturumda kalan bilgiler silinir."""
    session.clear()
    session["kullanici_id"] = kullanici_id


@bp.route("/kayit", methods=["GET", "POST"])
def kayit():
    if g.kullanici is not None:
        return redirect(url_for("index"))

    if request.method == "GET":
        return render_template("kayit.html", form={})

    veri, sifre, hata = kayit_formunu_oku(request.form)
    if hata is None:
        conn = get_db()
        try:
            imlec = conn.execute(
                "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES (?, ?, ?, ?)",
                (veri["ad"], veri["soyad"], veri["eposta"], generate_password_hash(sifre)),
            )
            conn.commit()
        except sqlite3.IntegrityError:  # eposta UNIQUE: bu adresle açılmış bir hesap var
            hata = "Bu e-posta adresiyle açılmış bir hesap var."
        else:
            oturum_ac(imlec.lastrowid)
            flash(f"Hesabınız oluşturuldu. Hoş geldiniz, {veri['ad']}.")
            return redirect(url_for("index"))

    flash(hata)
    return render_template("kayit.html", form=veri), 400


@bp.route("/giris", methods=["GET", "POST"])
def giris():
    if g.kullanici is not None:
        return redirect(url_for("index"))

    if request.method == "GET":
        return render_template("giris.html", form={})

    eposta = eposta_duzelt(request.form.get("eposta", ""))
    sifre = request.form.get("sifre", "")
    if not eposta or not sifre:
        hata = "E-posta ve şifrenizi yazın."
    else:
        kullanici = get_db().execute(
            "SELECT id, ad, sifre_hash FROM kullanicilar WHERE eposta = ?", (eposta,)
        ).fetchone()
        sifre_dogru = check_password_hash(kullanici["sifre_hash"] if kullanici else SAHTE_HASH, sifre)
        if kullanici is not None and sifre_dogru:
            oturum_ac(kullanici["id"])
            flash(f"Hoş geldiniz, {kullanici['ad']}.")
            return redirect(url_for("index"))
        # Hangisinin yanlış olduğunu söylemiyoruz: kayıtlı adresler bu sayfadan öğrenilemesin.
        hata = "E-posta ya da şifre hatalı."

    flash(hata)
    return render_template("giris.html", form={"eposta": eposta}), 400


@bp.route("/cikis", methods=["POST"])
def cikis():
    session.clear()
    flash("Çıkış yaptınız.")
    return redirect(url_for("hesap.giris"))
