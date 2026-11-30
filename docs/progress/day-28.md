# Laporan Hari 28 — GitHub Actions CI Proporsional

## Tindakan — Hasil

- CI — dua job `Go checks` dan `PostgreSQL integration` tersedia untuk PR, push main dan manual; format semua Go terlacak, build, vet, unit/HTTP serta integration menjadi gate terpisah. Service PostgreSQL 16 hanya pada job DB, tanpa secret produksi atau frontend packaging.
- Race detector — empat package proses bersama dan tiga alur order/payment/refund/shift diperiksa; seluruh integration lain tetap berjalan tanpa biaya race global.
- Isolasi dan keamanan — fixture sintetis, database acak dengan cleanup, DSN eksplisit, token read-only, checkout tanpa credential persisten, action Node 24 dengan full SHA terverifikasi dan cache Go berbasis go.sum tersedia; tidak mengubah konfigurasi/DB operasional.
- Quality gates — guard JSON menolak test kosong, tidak lengkap, gagal, skip subtest dan selector wajib hilang. Coverage berupa profil, detail fungsi, HTML dan job summary dengan artifact tujuh hari; tanpa threshold/badge persentase atau test tambahan untuk mengejar angka.

## Verifikasi

- Windows Go 1.27.3 — `go mod verify`, build, vet dan unit/HTTP seluruh repository lulus; profil coverage unit 55,2%. Argumen path coverage PowerShell dikutip sesuai dokumentasi.
- Linux WSL Ubuntu, non-root, Go 1.27.4 dan PostgreSQL 16 — seluruh blok command `run` workflow dijalankan lokal menggunakan cache dependency offline; format, download/verify modul, build, vet, unit/HTTP, report teks/HTML dan race empat package lulus. CI remote memilih Go 1.27.3 dari go.mod; patch Linux lokal berbeda satu versi.
- PostgreSQL — 21 test tingkat atas lulus tanpa skip: migration 5, repository 2, service 11, HTTP 3. Profil internal 59,5%; tidak dijumlahkan dengan unit karena denominator berbeda.
- Race transaksi — `TestPostgresOrderConcurrency`, `TestPostgresFinancePaymentsAndRefunds` dan `TestPostgresCashShifts` lulus, termasuk assertion concurrency/idempotency yang sudah ada. Cluster baru loopback memakai direktori privat sementara; tersisa nol DB test sebelum cluster dihentikan dan fixture dibersihkan.
- Guard CI — dua unittest dengan 12 skenario positif/negatif lulus pada Windows/Linux; mencakup skip subtest, package/test wajib hilang, failure dan output terputus.
- Workflow — actionlint 1.7.7 lulus pada YAML final; executable dari rilis resmi dengan checksum SHA-256 diperiksa. Input action/SHA diverifikasi terhadap sumber resmi checkout 7.0.1, setup-go 7.1.0 dan upload-artifact 7.0.2.
- Dokumentasi dan repository — tautan lokal, format laporan, Git diff/status dan whitespace diperiksa. Tidak menjalankan browser suite karena tidak mengemas/mengubah frontend/PWA; tidak melakukan commit, push atau menjalankan workflow GitHub remote.

## Perubahan Penting

- `.github/workflows/ci.yml` — dua job, service DB terisolasi, fail-fast/pipefail, race terarah, coverage dan cache dependency.
- `scripts/check-postgres-tests.py`, `scripts/check_postgres_tests_test.py` — pemeriksaan hasil integration dan regression test terhadap false green.
- `.gitignore` — hasil test lokal/CI diabaikan; tidak menyimpan binary, report atau fixture DB ke Git.
- README dan `docs/testing.md` — badge menuju workflow yang sudah tersedia, perintah authoritative Linux/PowerShell, quality gates, baseline coverage dan gap critical path; laporan ini mencatat hasil Hari 28.

## Risiko atau Sisa Pekerjaan

- Checkout/setup-go/cache/artifact upload pada hosted Actions dan service container belum dieksekusi remote; perlu push terotorisasi dan run pertama. Required checks `Go checks` dan `PostgreSQL integration` belum diaktifkan pada ruleset repository.
- Acceptance browser → API → PostgreSQL satu alur, role runtime non-superuser, startup/paket rilis nyata, TLS/proxy/Tunnel dan recovery/volume produksi tetap gate rilis. Daftar gap beserta batas coverage/race ada di `docs/testing.md`; CI hijau tidak menyatakan siap produksi.
