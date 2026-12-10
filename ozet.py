"""Haftalık / aylık özet sayfası. Bu dosya Cihan'a ait.

Yapılacaklar (GitHub Issue'larına bakın):
  C1  /ozet?donem=hafta|ay : toplam gelir, gider ve bakiye
  C2  Önceki / sonraki hafta ve ay arasında gezinme
  C3  Kategoriye göre harcama dağılımı
  C4  Aylık bütçe limiti ve aşım uyarısı

Veritabanına erişmek için:  from db import get_db
"""
from flask import Blueprint, render_template, request

bp = Blueprint("ozet", __name__)


@bp.route("/ozet")
def ozet():
    donem = request.args.get("donem", "ay")  # "hafta" ya da "ay"
    # TODO (C1): seçilen döneme ait işlemleri çekip toplamları hesapla.
    return render_template("ozet.html", donem=donem)
