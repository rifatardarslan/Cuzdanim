"""Kullanıcı hesapları: kayıt, giriş, ayarlar. Bu dosya Cihan'a ait.

Yapılacaklar (README "İş bölümü", 2. aşama):
  C5  /kayit          : yeni hesap, kayıttan sonra otomatik giriş
  C6  /giris, /cikis  : oturum, giriş yapmadan sayfaların açılmaması
  C7  /ayarlar        : ad, soyad, e-posta ve şifre değiştirme

Şablonlar (kayit.html, giris.html, ayarlar.html) Arda'ya ait. Şablonlarda giriş yapan
kullanıcı g.kullanici'dır ({"id", "ad", "soyad", "eposta"}); giriş yoksa None.

Oturumda kullanici_id ile birlikte şifreden türetilen bir damga durur. Şifre değişince
damga tutmaz, o hesapla başka cihazlarda açık kalmış oturumlar kapanır.

Giriş, kayıt ve çıkış dışındaki her sayfa giriş ister (giris_zorunlu). Girişten sonra
kullanıcı istediği sayfaya döner: /giris?next=/ozet.
"""
import hashlib
import hmac
import re
import sqlite3
from urllib.parse import urlsplit

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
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
EPOSTA_KAYITLI = "Bu e-posta adresiyle açılmış bir hesap var."


def sifre_damgasi(sifre_hash):
    """Oturuma yazılan damga: şifre hash'inin gizli anahtarla HMAC'i.

    Oturum çerezi imzalı ama şifreli değil, içi okunabilir; bu yüzden hash'in kendisi konmaz.
    """
    anahtar = current_app.secret_key
    if isinstance(anahtar, str):
        anahtar = anahtar.encode()
    return hmac.new(anahtar, sifre_hash.encode(), hashlib.sha256).hexdigest()


@bp.before_app_request
def kullaniciyi_yukle():
    """Her istekten önce oturumdaki kullanıcıyı g.kullanici'ya koyar; giriş yoksa None."""
    g.kullanici = None
    kullanici_id = session.get("kullanici_id")
    if kullanici_id is None:
        return
    satir = get_db().execute(
        "SELECT id, ad, soyad, eposta, sifre_hash FROM kullanicilar WHERE id = ?", (kullanici_id,)
    ).fetchone()
    damga = session.get("sifre_damgasi")
    gecerli = (
        satir is not None
        and isinstance(damga, str)
        and hmac.compare_digest(damga, sifre_damgasi(satir["sifre_hash"]))
    )
    if not gecerli:
        session.clear()  # hesap artık yok (ör. init-db sonrası) ya da şifre başka bir yerden değiştirildi
        return
    g.kullanici = {"id": satir["id"], "ad": satir["ad"], "soyad": satir["soyad"], "eposta": satir["eposta"]}


# Giriş yapmadan açılabilen sayfalar. Geri kalan her sayfa girişe yönlenir.
GIRISSIZ_ACIK = {"hesap.giris", "hesap.kayit", "hesap.cikis", "static"}


@bp.before_app_request
def giris_zorunlu():
    """Giriş yapılmamışsa sayfayı açmaz, giriş sayfasına yönlendirir (kullaniciyi_yukle'den sonra çalışır)."""
    # endpoint None: adres yok (404) ya da yöntem yanlış (405); Flask kendi hatasını versin.
    if g.kullanici is not None or request.endpoint is None or request.endpoint in GIRISSIZ_ACIK:
        return None
    if request.endpoint != "index":  # siteyi ilk açan birine uyarı göstermeye gerek yok
        flash("Bu sayfa için giriş yapın.")
    adres = request.full_path.rstrip("?")
    if request.method == "GET" and adres != "/":
        # Girişten sonra bu sayfaya dönülür. Form gönderimi (POST) tekrarlanamaz, onlarda dönülmez.
        return redirect(url_for("hesap.giris", next=adres))
    return redirect(url_for("hesap.giris"))


def guvenli_adres(adres):
    """?next= ile gelen adres bu sitenin içindeki bir yolsa onu, değilse None döner.

    "//site.com", "https://site.com" ya da "/\\site.com" gibi adresler kullanıcıyı başka bir siteye
    götürebilir (tarayıcılar \\ ve sekme gibi karakterleri farklı yorumluyor); bunlar kabul edilmez.
    """
    if not adres or not adres.startswith("/") or adres.startswith("//") or "\\" in adres:
        return None
    if any(ord(karakter) <= 32 or ord(karakter) == 127 for karakter in adres):  # boşluk ve kontrol karakterleri
        return None
    parcalar = urlsplit(adres)
    if parcalar.scheme or parcalar.netloc:
        return None
    return adres


def girdikten_sonra():
    """Girişten sonra gidilecek adres: güvenliyse ?next=, değilse ana sayfa."""
    return guvenli_adres(request.args.get("next")) or url_for("index")


def eposta_duzelt(metin):
    """E-postalar küçük harfle ve boşluksuz saklanır: " Ayse@Example.com " → "ayse@example.com" """
    return metin.strip().lower()


def tek_bosluk(metin):
    """Baştaki, sondaki ve aradaki fazla boşlukları atar: "  Ayşe   Nur " → "Ayşe Nur" """
    return " ".join(metin.split())


def bilgileri_oku(form):
    """Ad, soyad ve e-postayı okur (kayıt ve ayarlar formu). (veri, hata) döner; hata yoksa hata None olur.

    Hatalı formu yeniden doldurmak için veri olduğu gibi kullanılabilir.
    """
    veri = {
        "ad": tek_bosluk(form.get("ad", "")),
        "soyad": tek_bosluk(form.get("soyad", "")),
        "eposta": eposta_duzelt(form.get("eposta", "")),
    }
    if not veri["ad"]:
        return veri, "Adınızı yazın."
    if not veri["soyad"]:
        return veri, "Soyadınızı yazın."
    if len(veri["ad"]) > EN_UZUN_AD or len(veri["soyad"]) > EN_UZUN_AD:
        return veri, f"Ad ve soyad en fazla {EN_UZUN_AD} karakter olabilir."
    if len(veri["eposta"]) > EN_UZUN_EPOSTA or not EPOSTA_KALIBI.fullmatch(veri["eposta"]):
        return veri, "Geçerli bir e-posta adresi yazın."
    return veri, None


def kayit_formunu_oku(form):
    """Kayıt formunu okur. (veri, sifre, hata) döner; hata yoksa hata None olur.

    veri şifreleri içermez, hatalı formu yeniden doldurmak için olduğu gibi kullanılabilir.
    """
    veri, hata = bilgileri_oku(form)
    sifre = form.get("sifre", "")
    if hata:
        return veri, sifre, hata
    if len(sifre) < EN_KISA_SIFRE:
        return veri, sifre, f"Şifre en az {EN_KISA_SIFRE} karakter olmalı."
    if sifre != form.get("sifre_tekrar", ""):
        return veri, sifre, "Şifreler aynı değil."
    return veri, sifre, None


def oturum_ac(kullanici_id, sifre_hash):
    """Kullanıcıyı giriş yapmış sayar. Eski oturumda kalan bilgiler silinir."""
    session.clear()
    session["kullanici_id"] = kullanici_id
    session["sifre_damgasi"] = sifre_damgasi(sifre_hash)


@bp.route("/kayit", methods=["GET", "POST"])
def kayit():
    if g.kullanici is not None:
        return redirect(url_for("index"))

    if request.method == "GET":
        return render_template("kayit.html", form={})

    veri, sifre, hata = kayit_formunu_oku(request.form)
    if hata is None:
        conn = get_db()
        sifre_hash = generate_password_hash(sifre)
        try:
            imlec = conn.execute(
                "INSERT INTO kullanicilar (ad, soyad, eposta, sifre_hash) VALUES (?, ?, ?, ?)",
                (veri["ad"], veri["soyad"], veri["eposta"], sifre_hash),
            )
            conn.commit()
        except sqlite3.IntegrityError:  # eposta UNIQUE: bu adresle açılmış bir hesap var
            hata = EPOSTA_KAYITLI
        else:
            oturum_ac(imlec.lastrowid, sifre_hash)
            flash(f"Hesabınız oluşturuldu. Hoş geldiniz, {veri['ad']}.")
            return redirect(url_for("index"))

    flash(hata)
    return render_template("kayit.html", form=veri), 400


@bp.route("/giris", methods=["GET", "POST"])
def giris():
    if g.kullanici is not None:
        return redirect(girdikten_sonra())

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
            oturum_ac(kullanici["id"], kullanici["sifre_hash"])
            flash(f"Hoş geldiniz, {kullanici['ad']}.")
            return redirect(girdikten_sonra())
        # Hangisinin yanlış olduğunu söylemiyoruz: kayıtlı adresler bu sayfadan öğrenilemesin.
        hata = "E-posta ya da şifre hatalı."

    flash(hata)
    return render_template("giris.html", form={"eposta": eposta}), 400


@bp.route("/cikis", methods=["POST"])
def cikis():
    session.clear()
    flash("Çıkış yaptınız.")
    return redirect(url_for("hesap.giris"))


def ayarlar_sayfasi(form=None, durum=200):
    """Ayarlar sayfası. form verilmezse "Bilgilerim" formu kullanıcının şimdiki bilgileriyle dolar."""
    if form is None:
        form = {alan: g.kullanici[alan] for alan in ("ad", "soyad", "eposta")}
    return render_template("ayarlar.html", form=form), durum


@bp.route("/ayarlar")
def ayarlar():
    return ayarlar_sayfasi()


@bp.route("/ayarlar/bilgiler", methods=["POST"])
def bilgileri_guncelle():
    veri, hata = bilgileri_oku(request.form)
    if hata is None:
        conn = get_db()
        try:
            conn.execute(
                "UPDATE kullanicilar SET ad = ?, soyad = ?, eposta = ? WHERE id = ?",
                (veri["ad"], veri["soyad"], veri["eposta"], g.kullanici["id"]),
            )
            conn.commit()
        except sqlite3.IntegrityError:  # yeni e-posta başka bir hesapta kayıtlı
            hata = EPOSTA_KAYITLI
        else:
            flash("Bilgileriniz güncellendi.")
            return redirect(url_for("hesap.ayarlar"))

    flash(hata)
    return ayarlar_sayfasi(form=veri, durum=400)


def sifre_degisikligi_hatasi(sifre_hash, form):
    """Şifre değiştirme formundaki ilk hata; hata yoksa None."""
    mevcut = form.get("mevcut_sifre", "")
    yeni = form.get("yeni_sifre", "")
    if not mevcut:
        return "Mevcut şifrenizi yazın."
    if not check_password_hash(sifre_hash, mevcut):
        return "Mevcut şifreniz hatalı."
    if len(yeni) < EN_KISA_SIFRE:
        return f"Yeni şifre en az {EN_KISA_SIFRE} karakter olmalı."
    if yeni != form.get("yeni_sifre_tekrar", ""):
        return "Yeni şifreler aynı değil."
    if yeni == mevcut:
        return "Yeni şifre eskisiyle aynı olamaz."
    return None


@bp.route("/ayarlar/sifre", methods=["POST"])
def sifre_degistir():
    conn = get_db()
    [sifre_hash] = conn.execute("SELECT sifre_hash FROM kullanicilar WHERE id = ?", (g.kullanici["id"],)).fetchone()
    hata = sifre_degisikligi_hatasi(sifre_hash, request.form)
    if hata is not None:
        flash(hata)
        return ayarlar_sayfasi(durum=400)  # şifreler forma geri yazılmaz

    yeni_hash = generate_password_hash(request.form["yeni_sifre"])
    conn.execute("UPDATE kullanicilar SET sifre_hash = ? WHERE id = ?", (yeni_hash, g.kullanici["id"]))
    conn.commit()
    # Damga yeni şifreye göre yenilenir: bu oturum açık kalır, başka yerlerde açık oturumlar kapanır.
    session["sifre_damgasi"] = sifre_damgasi(yeni_hash)
    flash("Şifreniz değiştirildi.")
    return redirect(url_for("hesap.ayarlar"))
