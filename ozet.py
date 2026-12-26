"""Haftalık / aylık özet sayfası. Bu dosya Cihan'a ait.

Yapılacaklar (GitHub Issue'larına bakın):
  C1  /ozet?donem=hafta|ay : toplam gelir, gider ve bakiye
  C2  Önceki / sonraki hafta ve ay arasında gezinme
  C3  Kategoriye göre harcama dağılımı
  C4  Aylık bütçe limiti ve aşım uyarısı

Veritabanına erişmek için:  from db import get_db
Her kullanıcı sadece kendi işlemlerini ve bütçesini görür (C6): sorgular kullanici_suzgeci() ile süzülür.
"""
import calendar
import math
from datetime import date, timedelta

from flask import Blueprint, flash, g, has_request_context, redirect, render_template, request, url_for

from db import get_db

bp = Blueprint("ozet", __name__)

# Ay adlarını sistem diline (locale) bırakmıyoruz, her bilgisayarda Türkçe çıksın.
AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
             "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def donem_araligi(donem, gun):
    """`gun`ü içeren dönemin ilk ve son gününü döner.

    hafta: Pazartesi – Pazar
    ay:    ayın 1'i – ayın son günü
    """
    if donem == "hafta":
        baslangic = gun - timedelta(days=gun.weekday())  # weekday(): Pazartesi = 0
        return baslangic, baslangic + timedelta(days=6)

    son_gun = calendar.monthrange(gun.year, gun.month)[1]
    return gun.replace(day=1), gun.replace(day=son_gun)


def gun_ay(gun):
    """2026-12-14 → "14 Aralık" """
    return f"{gun.day} {AY_ADLARI[gun.month - 1]}"


def donem_basligi(donem, baslangic, bitis):
    """Sayfada gösterilecek dönem adı.

    ay:                    "Aralık 2026"
    hafta, aynı ay:        "14–20 Aralık 2026"
    hafta, iki aya yayılan: "30 Kasım – 6 Aralık 2026"
    hafta, iki yıla yayılan: "29 Aralık 2025 – 4 Ocak 2026"
    """
    if donem == "ay":
        return f"{AY_ADLARI[baslangic.month - 1]} {baslangic.year}"
    if baslangic.year != bitis.year:
        return f"{gun_ay(baslangic)} {baslangic.year} – {gun_ay(bitis)} {bitis.year}"
    if baslangic.month != bitis.month:
        return f"{gun_ay(baslangic)} – {gun_ay(bitis)} {bitis.year}"
    return f"{baslangic.day}–{gun_ay(bitis)} {bitis.year}"


def tarih_oku(metin):
    """?tarih=YYYY-MM-DD değerini okur. Boş, hatalı ya da çok uç bir tarihse bugünü döner."""
    try:
        gun = date.fromisoformat(metin)
    except (TypeError, ValueError):  # TypeError: parametre hiç yok (None)
        return date.today()
    # 0001 ya da 9999 yılında bir gün geri/ileri gitmek tarih sınırını aşar, hata verir.
    if not 1900 <= gun.year <= 2999:
        return date.today()
    return gun


def komsu_donemler(donem, baslangic, bitis):
    """Önceki ve sonraki dönemin ilk günleri. Linklerde ?tarih= olarak kullanılır.

    ay:    Aralık 2026 → (2026-11-01, 2027-01-01)
    hafta: 14–20 Aralık 2026 → (2026-12-07, 2026-12-21)
    """
    onceki, _ = donem_araligi(donem, baslangic - timedelta(days=1))
    sonraki = bitis + timedelta(days=1)  # dönemin ertesi günü zaten sonraki dönemin ilk günü
    return onceki, sonraki


def sekme_gunu(donem, baslangic):
    """Haftalık ↔ Aylık geçişinde öbür sekmede açılacak gün, gezilen dönem kaybolmasın diye.

    hafta → ay: haftanın perşembesi. İki aya yayılan hafta, günlerinin çoğu hangi aydaysa o ayı açar.
    ay → hafta: ayın ilk perşembesi. Günlerinin çoğu o ayda olan ilk hafta açılır.
    """
    if donem == "hafta":
        return baslangic + timedelta(days=3)
    return baslangic + timedelta(days=(3 - baslangic.weekday()) % 7)  # weekday(): Perşembe = 3


def kullanici_suzgeci():
    """Sorgulara eklenecek koşul: (" AND kullanici_id = ?", (id,)).

    Sayfalar giriş yapmadan açılmadığı için istekte kullanıcı hep vardır. Yine de yoksa hiçbir satır
    gelmez (kullanici_id = NULL hiçbir satırla eşleşmez). İstek dışında (testlerde doğrudan çağrı,
    komut satırı) süzme yapılmaz.
    """
    if not has_request_context():
        return "", ()
    kullanici = g.get("kullanici")
    return " AND kullanici_id = ?", (kullanici["id"] if kullanici else None,)


def toplamlar(baslangic, bitis):
    """Dönemdeki toplam gelir, gider, bakiye ve işlem sayısı (iki tarih de dahil)."""
    kosul, degerler = kullanici_suzgeci()
    satir = get_db().execute(
        "SELECT COALESCE(SUM(CASE WHEN tur = 'gelir' THEN tutar END), 0) AS gelir,"
        "       COALESCE(SUM(CASE WHEN tur = 'gider' THEN tutar END), 0) AS gider,"
        "       COUNT(*) AS adet"
        " FROM islemler WHERE tarih BETWEEN ? AND ?" + kosul,
        (baslangic.isoformat(), bitis.isoformat(), *degerler),
    ).fetchone()
    # Kuruşa yuvarla: 0.1 + 0.2 gibi toplamlar 0.30000000000000004 çıkmasın.
    gelir = round(satir["gelir"], 2)
    gider = round(satir["gider"], 2)
    return {
        "gelir": gelir,
        "gider": gider,
        "bakiye": round(gelir - gider, 2),
        "adet": satir["adet"],
    }


def mevcut_bakiye(bugun):
    """Ana sayfadaki "Mevcut bakiye": bugüne kadarki (bugün dahil) bütün gelirler eksi giderler.

    İleri tarihli işlemler (ör. gelecek ayın kirası) henüz gerçekleşmediği için bakiyeye katılmaz,
    sadece sayıları döner: {"tutar": 1250.5, "ileri_tarihli": 2}
    """
    gecmis = toplamlar(date.min, bugun)
    ileri = toplamlar(bugun + timedelta(days=1), date.max)
    return {"tutar": gecmis["bakiye"], "ileri_tarihli": ileri["adet"]}


def kategori_dagilimi(baslangic, bitis):
    """Dönemdeki giderlerin kategorilere dağılımı, en çok harcanan kategori önce.

    [{"kategori": "Market", "toplam": 1240.75, "yuzde": 61.8}, ...]
    Dönemde gider yoksa boş liste.
    """
    kosul, degerler = kullanici_suzgeci()
    satirlar = get_db().execute(
        "SELECT kategori, SUM(tutar) AS toplam FROM islemler"
        " WHERE tur = 'gider' AND tarih BETWEEN ? AND ?" + kosul
        + " GROUP BY kategori ORDER BY toplam DESC, kategori",
        (baslangic.isoformat(), bitis.isoformat(), *degerler),
    ).fetchall()
    toplam_gider = sum(s["toplam"] for s in satirlar)  # satır yoksa 0, ama o zaman bölme de yok
    return [
        {
            "kategori": s["kategori"],
            "toplam": round(s["toplam"], 2),
            "yuzde": s["toplam"] / toplam_gider * 100,
        }
        for s in satirlar
    ]


YAKLASMA_YUZDESI = 80  # limitin bu yüzdesi harcanınca "limite yaklaşıyorsun" uyarısı


def ay_anahtari(gun):
    """2026-12-15 → "2026-12" (butce tablosundaki ay)"""
    return f"{gun.year:04d}-{gun.month:02d}"


def ay_oku(metin):
    """Formdaki "YYYY-MM" değerini ayın ilk günü olarak okur; hatalıysa None."""
    try:
        gun = date.fromisoformat(f"{metin}-01")
    except (TypeError, ValueError):
        return None
    if not 1900 <= gun.year <= 2999:
        return None
    return gun


def butce_durumu(gun):
    """`gun`ün ayının bütçe durumu. O ay için limit girilmemişse None.

    {"limit": 5000, "harcanan": 4200, "kalan": 800, "yuzde": 84.0, "asildi": False, "yaklasti": True}
    """
    kosul, degerler = kullanici_suzgeci()
    satir = get_db().execute(
        "SELECT limit_tutar FROM butce WHERE ay = ?" + kosul, (ay_anahtari(gun), *degerler)
    ).fetchone()
    if satir is None:
        return None

    limit = satir["limit_tutar"]
    harcanan = toplamlar(*donem_araligi("ay", gun))["gider"]
    yuzde = harcanan / limit * 100
    asildi = harcanan > limit  # limite tam eşit harcama aşım sayılmaz
    return {
        "limit": limit,
        "harcanan": harcanan,
        "kalan": round(limit - harcanan, 2),
        "yuzde": yuzde,
        "asildi": asildi,
        "yaklasti": not asildi and yuzde >= YAKLASMA_YUZDESI,
    }


@bp.route("/ozet/butce", methods=["POST"])
def butce_kaydet():
    """Bir ayın harcama limitini kaydeder; o ay için limit varsa günceller."""
    ay = ay_oku(request.form.get("ay"))
    if ay is None:
        flash("Ay geçersiz.")
        return redirect(url_for("ozet.ozet", donem="ay"))

    try:
        limit = round(float(request.form.get("limit", "").replace(",", ".")), 2)
    except ValueError:
        limit = 0
    # "inf" / "nan" da float() ile sayıya çevrilebiliyor, onları da reddet (app.py'deki gibi).
    if not math.isfinite(limit) or limit <= 0:
        flash("Limit sıfırdan büyük bir sayı olmalı.")
    else:
        conn = get_db()
        conn.execute(
            "INSERT INTO butce (kullanici_id, ay, limit_tutar) VALUES (?, ?, ?)"
            " ON CONFLICT (kullanici_id, ay) DO UPDATE SET limit_tutar = excluded.limit_tutar",
            (g.kullanici["id"], ay_anahtari(ay), limit),
        )
        conn.commit()
        flash("Bütçe limiti kaydedildi.")

    return redirect(url_for("ozet.ozet", donem="ay", tarih=ay.isoformat()))


@bp.route("/ozet")
def ozet():
    donem = request.args.get("donem", "ay")  # "hafta" ya da "ay"
    if donem not in ("hafta", "ay"):
        donem = "ay"

    gun = tarih_oku(request.args.get("tarih"))  # ör. /ozet?donem=ay&tarih=2026-11-01
    baslangic, bitis = donem_araligi(donem, gun)
    onceki, sonraki = komsu_donemler(donem, baslangic, bitis)
    bugun_icinde = baslangic <= date.today() <= bitis
    # Bütçe aylık: haftalık görünümde haftanın çoğunun düştüğü ayın bütçesine bakılır.
    butce_ayi = baslangic if donem == "ay" else sekme_gunu("hafta", baslangic)
    return render_template(
        "ozet.html",
        donem=donem,
        baslik=donem_basligi(donem, baslangic, bitis),
        toplam=toplamlar(baslangic, bitis),
        dagilim=kategori_dagilimi(baslangic, bitis),
        onceki=onceki.isoformat(),
        sonraki=sonraki.isoformat(),
        bugun_icinde=bugun_icinde,
        # Bugünün dönemindeysek tarih gerekmez: öbür sekme de bugünü açar.
        sekme_tarihi=None if bugun_icinde else sekme_gunu(donem, baslangic).isoformat(),
        butce=butce_durumu(butce_ayi),
        butce_ay=ay_anahtari(butce_ayi),
        butce_ay_basligi=donem_basligi("ay", butce_ayi, butce_ayi),
        butce_ay_tarihi=butce_ayi.replace(day=1).isoformat(),
    )
