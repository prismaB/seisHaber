# seisHaber V2 — Kurulum, kullanım ve dosya rehberi

Bu rehber mevcut kodun davranışını anlatır. Uygulama SEIS ekibinin özel editoryal alanıdır; herkese açık kayıt ekranı yoktur. İlk yönetici komut satırından, sonraki kullanıcılar yönetici arayüzünden oluşturulur.

## 1. Sistem nasıl çalışır?

```mermaid
flowchart LR
    U[Yetkili kullanıcı] --> W[React arayüzü]
    W -->|/api · oturum çerezi| N[NestJS REST API]
    N --> P[Prisma]
    P --> M[(MySQL)]
    S[NestJS zamanlayıcı] --> C[Toplama servisi]
    N --> C
    C -->|Genel RSS| X[Ars Technica]
    C --> P
    N --> O[Özet sağlayıcı sözleşmesi]
    O --> B[Canlı sağlayıcı şu anda kapalı]
```

MySQL kalıcı veri kaynağıdır. Tarayıcı MySQL'e doğrudan bağlanmaz. X anahtarı tarayıcıya gönderilmez. Test kayıtları gerçek haber değildir.

## 2. Docker ile ilk kurulum

Komutları depo kökünde çalıştırın:

```bash
cd /home/prisma/Desktop/seisHaber
corepack pnpm install --frozen-lockfile
cp .env.example .env
```

`.env` dosyasında aşağıdaki değerleri düzenleyin:

| Değişken | Ne işe yarar? |
|---|---|
| `MYSQL_PASSWORD` | Uygulamanın MySQL parolası |
| `MYSQL_ROOT_PASSWORD` | MySQL yönetici parolası; uygulama parolasından farklı olmalı |
| `DATABASE_URL` | `mysql://seishaber:PAROLA@db:3306/seishaber` biçimindeki bağlantı |
| `SESSION_SECRET` | En az 32 karakterlik rastgele oturum sırrı |
| `WEB_ORIGIN` | Docker için `http://localhost:8080` |
| `MYSQL_VOLUME_NAME` | V2'nin kalıcı MySQL volume adı |
| `X_BEARER_TOKEN` | X kapalıdır, boş bırakın |
| `NODE_ENV` | Yerel HTTP kullanımında `development` |
| `TRUST_PROXY` | Varsayılan `false`; yalnızca güvenilen HTTPS proxy kurulumunda açılır |

Rastgele değer üretmek için `openssl rand -hex 32` kullanılabilir. `DATABASE_URL` içindeki parola `MYSQL_PASSWORD` ile aynı olmalıdır. Özel karakterleri URL biçiminde kodlayın; rastgele hex parola bu sorunu önler. `.env` dosyasını paylaşmayın.

```bash
docker compose up -d --build
docker compose exec api pnpm db:migrate
```

İkinci komut Prisma migration dosyalarını uygular. Mevcut bir veritabanında önce şemayı inceleyin ve yedek alın. `reset` veya `down -v` kullanmayın. V2 varsayılan olarak ayrı `seishaber-v2-mysql-data` volume'ünü kullanır.

> Docker'ın `compose` eklentisi kurulu olmalıdır. `docker: unknown command: docker compose` hatası uygulamadan değil, bu eklentinin eksikliğinden kaynaklanır.

## 3. İlk yönetici hesabını oluşturma

Bu işlem yalnızca aktif bir yönetici henüz yokken kullanılabilir. Önce veritabanı migration'ları tamamlanmalıdır. Bash terminalinde aşağıdaki komutlarla bilgileri girin; parola ekranda görünmez ve komut geçmişine yazılmaz:

```bash
read -r -p 'Yönetici e-postası: ' ADMIN_EMAIL
read -r -p 'Ad soyad: ' ADMIN_NAME
read -r -p 'Kulüp pozisyonu: ' ADMIN_POSITION
read -r -s -p 'Parola (en az 12 karakter): ' ADMIN_PASSWORD
printf '\n'
export ADMIN_EMAIL ADMIN_NAME ADMIN_POSITION ADMIN_PASSWORD
docker compose exec \
  -e ADMIN_EMAIL -e ADMIN_NAME -e ADMIN_POSITION -e ADMIN_PASSWORD \
  api pnpm --filter @seishaber/api admin:init
unset ADMIN_EMAIL ADMIN_NAME ADMIN_POSITION ADMIN_PASSWORD
```

Başarılı olduğunda `Administrator created` mesajı görünür. Sonra **http://localhost:8080** adresini açıp belirlediğiniz e-posta ve parolayla giriş yapın.

- `An active administrator already exists`: Yönetici zaten var; yeni kullanıcıyı arayüzden oluşturun.
- `Set ADMIN_EMAIL...`: Bilgi eksik veya parola 12 karakterden kısa.
- Bağlantı/tablo hatası: MySQL'in çalıştığını ve migration'ların uygulandığını kontrol edin.

## 4. Yeni kullanıcı oluşturma ve yönetme

1. Yönetici hesabıyla giriş yapın.
2. Sol menüden **Kullanıcılar** sayfasını açın.
3. **Ekle** düğmesine basın.
4. **Görünen ad**, **Kulüp pozisyonu**, **Kullanıcı adı**, **İlk parola** ve **Yetki** alanlarını doldurun.
5. En az 12 karakterlik ilk parola belirleyip **Kaydet** düğmesine basın.
6. Kullanıcıya giriş adresini ve ilk erişim bilgisini güvenli bir kanaldan iletin. Yeni kullanıcı ilk girişinde parolasını değiştirmeli ve yeniden giriş yapmalıdır.

Kulüp pozisyonu yalnızca kişinin kulüpteki görevini gösterir. Uygulama izinlerini **Yetki** alanı belirler.

| Yetki | Yapabilecekleri |
|---|---|
| `ADMIN` — Yönetici | Kullanıcı, kaynak, haber, özet ve aktivite yönetimi |
| `EDITOR` — Editör | Haberleri inceleme, kaydetme, arşivleme ve mevcut özetleri düzenleme |
| `VIEWER` — Görüntüleyici | İzin verilen haberleri ve özetleri okuma |

Kullanıcı satırını açıp **Devre dışı bırak** işlemini onaylayın. Açık oturumlar iptal edilir, geçmiş kayıtlar korunur.

Kendi hesabınızın rolünü veya etkinlik durumunu değiştiremezsiniz. Son aktif yönetici korunur. Mevcut arayüzde yönetici tarafından başka kullanıcının parolasını sıfırlama veya e-posta değiştirme özelliği yoktur.

## 5. Profil ve parola

Sağ üstte gerçek adınız ve kulüp pozisyonunuz görünür. Profil menüsünden **Parolayı değiştir** seçeneğini açın. Mevcut parolanızı ve en az 12 karakterlik yeni parolanızı girin. Parola değişikliği oturumları iptal eder; tekrar giriş yapın. **Çıkış yap** mevcut oturumu kapatır.

## 6. Haber toplama

Ars Technica’nın genel RSS akışı saatlik kontrol edilir. X kapalıdır. API ile aynı ortam değişkenlerini kullanarak elle toplama yapmak için depo kökünde şu komutu çalıştırın.

```bash
corepack pnpm --filter @seishaber/api exec tsx src/collect-ars.ts
```

## 7. Haberler

Haberler sayfasında başlık ve açıklama içinde arama yapın. Haberi açarak kaynağı, tarihi ve özgün bağlantıyı görebilirsiniz. Editörler ve yöneticiler kayıtları incelemeye alabilir, kaydedebilir veya arşivleyebilir. Özet üretimi kapalıdır.

## 8. Dosyalar ne işe yarar?

```text
seisHaber/
├── apps/
│   ├── api/                 NestJS backend
│   │   ├── src/             API ve iş kuralları
│   │   ├── prisma/          Şema ve sürümlü migration dosyaları
│   │   └── *.test.cjs       Backend birim testleri
│   └── web/                 React arayüzü
│       ├── src/             Ekranlar, API istemcisi ve stiller
│       ├── public/brand/    Resmî logo için ayrılan konum
│       ├── test/            Playwright tarayıcı kontrolü
│       └── screenshots/     Test ekran görüntüleri
├── infra/nginx.conf         Web ve /api yönlendirmesi
├── verification/            Gerçek API ve MySQL doğrulama betikleri
├── docs/                    Mimari, migration, entegrasyon ve kullanım belgeleri
├── compose.yaml             MySQL + API + web servisleri
├── Dockerfile               API/web imajlarının derlenmesi
├── .env.example             Gizli bilgi içermeyen ayar şablonu
├── package.json             Depo kökündeki ortak komutlar
├── pnpm-workspace.yaml      Uygulama paketlerinin listesi
└── pnpm-lock.yaml           Kilitlenmiş bağımlılıklar
```

### Backend dosya haritası

| Dosya (`apps/api/` altında) | Sorumluluk |
|---|---|
| `src/main.ts` | Sunucuyu başlatır; oturum, çerez, CSRF, istek kaynağı ve güvenlik yapılandırması |
| `src/app.module.ts` | Controller, kimlik doğrulama guard'ı ve zamanlayıcıyı birleştirir |
| `src/auth.guard.ts` | Özel uç noktalara giriş kontrolü |
| `src/auth.controller.ts` | Giriş, çıkış, mevcut kullanıcı ve parola değişikliği |
| `src/admin-init.ts` | İlk yönetici oluşturma komutu |
| `src/users.controller.ts` | Kullanıcı oluşturma/güncelleme, son yönetici koruması ve oturum iptali |
| `src/news.controller.ts` | Haber listesi, detay ve editoryal durum işlemleri |
| `src/sources.controller.ts` | Kaynak yönetimi, manuel toplama ve toplama geçmişi |
| `src/collector.ts` | Resmî X istekleri, doğrulama, tekilleştirme, kaynak kilidi ve toplama sonuçları |
| `src/scheduler.ts` | Toplama zamanı gelen etkin kaynakları çalıştırır |
| `src/summaries.ts` | Sağlayıcı sözleşmesi ve kalıcı özet işi işleme akışı |
| `src/summaries.controller.ts` | Mevcut özetleri okuma/düzenleme ve iş durumu |
| `src/activity.controller.ts` | Aktivite kayıtları ve filtreler |
| `src/system.controller.ts` | Veritabanı sağlık kontrolü, entegrasyon durumları ve OpenAPI |
| `src/openapi.ts` | REST API'nin makine tarafından okunabilen tanımı |
| `src/common.ts` | Ortak yetki kontrolü, güvenli kullanıcı alanları ve audit yardımcıları |
| `src/security.ts` | Sayfalama ve rol gibi ortak doğrulamalar |
| `src/database/database.ts` | Prisma/MySQL bağlantısı |
| `prisma/schema.prisma` | V2 tabloları, ilişkiler ve kısıtlar |
| `prisma/migrations/` | Veritabanında uygulanacak sürümlü değişiklikler |
| `prisma.config.ts` | Prisma CLI bağlantı yapılandırması |

### Frontend dosya haritası

| Dosya (`apps/web/` altında) | Sorumluluk |
|---|---|
| `src/main.tsx` | React uygulamasının giriş noktası |
| `src/App.tsx` | Giriş ekranı, korumalı uygulama kabuğu, sol menü, profil ve çalışma sayfaları |
| `src/api.ts` | Çerez ve CSRF ile API iletişimi, ortak veri yardımcıları |
| `src/Editor.tsx` | Kullanıcı, kaynak ve özet düzenleme formları |
| `src/Modal.tsx` | Klavye ve odak yönetimi olan modal |
| `src/SourceHistory.tsx` | Kaynağın toplama geçmişi |
| `src/style.css` | Koyu tema, tipografi, yerleşim ve mobil davranışlar |
| `vite.config.ts` | Vite ve geliştirme sırasında `/api` proxy ayarı |
| `test/browser.mjs` | İzole test hesabıyla gerçek tarayıcı kontrolü |

Resmî logo henüz sağlanmadı. Beklenen konum `apps/web/public/brand/seis-logo.svg`; dosya yüklendiğinde arayüz logoyu gösterir.

## 9. Geliştirici komutları

Yerel çalıştırmada `DATABASE_URL`, `SESSION_SECRET` ve `WEB_ORIGIN` süreç ortamında bulunmalıdır. Kök `.env` dosyası native Node komutlarına otomatik yüklenmez. Docker'daki `db` adı native bağlantıda `127.0.0.1` veya erişilebilir MySQL adresiyle değiştirilmelidir. Mevcut Compose MySQL portunu host'a açmaz.

| Komut | İşlev |
|---|---|
| `corepack pnpm dev` | API ve Vite geliştirme sunucuları |
| `corepack pnpm db:generate` | Prisma istemcisini üretir |
| `corepack pnpm db:migrate` | Bekleyen migration'ları uygular; önce yedek/şema kontrolü gerekir |
| `corepack pnpm --filter @seishaber/api admin:init` | Ortam değişkenlerinden ilk yöneticiyi oluşturur |
| `corepack pnpm typecheck` | TypeScript kontrolü |
| `corepack pnpm lint` | Şu anda TypeScript kontrolünün eşdeğeri |
| `corepack pnpm test` | Backend ve frontend birim testleri |
| `corepack pnpm build` | Üretim derlemesi |
| `docker compose logs --tail=100 api` | Son API günlükleri |
| `docker compose stop` | Konteynerleri durdurur; volume'ü silmez |

Native arayüz: `http://127.0.0.1:5173`. Docker arayüzü: `http://localhost:8080`. Adresleri karıştırmayın; `WEB_ORIGIN` tarayıcıdaki adresle eşleşmelidir.

## 10. Sorun giderme ve diğer belgeler

| Belirti | Kontrol |
|---|---|
| Giriş yapamıyorum | Yönetici oluşturuldu mu, hesap etkin mi, parola doğru mu? |
| İşlemde 403 alıyorum | Rolünüzü ve `WEB_ORIGIN` değerini kontrol edin; oturum iptal edilmişse yeniden giriş yapın |
| Haber listesi boş | Ars Technica toplama işlemini ve API günlüklerini kontrol edin. |
| Özetleme düğmesi kapalı | Mevcut sürümde uygun canlı sağlayıcı yoktur |
| MySQL tablo hatası | Doğru veritabanına bağlandığınızı ve migration durumunu kontrol edin |
| Üretimde oturum oluşmuyor | HTTPS, Secure çerez ve güvenilen proxy yapılandırmasını kontrol edin |

- [Mimari](ARCHITECTURE.md)
- [API sözleşmesi](API-CONTRACT.md)
- [Eski veriler ve yedekler](MIGRATION.md)
- [Entegrasyon koşulları](INTEGRATIONS.md)
- [Gerçekte çalıştırılan testler ve sınırlar](VERIFICATION.md)

Eski Python uygulaması Git geçmişindedir. Veritabanı yedekleri Git'e gönderilmez. Bu rehberdeki hesap oluşturma komutları örnektir; dokümantasyon hazırlanırken yeni bir gerçek kullanıcı oluşturulmamıştır.
