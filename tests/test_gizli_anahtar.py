"""Oturum çerezlerini imzalayan SECRET_KEY repoda durmaz (app.gizli_anahtar)."""
import re

import pytest
from flask import Flask, session

from app import gizli_anahtar

ESKI_ANAHTAR = "gelistirme-anahtari"  # eskiden app.py'de açıkça yazılıydı, repo public


@pytest.fixture(autouse=True)
def ortam_degiskeni_yok(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)


def test_ilk_calistirmada_rastgele_anahtar_uretip_dosyaya_yazar(tmp_path):
    klasor = tmp_path / "instance"
    anahtar = gizli_anahtar(klasor)
    assert re.fullmatch(r"[0-9a-f]{64}", anahtar)
    assert (klasor / "secret_key").read_text(encoding="utf-8") == anahtar


def test_sonraki_calistirmalarda_ayni_anahtari_kullanir(tmp_path):
    assert gizli_anahtar(tmp_path) == gizli_anahtar(tmp_path)


def test_dosyadaki_anahtari_okur(tmp_path):
    (tmp_path / "secret_key").write_text("dosyadaki-anahtar\n", encoding="utf-8")
    assert gizli_anahtar(tmp_path) == "dosyadaki-anahtar"


def test_bos_dosya_varsa_yeni_anahtar_uretir(tmp_path):
    (tmp_path / "secret_key").write_text("", encoding="utf-8")
    anahtar = gizli_anahtar(tmp_path)
    assert len(anahtar) == 64
    assert (tmp_path / "secret_key").read_text(encoding="utf-8") == anahtar


def test_her_kurulum_kendi_anahtarini_uretir(tmp_path):
    assert gizli_anahtar(tmp_path / "bir") != gizli_anahtar(tmp_path / "iki")


def test_ortam_degiskeni_dosyadan_once_gelir(tmp_path, monkeypatch):
    (tmp_path / "secret_key").write_text("dosyadaki-anahtar", encoding="utf-8")
    monkeypatch.setenv("SECRET_KEY", "sunucudaki-anahtar")
    assert gizli_anahtar(tmp_path) == "sunucudaki-anahtar"


def test_bos_ortam_degiskeni_sayilmaz(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "")
    assert len(gizli_anahtar(tmp_path)) == 64


def test_uygulama_eski_acik_anahtari_kullanmaz(app):
    assert app.config["SECRET_KEY"]
    assert app.config["SECRET_KEY"] != ESKI_ANAHTAR


def test_eski_anahtarla_imzalanmis_sahte_oturum_kabul_edilmez(app, client):
    # Saldırgan repodaki eski anahtarla "1 numaralı kullanıcıyım" diyen bir çerez imzalar.
    sahte_uygulama = Flask(__name__)
    sahte_uygulama.secret_key = ESKI_ANAHTAR
    imzalayici = sahte_uygulama.session_interface.get_signing_serializer(sahte_uygulama)
    client.set_cookie("session", imzalayici.dumps({"kullanici_id": 1}))

    with client:
        client.get("/")
        assert "kullanici_id" not in session
