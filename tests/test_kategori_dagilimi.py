"""C3: kategoriye göre harcama dağılımı (ozet.py). Bugün: 15 Aralık 2026 Salı."""
import html
import re
from datetime import date

import pytest

from ozet import donem_araligi, kategori_dagilimi

D = date.fromisoformat


@pytest.fixture
def kasim(ekle):
    ekle("gider", 600, "Market", "2026-11-01")  # ayın ilk günü
    ekle("gider", 400, "Market", "2026-11-30")  # ayın son günü
    ekle("gider", 500, "Fatura", "2026-11-10")
    ekle("gider", 250, "Ulaşım", "2026-11-12")
    ekle("gider", 250, "Eğlence", "2026-11-12")  # Ulaşım ile eşit
    ekle("gelir", 9000, "Maaş", "2026-11-05")  # gelir sayılmaz
    ekle("gider", 777, "Market", "2026-10-31")  # önceki ay
    ekle("gider", 888, "Fatura", "2026-12-01")  # sonraki ay


def dagilim(app, donem, gun):
    with app.app_context():
        return kategori_dagilimi(*donem_araligi(donem, D(gun)))


def tablo(sayfa):
    """Dağılım tablosunun satırları: (kategori, tutar, çubuk genişliği, yüzde yazısı)."""
    if "Kategoriye göre harcama" not in sayfa.metin:
        return None
    bolum = sayfa.metin.split("Kategoriye göre harcama")[1]
    return [
        (html.unescape(kategori), tutar, genislik, yuzde)
        for kategori, tutar, genislik, yuzde in re.findall(
            r'<tr>\s*<td>([^<]*)</td>\s*<td class="sag">([^<]*)</td>\s*<td>.*?width: ([\d.]+)%.*?<span>([^<]*)</span>',
            bolum,
            re.S,
        )
    ]


# --- Hesap


def test_bos_donem_bos_liste(app):
    assert dagilim(app, "ay", "2026-11-15") == []


def test_kategoriler_en_cok_harcanandan_aza(app, kasim):
    sonuc = dagilim(app, "ay", "2026-11-15")
    # eşit tutarlarda kategori adına göre
    assert [k["kategori"] for k in sonuc] == ["Market", "Fatura", "Eğlence", "Ulaşım"]


def test_sadece_donemin_giderleri_sayilir(app, kasim):
    sonuc = dagilim(app, "ay", "2026-11-15")
    assert [k["toplam"] for k in sonuc] == [1000, 500, 250, 250]


def test_yuzdeler(app, kasim):
    sonuc = dagilim(app, "ay", "2026-11-15")
    assert [round(k["yuzde"], 1) for k in sonuc] == [50.0, 25.0, 12.5, 12.5]
    assert sum(k["yuzde"] for k in sonuc) == pytest.approx(100)


def test_haftalik_dagilim(app, kasim):
    sonuc = dagilim(app, "hafta", "2026-11-12")  # 9–15 Kasım
    assert [(k["kategori"], k["toplam"]) for k in sonuc] == [("Fatura", 500), ("Eğlence", 250), ("Ulaşım", 250)]


def test_sadece_gelir_olan_donem_bos_liste(app, ekle):
    ekle("gelir", 50, "Burs", "2026-09-10")
    assert dagilim(app, "ay", "2026-09-01") == []


def test_tutar_kurusa_yuvarlanir(app, ekle):
    ekle("gider", 0.1, "Yemek", "2025-03-03")
    ekle("gider", 0.2, "Yemek", "2025-03-04")
    assert dagilim(app, "ay", "2025-03-01")[0]["toplam"] == 0.3


def test_cok_kucuk_pay_da_listede(app, ekle):
    ekle("gider", 99999, "Market", "2025-04-01")
    ekle("gider", 1, "Diğer", "2025-04-02")
    sonuc = dagilim(app, "ay", "2025-04-01")
    assert [(k["kategori"], round(k["yuzde"], 3)) for k in sonuc] == [("Market", 99.999), ("Diğer", 0.001)]


# --- Sayfa


def test_tablo(ac, kasim):
    sayfa = ac("/ozet?donem=ay&tarih=2026-11-01")
    assert tablo(sayfa) == [
        ("Market", "1000.00 ₺", "50.0", "%50.0"),
        ("Fatura", "500.00 ₺", "25.0", "%25.0"),
        ("Eğlence", "250.00 ₺", "12.5", "%12.5"),
        ("Ulaşım", "250.00 ₺", "12.5", "%12.5"),
    ]
    basliklar = re.findall(r"<th[^>]*>([^<]*)</th>", sayfa.metin.split("Kategoriye göre harcama")[1])
    assert basliklar == ["Kategori", "Tutar", "Yüzde"]


def test_tablo_bu_ay_varsayilan_donemde(ac, kasim):
    assert [satir[0] for satir in tablo(ac("/ozet"))] == ["Fatura"]  # Aralık 2026: sadece 1 Aralık faturası


def test_gezinince_tablo_donemle_degisir(ac, kasim):
    aralik = ac("/ozet?donem=ay")
    assert [satir[0] for satir in tablo(aralik)] == ["Fatura"]
    assert [satir[0] for satir in tablo(aralik.git("← Önceki"))] == ["Market", "Fatura", "Eğlence", "Ulaşım"]
    hafta = ac("/ozet?donem=hafta&tarih=2026-11-12")
    assert [satir[0] for satir in tablo(hafta)] == ["Fatura", "Eğlence", "Ulaşım"]


def test_sadece_gelir_varsa_harcama_yok_mesaji(ac, ekle):
    ekle("gelir", 50, "Burs", "2026-12-10")
    sayfa = ac("/ozet?donem=ay")
    assert "Bu dönemde harcama yok." in sayfa.metin
    assert tablo(sayfa) == []


def test_hic_islem_yoksa_dagilim_karti_gosterilmez(ac):
    sayfa = ac("/ozet?donem=ay")
    assert "Bu dönemde işlem yok." in sayfa.metin
    assert tablo(sayfa) is None


def test_kucuk_payin_yuzdesi_dogru_yazilir(ac, ekle):
    ekle("gider", 99999, "Market", "2025-04-01")
    ekle("gider", 1, "Diğer", "2025-04-02")
    assert tablo(ac("/ozet?donem=ay&tarih=2025-04-01"))[1] == ("Diğer", "1.00 ₺", "0.0", "%0.0")


def test_kategori_adi_html_olarak_calismaz(ac, ekle):
    ekle("gider", 10, "<script>alert(1)</script>", "2026-12-05")
    sayfa = ac("/ozet?donem=ay")
    assert "<script>alert(1)</script>" not in sayfa.metin
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in sayfa.metin
