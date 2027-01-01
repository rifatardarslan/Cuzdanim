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

Tarayıcıda: http://127.0.0.1:5000. Sayfalar giriş istiyor: önce **Kayıt ol**, sonra herkes sadece kendi işlemlerini ve bütçesini görür.

## Testler

```bash
pip install -r requirements.txt   # pytest ve ruff da kurulur
pytest
```

Testler `tests/` klasöründe. Her test kendi geçici veritabanını kullanır, `cuzdan.sqlite`'a dokunmaz.
"Bugün" testlerde hep 15 Aralık 2026 kabul edilir, sonuçlar çalıştırılan güne göre değişmez.
PR açmadan önce `pytest` çalıştır, hepsi geçmeli.

## Tarayıcı testleri (Playwright)

```bash
pip install -r requirements-e2e.txt
playwright install chromium   # tarayıcıyı indirir (bir kez)
pytest e2e
```

`e2e/` klasöründe. Gerçek bir tarayıcıda kayıt olmayı, işlem eklemeyi ve silmeyi dener. Düz `pytest` bunları çalıştırmaz.
Tarayıcıyı görerek izlemek için: `pytest e2e --headed --slowmo 500`. GitHub'da her PR'da `playwright.yml` çalıştırır.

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

`.github/dependabot.yml`: **Dependabot** her pazartesi Python paketlerini ve GitHub Actions adımlarını kontrol eder,
yeni sürüm varsa kendisi PR açar. Bu PR'lar da diğerleri gibi incelenir, kontroller yeşilse merge edilir.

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
| `e2e/`, `requirements-e2e.txt`, `.github/workflows/playwright.yml` | Tarayıcı testleri (Playwright) | Ortak |
| `AGENTS.md`, `CLAUDE.md` | Kod yazma ve test kuralları (kod asistanları da okur) | Ortak |
| `ruff.toml` | Kod denetimi (ruff) ayarları | Ortak |
| `.github/workflows/ci.yml` | GitHub Actions: her PR'da ruff ve pytest | Ortak |

## İş bölümü

Görevler [Issues](https://github.com/rifatardarslan/Cuzdanim/issues) sekmesinde.

### 1. aşama: cüzdan (tamam)

- **Arda:** proje iskeleti, veritabanı, işlem ekleme ve listeleme · işlem silme/düzenleme (A5) · filtre (A6)
- **Cihan:** özet sayfası (C1) · dönemler arası gezinme (C2) · kategori dağılımı (C3) · aylık bütçe limiti (C4)

### 2. aşama: kullanıcı hesapları

Kayıt, giriş ve kullanıcının kendi ayarlar sayfası. **Arda arayüzü** (şablonlar, menü, CSS),
**Cihan arka ucu** (rotalar, veritabanı, doğrulama, oturum) yapar. İş üç parçaya bölündü, her parçanın bir arayüz bir arka uç görevi var:

| Parça | Arda: arayüz | Cihan: arka uç |
|-------|--------------|----------------|
| Kayıt | **A7** `templates/kayit.html`: ad, soyad, e-posta, şifre ve şifre tekrarı formu; "Hesabın var mı? Giriş yap" linki | **C5** `kullanicilar` tablosu; `GET/POST /kayit`: boş alan, e-posta biçimi, kayıtlı e-posta, şifre uzunluğu ve tekrarı kontrolü; şifre hash'lenir; kayıttan sonra otomatik giriş |
| Giriş | **A8** `templates/giris.html`: e-posta ve şifre formu, "Kayıt ol" linki; `base.html` menüsü: girişsiz "Giriş · Kayıt ol", girişli "Ad Soyad · Ayarlar · Çıkış" | **C6** `GET/POST /giris`, `POST /cikis`, oturum (`session`); giriş yapmadan sayfalar açılmaz, girişe yönlenir; herkes sadece kendi işlemlerini ve bütçesini görür |
| Ayarlar | **A9** `templates/ayarlar.html`: "Bilgilerim" (ad, soyad, e-posta) ve "Şifre değiştir" (mevcut, yeni, yeni tekrar) formları | **C7** `GET /ayarlar`, `POST /ayarlar/bilgiler`, `POST /ayarlar/sifre`: bilgileri güncelleme (e-posta başkasında kayıtlı olamaz), mevcut şifreyi doğrulayıp şifre değiştirme |

İki tarafın birbirini beklemeden çalışabilmesi için ortak sözleşme:

- Arka uç `hesap.py` dosyasında, blueprint adı `hesap` (Cihan). Şablonlar `templates/` altında, `base.html`'i genişletir (Arda).
- Form alan adları: `ad`, `soyad`, `eposta`, `sifre`, `sifre_tekrar`; şifre değiştirmede `mevcut_sifre`, `yeni_sifre`, `yeni_sifre_tekrar`.
- Linkler: `url_for('hesap.kayit')`, `url_for('hesap.giris')`, `url_for('hesap.cikis')` (POST formu, link değil),
  `url_for('hesap.ayarlar')`, `url_for('hesap.bilgileri_guncelle')`, `url_for('hesap.sifre_degistir')`.
- Şablonlarda giriş yapan kullanıcı `g.kullanici` (`ad`, `soyad`, `eposta`); giriş yoksa `None`.
- Hatalar `flash()` ile gösterilir. Hatalı gönderilen formda girilen değerler (şifreler hariç) `form` değişkeniyle geri gelir.
- Kurallar: e-posta benzersiz (büyük/küçük harf fark etmez), şifre en az 8 karakter, şifre veritabanına düz yazılmaz (`werkzeug.security`).
- Sıra: her parçada önce arka uç PR'ı sade bir şablonla açılır, arayüz PR'ı onun üstüne gelir (A7 → C5'ten sonra, A8 → C6, A9 → C7).
- C5 ve C6 `schema.sql`'i değiştirir: merge'den sonra `flask --app app init-db` gerekir, eski veriler silinir.
- C6'da giriş zorunlu olunca var olan testler girişsiz kalır; `tests/conftest.py` elle güncellenir (test kullanıcısıyla giriş).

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
