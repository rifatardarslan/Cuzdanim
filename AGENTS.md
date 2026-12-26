# Cüzdanım: geliştirme kuralları

Bu kurallar projede çalışan herkes ve yapay zeka kod asistanları (Claude Code, Cursor, Copilot, Codex vb.) için geçerlidir.
Asistan kullanıyorsan yaptığı her işte bu kurallara uyduğunu kontrol et.

## Proje

Flask + SQLite, Python 3.12+. Kurulum, çalıştırma ve testler: `README.md`.

| Dosya | Ne | Sorumlu |
|-------|----|---------|
| `app.py` | İşlem ekleme, listeleme, düzenleme, silme, filtre | Arda |
| `db.py`, `schema.sql` | Veritabanı bağlantısı ve tablolar | Arda |
| `ozet.py`, `templates/ozet.html` | Özet sayfası (blueprint `ozet`) | Cihan |
| `hesap.py` | Kayıt, giriş, ayarlar arka ucu (blueprint `hesap`, 2. aşama, README "İş bölümü") | Cihan |
| `templates/kayit.html`, `templates/giris.html`, `templates/ayarlar.html` | Hesap sayfalarının arayüzü (2. aşama) | Arda |
| `templates/base.html`, `static/style.css` | Ortak arayüz | Ortak |
| `tests/`, `pytest.ini` | pytest testleri | Ortak |
| `ruff.toml` | Kod denetimi (ruff) ayarları | Ortak |
| `.github/workflows/ci.yml` | GitHub Actions: her PR'da ruff ve pytest | Ortak |

Başkasının dosyasında değişiklik gerekiyorsa PR açıklamasında bunu ayrıca belirt.

## Kod yazma kuralları

- Adlar Türkçe ve snake_case: `islemler`, `tutar`, `donem_araligi()`. Mevcut kodun üslubunu izle.
- Veritabanı: `from db import get_db`. SQL her zaman `?` ya da `:ad` parametreli; kullanıcı girdisi SQL metnine eklenmez.
- Tarihler veritabanında `YYYY-MM-DD` metni olarak durur.
- Şablonlar `base.html`'i genişletir, bölümler `<section class="kart">`. Var olan sınıfları (`.gelir`, `.gider`, `.bos`, `.sag`, `.flash`) yeniden kullan.
- `static/style.css` ortak: kendi stillerini kendi başlıklı bloğunda topla (ör. `/* Özet sayfası (Cihan) */`), başkasının satırlarını değiştirme.
- Kullanıcıya mesajlar `flash()` ile, kısa Türkçe cümlelerle verilir.
- Kullanıcı girdisi doğrulanır (tür, tutar > 0, boş alanlar, tarih). Hatalı girdi sunucu hatası (500) vermemeli.
- `schema.sql` değişirse PR açıklamasına yaz: `flask --app app init-db` tekrar çalıştırılmalı, eski veriler silinir.
- `ruff check .` hatasız geçmeli (ayarlar `ruff.toml`'da). `ruff check --fix` ve `ruff format` sadece kendi değiştirdiğin dosyalara uygulanır,
  var olan test dosyalarına asla. Bir kuralı susturmak için `# noqa` ya da `ruff.toml` değişikliği gerekiyorsa nedenini PR'a yaz.

## Test kuralları (zorunlu)

1. **Her değişiklik testiyle gelir.** Yeni özellik ya da hata düzeltmesi içeren her PR, o davranışı doğrulayan testleri de içerir. Testsiz PR açılmaz.
2. **Yeni testler yeni dosyaya yazılır:** `tests/test_<konu>.py` (ör. `tests/test_butce.py`).
3. **Mevcut testler değiştirilmez.** `tests/` altındaki var olan dosyalara ve `pytest.ini`'ye dokunma: düzenleme, silme, yeniden adlandırma yok; `skip` / `xfail` ekleyerek susturma da yok.
   Değişikliğin var olan bir testi bozuyorsa **kodu** düzelt. Testin kendisinin yanlış olduğunu düşünüyorsan dur ve hangi test, neden yanlış, insana yaz. Var olan testleri sadece ekip üyeleri elle değiştirir.
4. `tests/conftest.py` içindeki hazır yardımcıları kullan:
   - `app`, `client`: geçici veritabanlı uygulama ve test istemcisi. Gerçek `cuzdan.sqlite`'a dokunulmaz.
     Sayfalar giriş istediği için `client` test kullanıcısıyla giriş yapmış olarak başlar (`test_kullanicisi`: id'si).
     Kayıt, giriş ve ayarları test eden dosyalar (`HESAP_TESTLERI`) girişsiz istemciyle ve boş kullanıcı tablosuyla başlar.
   - `ekle(tur, tutar, kategori, tarih, aciklama)`: veritabanına doğrudan, test kullanıcısının işlemi olarak ekler.
   - `islemler()`: veritabanındaki bütün işlemler (`kullanici_id` hariç).
   - `ac(url)`: sayfayı açar; `.baslik`, `.linkler`, `.kutular`, `.git("Link yazısı")` ile linkleri tıklar gibi takip eder.
5. Testlerde "bugün" her zaman **15 Aralık 2026 Salı**'dır (`conftest.py` içindeki `BUGUN`). Testler çalıştırıldığı güne bağlı olmamalı.
6. Ne test edilir: doğru çalışan durum; hatalı girdiler (hata mesajı çıkar, kayıt yapılmaz); sınır durumları (dönemin ilk/son günü, boş liste, ay ve yıl geçişi); kullanıcı girdisinin HTML olarak çalışmaması.
7. `pytest` çalıştır, hepsi geçmeli (bilinen hatalar `xfail` olarak görünebilir). Sonucu PR açıklamasına yaz, ör. `pytest: 173 passed, 2 xfailed`.

## Git ve PR kuralları

- `main`'e doğrudan push yok. Her iş kendi branch'inde: `feature/<kisa-ad>`.
- Commit mesajları kısa, Türkçe ve ne yapıldığını söyler: "Özet sayfasına toplam gider eklendi".
- Commit ve PR'lara yapay zeka imzası eklenmez (`Co-Authored-By: ...`, "Generated with ..." gibi satırlar yok). Projede katkıda bulunan olarak sadece ekip üyeleri görünür.
- PR açıklaması: `Closes #N`, `## Ne değişti`, `## Nasıl denenir`, pytest ve `ruff check .` sonucu.
- GitHub Actions (`.github/workflows/ci.yml`) her PR'da `ruff check` ve `pytest` çalıştırır. Kontroller yeşil olmadan merge edilmez.
- PR'ı diğer ekip üyesi inceler ve merge eder.
