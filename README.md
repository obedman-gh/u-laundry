# ULaundry POS & Management System

[![CI](https://github.com/obedman-gh/u-laundry/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/obedman-gh/u-laundry/actions/workflows/ci.yml)

ULaundry adalah aplikasi operasional laundry. Stack: Go (`net/http`), PostgreSQL, HTML, CSS, dan JavaScript tanpa framework frontend besar.

Status per 30 November 2026: **CI tahap 28 tersedia dengan verifikasi lokal; belum layak produksi**. Lihat [backup/restore dan RPO/RTO](docs/backup-restore.md), [laporan hari 27](docs/progress/day-27.md), [deployment/checklist/rollback](docs/deployment.md), [laporan hari 26](docs/progress/day-26.md), [runbook operasi](docs/runbook.md), [PWA, cache dan recovery](docs/pwa.md), [komponen/tokens UI](docs/ui.md), [arsitektur](docs/architecture.md), [kontrak API dan perubahan kompatibilitas](docs/api.md), [aturan bisnis](docs/business-rules.md), [aturan finansial](docs/finance.md), [laporan operasional](docs/reports.md), [database](docs/database.md), [audit trail](docs/audit.md), [audit baseline](docs/audit-baseline.md), [kriteria penerimaan](docs/acceptance-criteria.md), [backlog](docs/backlog-30-days.md) dan [keamanan autentikasi](docs/security.md).

CI Hari 28 tersedia: format/build/vet/unit dan PostgreSQL integration pada job terpisah, race terarah, coverage informatif tanpa threshold. Perintah/gate authoritative dan gap critical path ada di [docs/testing.md](docs/testing.md), hasil aktual di [laporan Hari 28](docs/progress/day-28.md). Badge menampilkan status GitHub sesudah workflow di-push dan dijalankan; penambahan file lokal belum membuktikan CI remote lulus. Status aplikasi tetap belum layak produksi.

## Implementasi saat ini

- PWA memakai manifest/ikon PNG lokal dan service worker dengan sembilan aset shell publik saja. API/data pelanggan/struk/laporan tidak disimpan di cache PWA; transaksi tetap online tanpa antrean/replay otomatis. Versi baru memberi notifikasi, aktivasi dan reload manual untuk menjaga draft/key memori. Setiap release frontend wajib mengganti versi worker; aturan proxy/Cloudflare dan recovery ada di [docs/pwa.md](docs/pwa.md). Browser fixture lulus; HTTPS produksi/Android fisik/pemasangan OS belum dibuktikan.
- Owner dapat mengelola staf melalui /staff.html dengan pagination, validasi per kolom dan reload saat konflik/hasil tidak pasti; API/use case menegakkan matrix izin dan audit. Bootstrap akun pertama tanpa password hardcoded tersedia.
- Login staf generik dengan bcrypt/JWT HS256, claims wajib, cookie HttpOnly, sesi PostgreSQL, CSRF, logout/revocation dan rate limit; role dimuat ulang pada use case.
- UI sesi bersama memverifikasi cookie setelah login, menangani logout/expiry tanpa loop, perubahan akun dan logout antar-tab; tema biru dan navigasi responsif dipertahankan. Bukti browser terbaru Hari 22 memakai API mock/fixture CSV handler; belum acceptance UI–database nyata.
- Create/edit/search customer dan riwayat order, configure service, create order dengan perhitungan katalog server, status/version dan cancellation terkontrol, serta daftar/detail berfilter/pagination.
- Owner/admin mengelola layanan kg/item, harga, durasi, aktif dan urutan melalui `/services.html`; histori revisi dan snapshot order menjaga total transaksi lama.
- Create, perubahan status dan pembatalan order wajib `Idempotency-Key`; retry identik oleh staf yang sama mengembalikan keadaan order terkini tanpa mengulang efek. Riwayat status privat dan milestone mulai proses tersedia.
- `/pos.html` menyediakan cari/buat pelanggan, baris layanan kg/item, perkiraan harga, diskon owner/admin, estimasi WITA, catatan, submit idempotent dan hasil/tautan struk. Total final berasal dari server; hasil tidak pasti dikunci untuk retry key/body identik. Draft/key hanya dalam memori tab; setelah reload paksa, periksa antrean sebelum memasukkan ulang.
- Endpoint payment/refund terpisah, receipt-ledger-audit satu transaksi, replay key identik tanpa posting ulang; DP/metode campuran dan refund penuh owner/admin sebelum pengambilan tersedia. Receipt/ledger append-only; `Sudah Lunas` bukan status operasional.
- Antrean menyediakan search global ID/nama, status filter, pagination, overdue, detail/aksi berversi serta pembayaran/refund sesuai izin. Konflik memerlukan refresh; submit/retry payment memakai key/body tetap dan hasil idempotent. Key hanya bertahan dalam memori tab.
- Struk staf terautentikasi dengan HTML escaping dan preview thermal 58/80mm; printer fisik belum diverifikasi. Tracking publik memakai token acak dengan hash tersimpan dan projection minimal.
- Data laporan buku kas per rentang tanggal (default hari berjalan WITA), hanya owner/admin dan diaudit.
- Owner membaca riwayat bisnis/keamanan di `/audit.html`, dengan filter tanggal/aksi/pelaku/target/request ID dan pagination. Metadata dibatasi; UPDATE/DELETE/TRUNCATE audit ditolak. Read audit sekarang owner-only, termasuk endpoint objek lama; admin/cashier ditolak.
- Backend `/api/laporan/dashboard`, `/orders` dan `/ledger`: order/periode, antrean saat ini, piutang, keterlambatan, layanan populer, penerimaan/refund/metode dan shift. Dashboard owner/admin di `/dashboard.html` menyediakan periode WITA, cards, tabel detail berhalaman, CSV per halaman dan print A4. Kasir mendapat dashboard shift sendiri tanpa akses laporan global. Pembayaran/ledger menjadi sumber omzet, terpisah dari mutasi laci.
- Sepuluh halaman memakai tokens warna existing, navigasi desktop/ponsel, form/card/table/list, fokus keyboard dan feedback bersama. Login/antrean memakai script terpisah; `/shifts.html` tetap menyediakan buka/mutasi/tutup kas dan ringkasan cetak. Antrean/receipt, UI pembayaran dan laporan/shift tersedia; print/export menyebut cakupan halaman.
- Migration 000005 menambah sesi/audit autentikasi dan pencabutan saat credential/role/status berubah; tidak mengubah data legacy.
- `/api/health/live` memeriksa proses tanpa DB; `/api/health/ready` memeriksa DB dengan timeout dan menolak saat draining. `/api/health` tetap alias readiness yang kompatibel. Log JSON per request memuat ID server, route template, method/status/duration/error class; metrics request/pool/counter bisnis tersedia untuk owner aktif melalui `/api/ops/metrics`.
- Error API seragam `error.code/message/request_id`, request ID server, batas JSON 64 KiB/UTF-8, penolakan field asing/duplikat, 404 API dan 405 dengan Allow; pesan login memahami kontrak baru.

Struktur: `cmd/server/` menyusun pool, runtime clock/ID/token, repository dan use case; `internal/app/` lifecycle; `internal/config/` konfigurasi; `internal/platform/` adapter teknis; `internal/http/` transport; `internal/service/` workflow/authorization/transaksi; `internal/domain/` aturan; `internal/repository/postgres/` SQL. Handler tidak lagi menerima DB, mengatur transaksi atau menyusun SQL. `models/` DTO lama tidak lagi dipakai handler; `frontend/` tetap aset statis. Runner migration tidak otomatis dipanggil server.

Fondasi frontend ada di `frontend/ui/tokens.css`, `ui.css` dan `ui.js`; CSS khusus halaman hanya untuk kebutuhan lokal/print. Seluruh aset lokal tanpa npm/framework/CDN. STATIC_DIR tetap menunjuk folder frontend dan harus menyertakan subfolder ui/; embedding Go belum diaktifkan. Komponen, tokens dan checklist desktop/Android dijelaskan di [docs/ui.md](docs/ui.md).

Use case dipisah menjadi Customers/Catalog/Orders/Payments/Shifts/Tracking/Reports/Auth/Health, dengan clock/ID/token generator yang dapat diganti untuk test. Payload create order menolak harga/total klien; snapshot katalog dan diskon sah dihitung domain. Kegagalan audit menyebabkan rollback perubahan pada use case, bukan keberhasilan parsial. Pilihan kebijakan domain hari 05 tetap perlu ditinjau sebelum aktivasi operasional.

Migration **000012** menambah korelasi/metadata audit dan guard TRUNCATE; shift versi 11, payment/refund versi 10 dan workflow versi 9 tetap. `up` menerapkan dua belas versi; SQL 1–11 immutable. Request ID historis tetap NULL. Writer audit baru wajib request ID; rollback memakai forward fix/binary kompatibel schema 12. Cash posting wajib shift aktif; histori tanpa shift tidak dibuatkan relasi fiktif. Receipt tanpa ledger cocok tetap ditolak atomik pada upgrade versi 10 dan memerlukan rekonsiliasi. **Server memakai tabel domain, bukan pesanan/kasir/keuangan lama.** Data legacy tetap, tetapi tidak otomatis terlihat/diimpor atau dipakai login. Sebelum deployment data nyata wajib backup/restore salinan, mapping/import akun/status/uang, rekonsiliasi dan satu writer. Bootstrap owner domain aman tersedia lewat cmd/admin; utilitas setup-kasir lama tidak membuat akun domain. Perubahan kode tidak melakukan cutover data operasional. Seed katalog terpisah ada di scripts/catalog-demo.sql; scripts/demo.sql khusus legacy.

## Prasyarat dan setup lokal

- `go.mod` menetapkan Go **1.27.3**; toolchain lokal itu berhasil membangun seluruh package pada hari 02.
- PostgreSQL lokal/VM dan database kosong khusus pengembangan, bukan database operasional.
- Jalankan dari root repository (`F:\project\ulaundry\dev` pada workspace ini).

```powershell
git clone https://github.com/obedman-gh/u-laundry.git
cd u-laundry
Copy-Item .env.example .env
```

Untuk checkout yang sudah memiliki `.env`, pertahankan file itu dan tambahkan setting baru secara lokal; jangan menimpanya dengan contoh. `.env` tidak dibaca atau diubah selama pekerjaan hari 03. Sistem environment mengungguli `.env`; file tidak ada dibolehkan, tetapi file rusak/tidak terbaca menggagalkan startup.

Isi koneksi DB pengembangan sesuai database terisolasi, lalu isi `JWT_SECRET` dan `COOKIE_SECRET` dengan dua secret acak independen minimal **32 byte** masing-masing (misalnya 32 byte dari generator kriptografis yang dikodekan Base64). Tidak ada secret bawaan; nilai kosong, pendek, placeholder umum dan karakter berulang ditolak. Jangan gunakan secret contoh/test dalam deployment. Cookie HttpOnly/session PostgreSQL dan CSRF kini aktif; JWT tidak dikembalikan ke JavaScript atau disimpan di localStorage. Login lama memerlukan satu login ulang. SESSION_TTL default 8h; JWT_ISSUER default PUBLIC_BASE_URL, JWT_AUDIENCE ulaundry-staff. Lihat docs/security.md untuk policy dan limit.

Pilihan koneksi: komponen `DB_HOST/DB_PORT/DB_USER/DB_PASS/DB_NAME/DB_SSLMODE/DB_SSLROOTCERT` atau `DB_DSN` berupa URL `postgres://`/`postgresql://`. Keduanya tidak boleh dicampur. DSN dibatasi satu host TCP, user dan database, dengan query hanya `sslmode`/`sslrootcert` (tanpa duplikasi); password/karakter khusus harus percent-encoded. Keyword DSN, multi-host, Unix socket dan opsi query lain belum didukung. Pool dan timeout tetap menggunakan variabel terpisah. Driver menerima struktur eksplisit, sehingga `PG*`, pgpass, service file atau penyisipan string tidak mengganti setting tervalidasi.

Semua variabel beserta default/kebijakan ada di [.env.example](.env.example):

| Area | Setting dan kebijakan |
|---|---|
| Mode | `APP_ENV=development/test/production`; default development |
| HTTP | `SERVER_ADDRESS=127.0.0.1:8080`, `STATIC_DIR=./frontend`; read-header 5s, read/write 10s, idle 15s, shutdown 5s; durasi positif, read-header ≤ read; `HEALTH_READINESS_TIMEOUT=2s` harus < write timeout |
| Database | Default development host 127.0.0.1, port 5432, user/database ulaundry, SSL disable; contoh memakai nama DB ulaundry_dev |
| Pool | `DB_MAX_OPEN_CONNS=10`, `DB_MAX_IDLE_CONNS=5`, `DB_CONN_MAX_LIFETIME=30m`; max-open ≥ 1, idle 0..max-open |
| DB startup | `DB_CONNECT_TIMEOUT=5s`, `DB_PING_TIMEOUT=5s`; positif, connect ≤ ping; pool ditutup saat ping gagal/cancel atau saat app selesai |
| Origin | `PUBLIC_BASE_URL=http://localhost:8080`; `TRUSTED_ORIGINS` dipisah koma, default hanya origin public URL; wajib mencakup public URL, tanpa wildcard/user/path/query/fragment |
| Kompatibilitas origin | `ALLOWED_ORIGIN` masih alias satu origin; ditolak jika digabung dengan TRUSTED_ORIGINS |
| Cookie | Secret ≥ 32 byte, `COOKIE_SAME_SITE=lax/strict/none`, `COOKIE_SECURE=false` untuk development; none memerlukan Secure |
| Logging | `LOG_LEVEL=debug/info/warn/error`; lifecycle/request JSON, route template tanpa URL/query/header/body/PII. Info sukses, warn 4xx, error 5xx/panic/write failure. Lihat [runbook](docs/runbook.md) untuk klasifikasi, metrics dan retensi |

**Production wajib** mengatur `APP_ENV=production`, public URL HTTPS eksplisit, seluruh trusted origin HTTPS, JWT/cookie secret berbeda, `COOKIE_SECURE=true`, koneksi host/user/database eksplisit dan password DB non-placeholder minimal **16 byte**. SSL wajib `verify-full` dan `DB_SSLROOTCERT` berupa CA PEM yang dapat dibaca atau `system` untuk trust store OS. Mode `disable`, `require`, dan `verify-ca` ditolak pada production; nilai `allow/prefer` ditolak pada semua mode. Validasi gagal sebelum koneksi DB/listener dibuka. File CA, sertifikat server/hostname dan konektivitas diperiksa saat startup ping; TLS terhadap infrastruktur nyata belum diuji hari 03. Jangan menurunkan SSL policy untuk membuat startup production lolos.

CORS sekarang memeriksa origin request persis terhadap allowlist dan memakai `Vary: Origin`; origin asing ditolak 403, tanpa wildcard fallback. Preflight dengan origin/method/header diizinkan mendapat 204 sebelum auth/router; method yang diizinkan GET/HEAD/POST/PUT, header Content-Type/Authorization/Idempotency-Key. Header respons X-Request-ID/Deprecation/Link/Location dapat dibaca trusted origin. Request tanpa Origin tetap mengikuti autentikasi route; CORS tidak melindungi detail/struk publik dari akses langsung.

Siapkan database pengembangan kosong dan isi konfigurasi DB yang sesuai (contoh `DB_NAME=ulaundry_dev`). Perintah skema resmi dari root repository:

```powershell
go run ./cmd/migrate status
go run ./cmd/migrate up
go run ./cmd/migrate status
```

Runner hanya memerlukan konfigurasi `APP_ENV`/DB, dengan kebijakan SSL/credential DB production yang sama seperti server; tidak memerlukan JWT/cookie secret. Environment mengungguli `.env`. Output mencantumkan versi, `pending`/`applied`, waktu UTC dan nama file. Seluruh versi pending dan history diterapkan dalam satu transaksi dengan advisory lock; `up` berulang tidak mem-posting ulang. Default deadline 2m; ubah sebelum subcommand: `go run ./cmd/migrate -timeout 5m up`. Jangan mengedit SQL yang sudah diterapkan.

Upgrade skema lama terverifikasi pada fixture `init.sql`, varian tanpa kolom waktu, dan instalasi parsial dalam PostgreSQL 16. **Sebelum upgrade data nyata, hentikan penulisan, backup dan verifikasi restore pada DB baru**, lalu jalankan migration pada salinan lebih dahulu. Data negatif, tipe ledger asing, username duplikat, timestamp wajib NULL atau tipe monetary selain integer menggagalkan upgrade tanpa memperbaiki/menghapus data. Lihat [panduan database](docs/database.md) untuk preflight, indeks, batas kompatibilitas, backup dan rollback aman. Database operasional belum diperiksa/diubah hari 04.

`migrations/init.sql` digantikan runner. Dua utilitas DDL lama dinonaktifkan; setup-kasir deprecated hanya bekerja pada tabel legacy/nonproduction dan tidak boleh dipakai untuk bootstrap server baru. Fresh schema mendukung order domain; bootstrap owner tersedia; import data tetap pekerjaan terpisah. Kontrak baru memakai customer_id/items, bukan total_biaya/nama_customer bebas; detail, receipt dan report membutuhkan staf/role yang sesuai. Lihat [api.md](docs/api.md) sebelum memakai client lama.

Server pengembangan setelah DB tersedia:

```powershell
go run ./cmd/server
```

Buka `http://localhost:8080/login.html` sesuai PUBLIC_BASE_URL/origin setelah schema dan akun staf domain tersedia. Konfigurasi divalidasi sekali; perubahan memerlukan restart. Aset default relatif terhadap cwd repository. Shutdown menguras request sebelum menutup DB; seluruh query bisnis memakai request context. Detail/struk privat; login/daftar memakai cookie dan daftar dirender lewat DOM aman. Import akun/data legacy, UI POS lengkap dan acceptance keamanan/operasional tetap diperlukan sebelum penggunaan nyata. Jangan mengekspos deployment publik dari increment ini.

## Perintah verifikasi

Backup Hari 27: `python3 scripts/check-backup.py --pg-bin /usr/lib/postgresql/16/bin --migrator /path/day27-migrate-linux --work-parent /tmp --allow-new-test-cluster` pada Linux non-root. Checker membuat cluster baru dan data sintetis, menjalankan satu restore sukses serta negative guards/retention sintetis, lalu membersihkan fixture sendiri. Tidak membaca .env, memakai DB produksi atau menjalankan UI test. Build migrator, jadwal systemd dan command backup/verify/restore/retention resmi ada di [docs/backup-restore.md](docs/backup-restore.md).

Packaging Hari 26: `go test ./cmd/release ./internal/config -count=1 -timeout=60s` dan `go test ./internal/http -run '^TestReleaseAssetAllowlistMatchesServer$' -count=1 -timeout=45s`. Build resmi: `go run ./cmd/release -version 2026.11.29-r1 -arch amd64 -out ../.cache/releases` (gunakan ID baru untuk setiap rilis); production memerlukan checkout bersih dan Go persis go.mod. Paket Linux berisi server/migrator/admin/aset/konfigurasi, checksum dan policy schema; tidak ada secret. `scripts/check-deployment.py` menjalankan pemeriksaan Linux terisolasi non-root dengan Nginx/systemd/cloudflared yang tersedia; lihat docs/deployment.md. Tidak perlu full UI/app suite untuk packaging tanpa perubahan wiring runtime.

Observability Hari 25: `go test ./internal/telemetry ./internal/config ./internal/http/... ./internal/app -skip '^TestPostgres' -count=1 -timeout=60s`; izin operations: `go test ./internal/service -run '^TestOperationsAuthorizationUsesCurrentActiveOwner$' -count=1 -timeout=45s`. Test lokal mencakup health/deadline/draining, redaksi log, panic/abort/write error, counter replay/failure dan shutdown/close. Tidak membutuhkan full UI test. Metrics memakai stdlib tanpa dependency/server monitoring baru; snapshot per proses bukan laporan finansial.

Review keamanan Hari 24: semua respons memakai CSP dan header keamanan, aset publik dibatasi allowlist, body API maksimal 64 KiB dan `MaxHeaderBytes` 16 KiB. `JWT_ALGORITHM` hanya menerima HS256; origin HTTPS wajib cookie Secure di semua mode. Tracking publik dibatasi per TCP peer/proses. Detail threat model, batas bukti dan checklist rilis ada di [docs/security.md](docs/security.md#review-terarah-hari-24).

Verifikasi keamanan tanpa database: `go test ./internal/config ./internal/security ./internal/http/... ./internal/app -skip '^TestPostgres' -count=1 -timeout=60s`. Analisis area itu: `go vet ./internal/config ./internal/security ./internal/http/... ./internal/app`; integritas modul: `go mod verify`. Kontrak DOM tetap memakai `node --test scripts/frontend-contract.test.cjs`; `node scripts/pwa-browser-check.cjs` juga menguji CSP server pada fixture browser lokal. Tambahkan aset publik baru ke allowlist `internal/http/assets.go` dan ganti versi worker setiap rilis frontend.

| Kebutuhan | Perintah/status saat ini |
|---|---|
| Format semua file Go terlacak | Check non-mutating dan varian PowerShell: [docs/testing.md](docs/testing.md#perintah-tanpa-database); CI gagal bila daftar tidak kosong |
| Build seluruh package | `go build ./...` — konflik main terselesaikan; tidak menjalankan utilitas |
| Test wiring terarah tanpa PostgreSQL | `go test ./internal/http/... ./internal/app -count=1 -timeout=45s` |
| Config, DB initialization dan wiring yang berubah hari 03 | `go test ./internal/config ./internal/platform ./internal/http ./internal/http/middleware ./internal/app -count=1 -timeout=45s` |
| Use case unit/fake repository | Tanpa env test: `go test ./internal/service -count=1 -timeout=45s` — DB integration di-skip; clock/ID/token sintetis, transaction/rollback intent |
| Satu alur transaction service PostgreSQL | Isi ULAUNDRY_TEST_ADMIN_DSN pada cluster test khusus, lalu `go test ./internal/service -run '^TestPostgresPaymentUseCaseAtomicity$' -count=1 -timeout=90s -v` — upgrade 3→4, rollback payment-ledger-audit, retry/replay |
| Domain: transisi, uang, validasi dan edge cases | `go test ./internal/domain -count=1 -timeout=45s` — tanpa DB/HTTP/.env; analisis terarah `go vet ./internal/domain` |
| PostgreSQL repository terarah | Isi `ULAUNDRY_TEST_ADMIN_DSN` seperti migration test, lalu `go test ./internal/repository/... -count=1 -timeout=120s -v`; membuat/menghapus DB `ulaundry_repository_test_*`; tidak membaca `.env` |
| HTTP/middleware/wiring hari 08 | `go test ./internal/http/... ./internal/app -count=1 -timeout=45s` — success/error contract, malformed/oversized/duplicate JSON, query/path, 404/405/HEAD, CORS/JWT, panic redaction, lifecycle; tanpa DB |
| Autentikasi/session hari 09 | `go test ./internal/security ./internal/http/... ./internal/config ./internal/platform ./internal/app -count=1 -timeout=60s` — claims, cookie/CSRF/logout, rate limit dan startup; integration auth opt-in: lihat docs/security.md |
| Kontrak frontend | `node --test scripts/frontend-contract.test.cjs` — 29 test JavaScript/DOM sintetis; Node.js 18+, termasuk login/queue/staf, sesi/CSRF/expiry dan validasi/perkiraan POS; bukan pengganti browser/visual acceptance |
| Browser PWA | `node scripts/pwa-browser-check.cjs` — Node 22+ dan Edge/Chromium lokal (opsional `PWA_BROWSER`); manifest/installability, shell offline, recovery manual, API cache exclusion, update dua tab, install gagal/retry/rollback, print/mobile. Fixture loopback tanpa database; lihat [docs/pwa.md](docs/pwa.md) |
| Runner/config migration unit | `go test ./internal/config ./internal/migrate ./cmd/migrate ./migrations -count=1 -timeout=45s` (integration di-skip jika env test tidak diisi) |
| PostgreSQL migration fresh/upgrade | Isi `ULAUNDRY_TEST_ADMIN_DSN` ke database `postgres` pada **cluster test khusus**, lalu `go test ./internal/migrate -run '^TestPostgresMigrations$' -count=1 -timeout=120s -v`; membuat/menghapus DB test acak, tidak membaca `.env`; lihat [isolasi test](docs/database.md#verifikasi-terarah) |
| Static analysis seluruh repository | `go vet ./...` dengan toolchain dari `go.mod`; gate CI Hari 28 |
| Race proses/transaksi PostgreSQL | Selector terarah dan prasyarat compiler C/cluster test: [docs/testing.md](docs/testing.md#postgresql-terisolasi-dan-race-transaksi); bukti Hari 28 dicatat terpisah dari keterbatasan Windows Hari 13 |
| Payment/refund PostgreSQL | Isi DSN cluster test khusus; `go test ./internal/service -run '^TestPostgres(FinancePaymentsAndRefunds\|PaymentUseCaseAtomicity\|OrderConcurrency)$' -count=1 -timeout=120s -v` — DP, retry/concurrency, rollback, refund/pickup dan constraint; lihat docs/finance.md |
| Upgrade finansial 9→10 | Isi DSN test; `go test ./internal/migrate -run '^TestPostgresFinanceUpgrade$' -count=1 -timeout=90s -v` — history/nominal tetap, method backfill dan kegagalan atomik data invalid |
| Shift/rekonsiliasi PostgreSQL | Isi DSN cluster test khusus; `go test ./internal/service -run '^TestPostgresCashShifts$' -count=1 -timeout=120s -v` — duplicate active, association, close/replay, concurrency, izin, rollback dan WITA |
| Upgrade shift 10→11 | Isi DSN test; `go test ./internal/migrate -run '^TestPostgresShiftUpgrade$' -count=1 -timeout=60s -v` — history/nominal tetap, tidak membuat shift historis |
| Audit trail dan rollback PostgreSQL | Isi DSN test; `go test ./internal/service -run '^TestPostgresAuditTrail$' -count=1 -timeout=90s -v` — aksi sensitif, metadata/korelasi, filter/page/izin dan enam rollback; lihat [audit.md](docs/audit.md) |
| Upgrade audit 11→12 | Isi DSN test; `go test ./internal/migrate -run '^TestPostgresAuditUpgrade$' -count=1 -timeout=60s -v` — histori tetap, metadata aman, UPDATE/DELETE/TRUNCATE ditolak |
| HTTPS audit owner | Isi DSN test; `go test ./internal/http -run '^TestPostgresAuditHTTP$' -count=1 -timeout=60s -v` — sesi/izin terkini, korelasi server, projection dan metode read-only |
| Dashboard/laporan PostgreSQL | Isi DSN cluster test khusus; `go test ./internal/service -run '^TestPostgresOperationalReports$' -count=1 -timeout=90s -v` — angka/WITA/DP/refund/shift/page/izin/snapshot/overflow; lihat [reports.md](docs/reports.md) |
| HTTPS laporan dengan sesi nyata | Isi DSN test; `go test ./internal/http -run '^TestPostgresReportHTTP$' -count=1 -timeout=60s -v` — login, izin, JSON/CSV/HEAD dan formula injection |
| Focused HTTP smoke | Test router memeriksa route existing dan session/logout, auth boundary, fallback API dan aset HTML; bukan acceptance bisnis dengan DB |

Pada sandbox Windows yang membatasi penulisan cache di luar workspace, set environment berikut dalam sesi PowerShell sebelum command Go:

```powershell
$env:GOTOOLCHAIN = 'local'
$env:GOPROXY = 'off'
$env:GOCACHE = 'F:\project\ulaundry\.cache\go-build'
New-Item -ItemType Directory -Path $env:GOCACHE -Force | Out-Null
```

Path cache tersebut di luar repository `dev`; sesuaikan dengan workspace lokal. `GOPROXY=off` hanya untuk verifikasi dengan dependency yang sudah tersedia, bukan instruksi instalasi dependency baru. Unit test config memakai map sintetis; test pool/lifecycle memakai driver fake/loopback, tanpa `.env` atau PostgreSQL operasional. Hari 04 membuktikan fresh/upgrade fixture, constraint dan protokol migration pada PostgreSQL 16 terisolasi; tidak membuktikan idempotensi ledger aplikasi, skema operasional aktual, TLS production atau kesiapan produksi.

## Deployment

Target: Ubuntu, binary Go + systemd, Nginx, dan Cloudflare Tunnel lokal. [Paket dan panduan deployment](docs/deployment.md) tersedia dengan unit non-root, env privat, migration terpisah, health/restart/journal, mapping domain placeholder dan rollback binary/aset/schema. Domain/host pemilik belum ditetapkan; tidak ada deployment publik atau perubahan Cloudflare. [Runbook](docs/runbook.md) memuat penanganan gangguan. [Backup/restore](docs/backup-restore.md) tersedia dengan drill PostgreSQL 16.16 sintetis, jadwal dan retention opt-in; backup/restore produksi, storage/off-host, konfigurasi final host/proxy/Tunnel, eksekusi CI GitHub dan penerimaan produksi tetap terbuka. Palet biru dan identitas ULaundry dipertahankan.

## Akun awal dan pengelolaan staf

Tidak ada username/password bawaan atau seed akun otomatis. Command bootstrap hanya membuat **owner pertama ketika tabel domain staff benar-benar kosong**, termasuk tidak adanya akun nonaktif. Jika sudah ada staf, command menolak; bukan jalur reset/recovery atau pengganti import akun legacy. Dua bootstrap serentak hanya menghasilkan satu akun. Tidak menghapus/mengubah kasir lama atau data bisnis.

Dari PowerShell pada instalasi yang konfigurasi DB-nya sudah benar, setelah backup dan restore salinan diverifikasi untuk data existing:

```powershell
Set-Location F:\project\ulaundry\dev
go run ./cmd/migrate status
go run ./cmd/migrate up
go run ./cmd/admin bootstrap-owner -username owner -name "Nama Owner"
go run ./cmd/server
```

Password dan konfirmasi diminta melalui terminal **tanpa echo** menggunakan [x/term.ReadPassword](https://pkg.go.dev/golang.org/x/term#ReadPassword), lalu di-hash sesuai policy hari 09. Pilih password baru; jangan memakai fixture test. Tidak ada flag password plaintext, password di stdout, file credential sementara, atau akun hardcoded. Command memvalidasi password sebelum membuka DB dan menggunakan LoadDatabase dengan policy TLS/credential production yang sama; tidak memerlukan JWT/cookie secret hanya untuk bootstrap. Migration harus lengkap terlebih dahulu. Mode interaktif memerlukan terminal nyata. x/term v0.47.0 (dan x/sys transitive) ditambahkan untuk pembacaan terminal aman lintas Windows/Ubuntu, bukan framework aplikasi.

Untuk otomasi terkontrol, `-password-stdin` menerima satu baris dari pipe privat dan menolak terminal yang menampilkan input. Jangan menulis password literal dalam argumen/history/env, file sementara, atau transcript. Contoh Ubuntu dengan prompt systemd yang menyalurkan hasil langsung ke stdin binary admin:

```bash
systemd-ask-password 'Password owner baru ULaundry' | ./ulaundry-admin bootstrap-owner -username owner -name 'Nama Owner' -password-stdin
```

Jangan gunakan command itu sebagai recovery akun existing. Pada kegagalan dengan hasil jaringan tak pasti, periksa keberadaan akun sebelum mencoba lagi; bootstrap ulang tetap ditolak bila akun pertama sudah commit. Command tidak otomatis menjalankan migration, mengaktifkan server, atau mereset credential.

Setelah server dijalankan manual, masuk melalui `http://localhost:8080/login.html` sesuai PUBLIC_BASE_URL. Owner membuka `/staff.html` dari navigasi antrean untuk membuat owner/admin/cashier lain, menonaktifkan/mengaktifkan, mengganti role atau mereset password. Admin/cashier tidak dapat mengelola staf meskipun mengirim request langsung. Reset sendiri mengakhiri sesi sendiri dan memerlukan login dengan password baru. Owner tidak dapat menonaktifkan atau menurunkan role sendiri; pengalihan owner dilakukan dari owner aktif lain. Password lama/hash tidak tersedia di UI/API.

Lihat [permission matrix dan kontrak akun](docs/api.md#permission-matrix-hari-10). Konfigurasi aplikasi hanya punya policy owner saat ini; tidak membuat modul konfigurasi baru. Audit penolakan penting disimpan terpisah dari transaksi bisnis yang rollback. Migration 000006 menambah version staf, allowed audit actions dan permission denial tanpa mengganti akun/hash existing; SQL 000001–000005 tetap immutable.

Verifikasi terarah hari 10 (tidak membaca .env/test DB operasional):

```powershell
go test ./internal/service -skip '^TestPostgres' -count=1 -timeout=60s
go test ./internal/http/... ./cmd/admin ./internal/migrate -skip '^TestPostgres' -count=1 -timeout=60s
node --test scripts/frontend-contract.test.cjs
go build ./...
```

Integration khusus constraint user/role dan transaction terkait (cluster test khusus, role test dengan CREATEDB, target postgres untuk membuat/menghapus DB disposable):

```powershell
$env:ULAUNDRY_TEST_ADMIN_DSN = 'postgres://TEST_ADMIN@127.0.0.1:55439/postgres?sslmode=disable'
go test ./internal/service -run '^TestPostgresStaffAdministration$' -count=1 -timeout=90s -v
```

Bukti hari 10: permission/negative paths/rollback dan stdin command lulus; 8 test JavaScript lulus; PostgreSQL 16 membuktikan bootstrap race, upgrade 5→6 dengan akun/hash existing sintetis tetap, username/role constraints, denial audit pada pool satu koneksi, version conflict, revocation dan audit rollback. Native build/vet dan cross-build command admin Linux amd64 lulus. Prompt TTY nyata Windows/Ubuntu, browser/mobile visual dan deployment produksi belum diuji; dependency ReadPassword telah ditinjau dan jalur stdin diuji tanpa credential nyata. Tidak menjalankan full suite atau bootstrap pada akun operasional.

## Pelanggan dan tracking — hari 11

- Customer management — buka `/customers.html` setelah login untuk nama, kontak/alamat/catatan opsional, pencarian, edit dengan version, riwayat order, struk internal dan rotasi tautan tracking. Tidak ada field identitas tambahan yang diwajibkan.
- Privasi — `/tracking.html#TOKEN` hanya menampilkan kode/status/estimasi/pesan; token crypto/rand 256 bit di-hash SHA-256 pada DB, unik, berlaku 90 hari dan dapat diganti staf. ID order tidak menjadi credential publik. Struk tetap privat. Baca [privacy.md](docs/privacy.md) dan [API](docs/api.md).
- Migration — jalankan prosedur migrator existing sampai 000007 pada deployment yang terkontrol; tidak ada import/merge/delete data operasional otomatis. Token existing mendapat grace 90 hari sejak migration. Writer schema 6 tidak kompatibel; rollback memakai forward fix, bukan menghapus kolom/audit/expiry.

Verifikasi terarah (dari root repo, tidak menjalankan full suite):

```powershell
# Gunakan cache workspace bila cache Go profil Windows tidak dapat ditulis.
$env:GOCACHE = 'F:\project\ulaundry\.cache\go-build'
go test ./internal/domain ./internal/platform ./internal/service ./internal/http/... ./internal/migrate -run 'TestTracking|TestCustomer|TestCreateOrder|TestServiceFailuresAreRedactedAndReceiptIsEscaped|TestExistingRoutes|TestCatalog$' -count=1 -timeout=60s
node --test scripts/frontend-contract.test.cjs
# Hanya cluster test khusus; helper membuat/menghapus DB disposable.
$env:ULAUNDRY_TEST_ADMIN_DSN = 'postgres://TEST_ADMIN@127.0.0.1:55441/postgres?sslmode=disable'
go test ./internal/service ./internal/repository/postgres -run '^TestPostgres(CustomerPrivacy|TrackingRepositoryConstraints)$' -count=1 -timeout=90s -v
go build ./...
```

Batas bukti: UI memakai test DOM sintetis; browser Android/printer/konfigurasi proxy produksi belum diverifikasi. Jangan mencatat path token pada proxy/Cloudflare/analytics. Lihat [laporan hari 11](docs/progress/day-11.md).

## Layanan dan harga hari 12 — Tindakan — Hasil

- Pengelolaan — `/services.html` tersedia dari antrean untuk owner/admin: kg/item, harga rupiah, durasi menit, status aktif, urutan dan histori. Harga harus eksplisit; Rp0 sah. Cashier membaca daftar aktif melalui API. Semua total order dihitung server dan disimpan sebagai snapshot.
- Schema — migration 000008 menambah display_order dan service_revisions append-only, termasuk baseline nilai existing. Runner saat ini menerapkan hingga versi 11; compatibility/rollback mengikuti [database.md](docs/database.md). Tidak ada data contoh dalam migration.
- Demo — pada database disposable kosong berakhiran `_demo` yang sudah dimigrasi: `psql -v ON_ERROR_STOP=1 -d ulaundry_demo -f scripts/catalog-demo.sql` (atur koneksi ke cluster pengembangan). Hanya tiga layanan sintetis dan revisi; tanpa akun atau data pribadi. Pemanggilan ulang ditolak, bukan overwrite. Bootstrap owner tetap command terpisah.
- Verifikasi terarah — command berikut tidak menjalankan test auth; bukti dan batas verifikasi di [laporan hari 12](docs/progress/day-12.md).

```powershell
$env:GOCACHE = 'F:\project\ulaundry\.cache\go-build'
go test ./internal/domain ./internal/service ./internal/http/handler ./internal/migrate -run 'TestCatalog|TestLineCalculation|TestQuantityAndMoneyFailures|TestWeightAgainstExactArithmetic|TestOrderTotalsAndSnapshots|TestOrderValidation|TestCreateOrder' -count=1 -timeout=60s
node --test --test-name-pattern=catalog scripts/frontend-contract.test.cjs
# Hanya cluster test khusus; helper membuat/menghapus database disposable.
$env:ULAUNDRY_TEST_ADMIN_DSN = 'postgres://TEST_ADMIN@127.0.0.1:55443/postgres?sslmode=disable'
go test ./internal/service -run '^TestPostgresCatalog' -count=1 -timeout=120s -v
go vet ./internal/domain ./internal/service ./internal/repository/postgres ./internal/http/dto ./internal/http/handler
go build ./cmd/server ./cmd/migrate
```

## Workflow dan concurrency hari 13

Create/status/cancel wajib `Idempotency-Key`. Retry memakai key, actor dan payload semula; replay mengembalikan order terkini, applied_version dan replayed tanpa mengulang transaksi/audit. Tracking token hanya diberikan pada create pertama; gunakan rotasi tracking privat bila respons pertama hilang. Stale version mendapat 409; baca ulang dan tinjau intent sebelum mengirim key/versi baru. Kontrak dan contoh ada di [API](docs/api.md#command-order-dan-riwayat-hari-13).

Schema 9 menyimpan processing_at, histori status dan receipt command; data lama mendapat baseline tanpa mengarang waktu processing. Status/payment/refund menggunakan lock order yang sama. Backup/restore salinan dan penghentian writer tetap wajib sebelum upgrade nyata; compatibility/rollback kini mengikuti schema 11 di [database.md](docs/database.md). Kedua seed demo mengikuti guard versi 11. Hari 15 tersedia; tahap berikutnya Hari 16, dashboard dan laporan. Belum rilis produksi.

```powershell
go test ./internal/domain ./internal/service ./internal/http/... ./internal/migrate -skip '^TestPostgres' -count=1 -timeout=60s
# DSN eksplisit cluster test khusus, bukan DB operasional; helper membersihkan DB disposable.
$env:ULAUNDRY_TEST_ADMIN_DSN = 'postgres://TEST_ADMIN@127.0.0.1:55445/postgres?sslmode=disable'
go test ./internal/service -run '^TestPostgres(OrderConcurrency|PaymentUseCaseAtomicity|Catalog.*)$' -count=1 -timeout=120s -v
go test ./internal/migrate -run '^TestPostgres(Migrations|OrderWorkflowUpgrade)$' -count=1 -timeout=120s -v
go test ./internal/repository/postgres -run '^TestPostgresRepositories$' -count=1 -timeout=120s -v
go vet ./internal/domain ./internal/service ./internal/repository/... ./internal/http/... ./internal/migrate
go build ./cmd/server ./cmd/migrate
# Opsional pada host dengan compiler C yang mendukung race, DSN test tetap diisi:
go test -race ./internal/service -run '^TestPostgresOrderConcurrency$' -count=1 -timeout=120s -v
```

Hasil dan batas verifikasi aktual ada di [laporan hari 13](docs/progress/day-13.md). Race belum terverifikasi karena gcc tidak tersedia pada sesi Windows ini; UI/printer/deployment tidak diuji pada tahap backend ini.

## Verifikasi antrean/receipt Hari 21

Perintah frontend tetap satu script resmi; gunakan filter untuk scope antrean. PostgreSQL wajib cluster test khusus dan helper DB disposable. Perintah HTTP/PostgreSQL terarah serta checklist browser/print tercantum di [docs/ui.md](docs/ui.md); jangan menjalankan full suite untuk perubahan visual saja.

```powershell
node --test --test-name-pattern=queue scripts/frontend-contract.test.cjs
# Dengan ULAUNDRY_TEST_ADMIN_DSN eksplisit pada cluster test khusus:
go test ./internal/service -run '^TestPostgres(QueueSearch|OrderConcurrency|FinancePaymentsAndRefunds)$' -count=1 -timeout=120s -v
```
