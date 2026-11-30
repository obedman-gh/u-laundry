# Pengujian dan quality gates

Perintah di dokumen ini dan [workflow CI](../.github/workflows/ci.yml) adalah acuan saat ini, dijalankan dari root repository `dev`. Catatan harian di README/progress adalah bukti pada tanggal masing-masing. Gunakan test sesuai risiko perubahan; full suite berikut dipakai CI dan persiapan release, bukan kewajiban untuk setiap edit dokumentasi/CSS.

## Gate CI

CI berjalan pada setiap pull request, push ke `main`, dan pemanggilan manual. Dua job Ubuntu 24.04 memakai versi Go dari `go.mod`, tanpa matrix OS/versi tambahan. Tidak menjalankan server operasional, deployment, seed demo nyata atau packaging frontend/PWA.

| Check | Gate wajib | Batas bukti |
|---|---|---|
| `Go checks` | Semua file Go terlacak terformat; download/verify modul; build dan `go vet ./...`; seluruh test selain `TestPostgres`; race pada security, telemetry, app dan middleware | Tidak membutuhkan DB, `.env`, akun atau signing key nyata |
| `PostgreSQL integration` | Seluruh `TestPostgres` pada migrate, repository/postgres, service dan HTTP; race order/payment/refund/shift; hasil JSON wajib membuktikan test dijalankan dan lulus tanpa skip | PostgreSQL major 16, fixture sintetis, database disposable, bukan DB produksi |
| Coverage | Profil, detail per fungsi dan HTML di artifact `coverage-unit` dan `coverage-postgres`, total di job summary, retensi 7 hari | Persentase informasi; tidak ada minimum coverage, upload ke layanan eksternal, atau badge persentase yang diasumsikan |

Build/vet/test/race, error cleanup dan skip integration menyebabkan job gagal; pipeline Bash memakai `-e -o pipefail` agar `tee` tidak menyembunyikan kegagalan Go. `scripts/check-postgres-tests.py` juga menolak JSON kosong/tidak lengkap, kegagalan package, skip subtest, package wajib yang hilang dan ketiga test race wajib yang hilang. Coverage tidak dapat menggantikan assertion bisnis, concurrency atau negative security tests. Jangan menambah test dangkal untuk menaikkan angka.

Untuk branch protection/ruleset, gunakan nama check **Go checks** dan **PostgreSQL integration** setelah run pertama tersedia. Workflow tidak mengubah setting GitHub; required checks/ruleset belum diaktifkan oleh pekerjaan ini. Tidak ada path filter yang dapat membuat required check menggantung. Batas job 15/20 menit dan pembatalan run lama pada ref yang sama membatasi biaya.

## Perintah tanpa database

Go sesuai `go.mod`; Linux race memerlukan compiler C dan `CGO_ENABLED=1`. Python 3 stdlib hanya dipakai memeriksa JSON integration. Tidak menambah dependency aplikasi atau linter eksternal; `go vet` mengikuti toolchain yang sama dengan build.

```bash
export GOTOOLCHAIN=local GOFLAGS=-mod=readonly
export ULAUNDRY_TEST_ADMIN_DSN=''
go mod download
go mod verify
# Check saja; exit nonzero bila ada file tidak terformat.
unformatted=$(git ls-files -z '*.go' | xargs -0 gofmt -l)
if [ -n "$unformatted" ]; then printf '%s\n' "$unformatted"; exit 1; fi
go build ./...
go vet ./...
python3 -m unittest discover -s scripts -p '*_test.py'
mkdir -p ci-results
go test ./... -skip '^TestPostgres' -count=1 -timeout=120s -covermode=atomic -coverprofile=ci-results/unit.out
CGO_ENABLED=1 go test -race ./internal/security ./internal/telemetry ./internal/app ./internal/http/middleware -count=1 -timeout=180s
go tool cover -func=ci-results/unit.out
go tool cover -html=ci-results/unit.out -o ci-results/unit.html
```

PowerShell memakai perintah Go yang sama. Set `$env:GOTOOLCHAIN='local'`, `$env:GOFLAGS='-mod=readonly'` dan `$env:ULAUNDRY_TEST_ADMIN_DSN=''`; buat folder dengan `New-Item -ItemType Directory -Force ci-results`. Untuk check format: `$files = git ls-files '*.go'; $unformatted = gofmt -l $files; if ($LASTEXITCODE -ne 0 -or $unformatted) { throw "Format Go belum sesuai: $unformatted" }`. **Kutip argumen flag yang memuat path/titik**, misalnya `'-coverprofile=ci-results/unit.out'` dan `'-func=ci-results/unit.out'`, agar parser PowerShell tidak memecah argumen. Periksa `$LASTEXITCODE` setiap command; pipeline PowerShell tidak memiliki semantik Bash pipefail. Windows tanpa compiler C memakai WSL/Linux untuk race; jangan mengganti race dengan test biasa lalu menyebutnya lulus.

Sandbox lokal dapat memakai `$env:GOCACHE='F:\project\ulaundry\.cache\go-build'`. `GOPROXY=off` hanya jika dependency sudah tersedia. CI mengunduh dependency publik dan tidak memakai `.env` pengembang.

Test terarah tetap sederhana: `go test ./internal/domain -count=1 -timeout=60s` untuk aturan uang/status, atau `go test ./internal/http/handler ./internal/http/middleware -count=1 -timeout=60s` untuk boundary HTTP. Nama semua test yang membuka PostgreSQL harus diawali `TestPostgres`; tempatkan test DB baru pada salah satu empat package integration atau perbarui selector workflow dan dokumentasi ini. Jangan membuka DB dari unit test.

## PostgreSQL terisolasi dan race transaksi

Service PostgreSQL hanya ada pada job `PostgreSQL integration`. Credential `ulaundry_ci`/`ci-fixture-only` di YAML adalah fixture publik khusus container ephemeral. Port runner loopback, `sslmode=disable` hanya untuk fixture. Tidak ada repository/environment secret, credential Tunnel, JWT/cookie produksi, atau data pribadi yang diperlukan. Test auth membuat key/password dan server HTTPS loopback sendiri.

Helper `internal/testutil.Postgres` dan fixture migration hanya menerima `ULAUNDRY_TEST_ADMIN_DSN` eksplisit ke database admin `postgres`; tidak membaca `.env` atau `DB_*`. Keduanya membuat database acak `ulaundry_repository_test_*` / `ulaundry_migration_test_*`, menjalankan migration resmi, menutup koneksi lalu menghapus hanya DB yang dibuat. Fixture demo memakai suffix `_demo` terkontrol. Cleanup error adalah kegagalan test. Service dihancurkan bersama runner meskipun job dibatalkan; bukan alasan memakai cluster bersama.

Untuk lokal, siapkan **cluster test khusus baru**, bukan database operasional/VM bersama. Role harus bisa CREATE/DROP database fixture. Contoh berikut mengasumsikan cluster disposable di loopback port 55458 dengan credential fixture yang sama; ganti hanya sesuai cluster test milik sesi tersebut:

```bash
set -euo pipefail
export GOTOOLCHAIN=local GOFLAGS=-mod=readonly
export ULAUNDRY_TEST_ADMIN_DSN='postgres://ulaundry_ci:ci-fixture-only@127.0.0.1:55458/postgres?sslmode=disable'
test -n "$ULAUNDRY_TEST_ADMIN_DSN"
mkdir -p ci-results
go test ./internal/migrate ./internal/repository/postgres ./internal/service ./internal/http -run '^TestPostgres' -p=1 -count=1 -timeout=300s -coverpkg=./internal/... -covermode=atomic -coverprofile=ci-results/postgres.out -json | tee ci-results/postgres.json
python3 scripts/check-postgres-tests.py ci-results/postgres.json ulaundry/internal/migrate ulaundry/internal/repository/postgres ulaundry/internal/service ulaundry/internal/http
CGO_ENABLED=1 go test -race ./internal/service -run '^TestPostgres(OrderConcurrency|FinancePaymentsAndRefunds|CashShifts)$' -count=1 -timeout=300s -json | tee ci-results/postgres-race.json
python3 scripts/check-postgres-tests.py ci-results/postgres-race.json ulaundry/internal/service:TestPostgresOrderConcurrency ulaundry/internal/service:TestPostgresFinancePaymentsAndRefunds ulaundry/internal/service:TestPostgresCashShifts
go tool cover -func=ci-results/postgres.out
go tool cover -html=ci-results/postgres.out -o ci-results/postgres.html
```

`-p=1` membatasi package DB yang berjalan bersamaan agar migration/CREATE DATABASE tidak saling membebani runner. Goroutine concurrency di dalam test tetap aktif. `-count=1` menonaktifkan cache hasil test. Integration mencakup fresh/upgrade, history/checksum/rollback migration, constraint, payment-ledger-audit atomik/idempotent, izin/sesi dan projection HTTP nyata. Race proses memeriksa limiter, registry/counter, shutdown dan middleware; race DB dipusatkan pada order/status-versus-payment, DP/replay/refund-versus-pickup dan shift close/mutation. Test DB lain tetap berjalan biasa; race detector tidak membuktikan serialisasi SQL sehingga assertion saldo/jumlah ledger/version/rollback tetap diperlukan.

Profil unit mencakup package yang diuji lewat `./...`; profil PostgreSQL menginstrumentasi `./internal/...` termasuk jalur lintas HTTP/service/repository. Denominator berbeda: jangan menjumlahkan/rata-rata persentasenya atau menyebutnya coverage E2E. File `ci-results/` diabaikan Git; jangan memasukkan dump atau data nyata ke artifact.

Baseline lokal 30 November 2026: unit/HTTP **55,2%**, PostgreSQL/internal **59,5%**; 21 test PostgreSQL tingkat atas lulus (migration 5, repository 2, service 11, HTTP 3), ditambah tiga test transaksi dengan race dan empat package race proses. Angka ini belum hasil Actions remote. Unit memakai instrumentasi package masing-masing; fungsi lintas package seperti DTO/handler dapat tercatat nol walaupun dipanggil test router. Nol bukan otomatis gap assertion; tinjau test pemanggil sebelum memutuskan prioritas.

## Keamanan workflow dan cache

Workflow memakai `pull_request`, bukan `pull_request_target`, token `contents: read`, checkout tanpa credential persisten dan action dipin ke full commit SHA. Versi yang dipakai ditelusuri ke rilis resmi [checkout v7.0.1](https://github.com/actions/checkout/releases/tag/v7.0.1), [setup-go v7.1.0](https://github.com/actions/setup-go/releases/tag/v7.1.0) dan [upload-artifact v7.0.2](https://github.com/actions/upload-artifact/releases/tag/v7.0.2), seluruhnya runtime Node 24 pada hosted runner. Pembaruan action harus mereview sumber dan memperbarui SHA/comment bersama-sama.

Cache bawaan [setup-go](https://github.com/actions/setup-go#caching-dependency-files-and-build-outputs) memakai OS/arsitektur/toolchain dan hash `go.sum`; hanya cache modul dan Go build, bukan `.env`, database, credential atau artifact release. `go mod verify` dijalankan setelah restore/download dan `-mod=readonly` mencegah perbaikan dependency diam-diam. Cache dapat dibaca pekerjaan PR: jangan menyimpan secret di dalamnya. Image `postgres:16` mengikuti patch major 16; perubahan image/toolchain tetap membutuhkan run ulang, bukan klaim reproduksi bit-identik.

## Gap critical path dan gate release

Coverage per fungsi harus dibaca bersama bukti assertion. Prioritas berikut tetap terbuka meskipun kedua job hijau:

- Penerimaan satu alur lengkap browser → cookie/CSRF → customer/layanan → create/status → payment retry dengan key identik → receipt/tracking → shift/report pada DB nyata belum digabung sebagai acceptance tunggal. Test unit, HTTP integration dan concurrency memberi bukti per batas, bukan bukti seluruh UI. Jadikan focused acceptance Hari 29/release gate.
- Test PostgreSQL memakai role fixture pemilik DB, termasuk superuser service default. Grant role runtime non-superuser, TLS DB, proxy/Tunnel, HTTPS/cookie/origin produksi dan revocation melalui jalur deployment nyata belum dibuktikan oleh CI ini. Verifikasi pada lingkungan staging terisolasi sebelum rilis.
- Entry point `cmd/server`/`cmd/migrate`, utilitas `cmd/legacy` dan jalur subprocess release tidak otomatis teruji karena build sukses. Jangan menambah test peluncuran kosong; gunakan startup fail-closed, artifact Linux, migration fresh/upgrade, health/drain dan smoke acceptance pada paket rilis yang sebenarnya. Legacy bukan jalur setup produksi.
- Race hanya mengamati eksekusi yang diuji; belum seluruh bootstrap/catalog/privacy concurrency dijalankan dengan race. Perluas selector bila area itu berubah atau bukti race relevan diperlukan. Test concurrency PostgreSQL biasa tetap menjadi gate pada semua alur tersebut.
- Failure jaringan/commit tak pasti, restart proses, failover, ukuran data/lock duration, restore volume nyata dan pemulihan draft kasir setelah reload memerlukan drill operasional; coverage baris bukan bukti recovery atau kapasitas.
- CI tidak mengemas frontend/PWA sehingga tidak menambah browser suite. Perubahan aset/worker tetap memakai `node --test scripts/frontend-contract.test.cjs` dan focused `node scripts/pwa-browser-check.cjs` sesuai [PWA](pwa.md); bila packaging frontend ditambahkan, sertakan gate browser/asset/release terkait. Android fisik, offline OS, printer thermal dan konfigurasi proxy produksi tetap penerimaan tersendiri.

Sebelum produksi, jalankan [checklist deployment](deployment.md), [backup/restore drill](backup-restore.md) dan acceptance terarah satu kali pada commit/artifact/schema yang akan dirilis. CI lokal/remote hijau tidak menyatakan aplikasi layak produksi. Hasil baseline nyata dan batas verifikasi Hari 28 dicatat di [laporan Hari 28](progress/day-28.md).
