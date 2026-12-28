"""Eski açık anahtarla (repoda yazılıydı) imzalanmış sahte oturum çerezi kabul edilmez (#24, #25).

test_gizli_anahtar.py'deki çerez testi, 1 numaralı kullanıcı olmadığı için anahtar eskiye dönse de geçiyordu:
oturum zaten "hesap yok" diye siliniyordu. Buradaki testler çerezi istek atmadan, doğrudan okur.
(Kullanıcı varken bile #29'daki şifre damgası sahte çerezi ayrıca durdurur; o yüzden anahtarı ancak böyle ölçebiliriz.)
"""

from flask import Flask, request

ESKI_ANAHTAR = "gelistirme-anahtari"


def imzali_cerez(anahtar, veri):
    """Verilen anahtarla Flask oturum çerezi imzalar (saldırganın yapabileceği gibi)."""
    sahte_uygulama = Flask(__name__)
    sahte_uygulama.secret_key = anahtar
    return sahte_uygulama.session_interface.get_signing_serializer(sahte_uygulama).dumps(veri)


def cerezdeki_oturum(app, cerez):
    """Uygulamanın bu çerezden okuyacağı oturum; istek atılmaz, veritabanına bakılmaz."""
    with app.test_request_context(headers={"Cookie": f"session={cerez}"}):
        return dict(app.session_interface.open_session(app, request))


def test_eski_anahtarla_imzali_cerez_okunmaz(app):
    oturum = cerezdeki_oturum(app, imzali_cerez(ESKI_ANAHTAR, {"kullanici_id": 1}))
    assert "kullanici_id" not in oturum


def test_uygulamanin_kendi_anahtariyla_imzali_cerez_okunur(app):
    # Yukarıdaki testin boşa geçmediğini gösterir: doğru anahtarla aynı çerez okunuyor.
    oturum = cerezdeki_oturum(app, imzali_cerez(app.config["SECRET_KEY"], {"kullanici_id": 1}))
    assert oturum == {"kullanici_id": 1}


def test_bozuk_cerez_oturum_acmaz(app):
    assert cerezdeki_oturum(app, "bozuk.cerez.degeri") == {}
