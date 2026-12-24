# Cüzdanım

Flask ile yazılmış basit bir haftalık / aylık cüzdan takip uygulaması.
Gelir ve giderlerini ekler, haftalık ve aylık özetini görürsün.

Ekip: [@rifatardarslan](https://github.com/rifatardarslan) · [@CihanOzden9](https://github.com/CihanOzden9)

## Kurulum

```bash
git clone https://github.com/rifatardarslan/Cuzdanim.git
cd Cuzdanim
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
flask --app app init-db         # veritabanını oluşturur (bir kez)
flask --app app run --debug
```

Tarayıcıda: http://127.0.0.1:5000

## Testler

```bash
pip install -r requirements.txt   # pytest ve ruff da kurulur
pytest
```

Testler `tests/` klasöründe. Her test kendi geçici veritabanını kullanır, `cuzdan.sqlite`'a dokunmaz.
"Bugün" testlerde hep 15 Aralık 2026 kabul edilir, sonuçlar çalıştırılan güne göre değişmez.
PR açmadan önce `pytest` çalıştır, hepsi geçmeli.

## Kod denetimi (ruff)

```bash
ruff check .         # hataları listeler
ruff check --fix .   # düzeltilebilenleri kendisi düzeltir
```

Ayarlar `ruff.toml`'da. PR açmadan önce `ruff check .` çalıştır, hatasız geçmeli.

## GitHub Actions

`.github/workflows/ci.yml` her Pull Request'te ve `main`'e her push'ta GitHub'da iki kontrol çalıştırır:
**Ruff** (`ruff check .`) ve **pytest** (Python 3.12 ve 3.13). Sonuç PR sayfasının altında ve **Actions** sekmesinde
görünür; kırmızıysa merge etmeden önce düzelt. (`.github` klasörü adındaki nokta yüzünden Windows Gezgini'nde
gizli görünebilir; VS Code'da görünür.)

## Dosyalar

| Dosya | Ne işe yarar | Sorumlu |
|-------|--------------|---------|
| `app.py` | Uygulama, işlem ekleme / listeleme / düzenleme / silme | Arda |
| `db.py`, `schema.sql` | SQLite bağlantısı ve tablolar | Arda |
| `ozet.py`, `templates/ozet.html` | Haftalık / aylık özet, kategori dağılımı, bütçe | Cihan |
| `hesap.py` | Kullanıcı hesapları: kayıt, giriş, çıkış, ayarlar | Cihan |
| `templates/kayit.html`, `templates/giris.html`, `templates/ayarlar.html` | Kayıt, giriş ve ayarlar sayfaları (tasarım A7, A8, A9) | Arda |
| `templates/base.html`, `static/style.css` | Ortak arayüz | Ortak |
| `tests/`, `pytest.ini` | Otomatik testler (pytest) | Ortak |
| `AGENTS.md`, `CLAUDE.md` | Kod yazma ve test kuralları (kod asistanları da okur) | Ortak |
| `ruff.toml` | Kod denetimi (ruff) ayarları | Ortak |
| `.github/workflows/ci.yml` | GitHub Actions: her PR'da ruff ve pytest | Ortak |

## İş bölümü

Görevler [Issues](https://github.com/rifatardarslan/Cuzdanim/issues) sekmesinde.

**Arda:** proje iskeleti, veritabanı, işlem ekleme ve listeleme (tamam) · işlem silme/düzenleme · filtre
**Cihan:** özet sayfası (haftalık/aylık) · dönemler arası gezinme · kategori dağılımı · aylık bütçe limiti

## Nasıl katkı yapılır

1. Güncel kodu al: `git checkout main` ve `git pull`
2. Kendi işin için branch aç: `git checkout -b feature/ozet-sayfasi`
3. Kodunu yaz, sık sık commit et: `git add .` ve `git commit -m "Özet sayfasına toplam gider eklendi"`
4. Değişikliğin için test yaz (`tests/test_<konu>.py`, yeni dosya), `pytest` ve `ruff check .` çalıştır, ikisi de temiz çıkmalı.
5. Branch'i gönder: `git push -u origin feature/ozet-sayfasi`
6. GitHub'da **Pull Request** aç, açıklamaya `Closes #3` gibi issue numarasını, pytest ve ruff sonucunu yaz.
7. PR sayfasının altındaki kontrollerin (Ruff, pytest) yeşil olduğuna bak.
8. Diğer kişi PR'ı inceler, yorum yapar ve **merge** eder.

`main`'e doğrudan push yapmıyoruz; her değişiklik PR ile girer.
Kod yazma ve test kurallarının tamamı `AGENTS.md`'de. Yapay zeka kod asistanları (Claude Code, Cursor, Copilot, Codex) bu dosyayı kendiliğinden okur.
`schema.sql` değişirse `flask --app app init-db` komutunu tekrar çalıştır (eski veriler silinir).
