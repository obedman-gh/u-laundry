# ULaundry POS

[![CI](https://github.com/obedman-gh/u-laundry/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/obedman-gh/u-laundry/actions/workflows/ci.yml)

Aplikasi operasional laundry Perumahan Viola. Kasir mengelola pelanggan, pesanan, pembayaran manual, struk dan shift. Owner mengelola staf dan audit. Owner dan admin mengelola katalog, refund dan laporan. Pelanggan dapat melihat progres dengan tautan tracking.

Go `net/http` melayani API dan aset HTML/CSS/JavaScript dari origin yang sama. PostgreSQL menyimpan data domain, sesi, buku kas, dan audit. Lihat [arsitektur](docs/architecture.md) dan [bukti release candidate](docs/progress/day-29.md).

## Setup lokal dari clone

Gunakan Git, Go **1.27.3** sesuai `go.mod`, serta server dan client PostgreSQL **16**. Node.js 22+ diperlukan untuk pemeriksaan frontend terarah. Jalankan perintah dari root checkout. Contoh Windows PowerShell:

```powershell
git clone https://github.com/obedman-gh/u-laundry.git
cd u-laundry
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
go mod download
```

Di Ubuntu, salin konfigurasi dengan `test -e .env || cp .env.example .env`. Di PostgreSQL pengembangan, buka `psql -X -h 127.0.0.1 -U postgres -d postgres` dengan akun DBA setempat. Untuk instalasi baru, buat role dan database lokal berikut. Perintah `\password` meminta kata sandi tanpa menaruhnya dalam SQL atau riwayat shell.

```sql
CREATE ROLE ulaundry LOGIN;
\password ulaundry
CREATE DATABASE ulaundry_dev OWNER ulaundry;
```

Edit `.env` secara privat. Isi `DB_PASS` dan sesuaikan `DB_HOST`, `DB_PORT`, `DB_USER` dan `DB_NAME`. Gunakan database pengembangan kosong atau VM yang memang disiapkan untuk pengembangan. Isi `JWT_SECRET` dan `COOKIE_SECRET` dengan dua nilai acak independen, masing-masing minimal 32 byte. Buat keduanya dengan generator password kriptografis. `DB_DSN` adalah alternatif komponen `DB_*`; hapus setting komponen koneksi bila menggunakan DSN. Environment proses mengungguli file `.env`. Daftar setting dan kebijakan production ada di [.env.example](.env.example).

```powershell
go run ./cmd/migrate status
go run ./cmd/migrate up
go run ./cmd/migrate status
go run ./cmd/admin bootstrap-owner -username owner_lokal -name "Owner Lokal"
go run ./cmd/server
```

Lanjut hanya jika tiap perintah berhasil. Setelah `up`, semua versi 000001–000012 harus `applied`. Bootstrap hanya berlaku pada tabel staf kosong dan meminta dua kali input kata sandi tersembunyi. Owner membuat staf berikutnya di menu **Staf**. Akses [halaman login lokal](http://localhost:8080/login.html) dengan origin yang sama seperti `PUBLIC_BASE_URL`. Server membutuhkan katalog migrasi yang cocok dan seluruh aset publik di `STATIC_DIR`. Uji cepat dengan owner: buat layanan aktif di **Layanan**, buka **Pesanan Baru**, lalu buat pelanggan dan order.

Untuk acceptance terisolasi dengan contoh layanan, akun dan angka rekonsiliasi, gunakan [fixture release](docs/release-checklist.md#fixture-acceptance). Untuk DB berisi data lama, ikuti [preflight dan cutover](docs/database.md#preflight-dan-upgrade-data-lama). Migration mempertahankan tabel lama dan instalasi baru memakai tabel domain. Pemindahan akun/order/buku kas legacy memerlukan mapping dan rekonsiliasi khusus.

## Test terarah dan build

```powershell
go build ./...
go test ./internal/domain -count=1 -timeout=60s
go test ./internal/http/handler ./internal/http/middleware -count=1 -timeout=60s
```

Pilih paket sesuai area yang berubah. [Panduan pengujian](docs/testing.md) memuat pemeriksaan format, suite CI, PostgreSQL terisolasi, race detector dan verifikasi frontend. [Checklist release](docs/release-checklist.md) memuat verifikasi fresh/upgrade, alur browser dan bukti rilis.

## Deployment Ubuntu

Di checkout bersih, buat paket Linux dengan versi baru dan arsitektur host. Contoh:

```powershell
go run ./cmd/release -version 2026.12.03-r1 -arch amd64 -out ../.cache/releases
```

Paket berisi tiga binary, aset, checksum, metadata, katalog SQL untuk recovery, serta template operasi. Ikuti [deployment dan rollback](docs/deployment.md) untuk memverifikasi paket, menyiapkan DB TLS dan role terpisah, memasang systemd, menjalankan migrasi sebelum startup, serta menguji Nginx dan Cloudflare Tunnel. [Backup/restore](docs/backup-restore.md) dan [runbook](docs/runbook.md) memuat drill pemulihan dan penanganan insiden. Aktivasi produksi mengikuti keputusan owner dan bukti staging.

## Referensi

| Kebutuhan | Dokumen |
|---|---|
| Kontrak dan izin | [API](docs/api.md), [keamanan](docs/security.md), [privasi](docs/privacy.md), [audit](docs/audit.md) |
| Operasional | [Aturan bisnis](docs/business-rules.md), [keuangan dan shift](docs/finance.md), [laporan](docs/reports.md), [UI](docs/ui.md), [PWA](docs/pwa.md) |
| Rilis | [Kriteria penerimaan](docs/acceptance-criteria.md), [checklist](docs/release-checklist.md), [production readiness](docs/production-readiness.md), [release report](RELEASE_REPORT.md), [changelog](CHANGELOG.md) |
