# Laporan Hari 29 — Audit dan Release Candidate

## Tindakan — Hasil

- Audit AC01–AC18, dokumentasi, dan laporan Hari 01–28 — setup, izin, alur uang, operasi, dan ketentuan penerimaan dicocokkan dengan kode dan hasil terisolasi. Hasil per kriteria dan batas penggunaan tercatat di bawah.
- Startup dan setup — server menolak aset tidak lengkap atau histori skema yang belum cocok sebelum membuka listener. Bootstrap owner memakai pemeriksaan skema yang sama. Command kasir legacy berkredensial tetap keluar tanpa membuka DB.
- Hak database — paket menyediakan grant untuk `ulaundry_app` terpisah dari pemilik skema. Role runtime dapat menjalankan alur kasir/owner dan tidak memiliki izin CREATE schema, mutasi histori migrasi, atau mutasi ledger/audit.
- Paket dan dokumentasi — paket Linux memuat katalog 000001–000012, grant, helper dan template backup, changelog serta panduan operasi. README mencakup clone, setup, migrasi, bootstrap, run, test, build, dan deployment. Fixture memakai dua layanan aktif, satu nonaktif, dan data transaksi sintetis.

## Verifikasi

- Windows Go 1.27.3 — format Go, `go mod verify`, `go build ./...`, `go vet ./...`, dan suite non-PostgreSQL lulus. Command kasir legacy diverifikasi keluar dengan kode 1 dan petunjuk bootstrap owner.
- PostgreSQL 16.14 terisolasi — 21 test tingkat atas pada migration, repository, service, dan HTTP lulus tanpa skip. Fresh, up berulang, upgrade skema lama serta incremental hingga 12, checksum, data/nominal historis, rollback dan constraint diperiksa. CLI fresh mencapai 12 versi applied dan bootstrap akun pertama berhasil.
- WSL Go 1.27.4 dengan GCC — race security, telemetry, app dan middleware lulus. Tiga test PostgreSQL race order, payment/refund dan shift lulus tanpa skip di PostgreSQL 16.16. Nol database test acak tersisa setelah race.
- Edge headless 1280/390 px dan PostgreSQL nyata — login owner, pembuatan kasir, izin negatif, login kasir, buka shift, buat pelanggan/order, transisi, penolakan pickup belum lunas, pembayaran, struk/print PDF 58/80 mm, tracking publik, tutup shift, laporan owner, dan audit lulus. Pembayaran Rp10.000 menghasilkan 201, lalu retry UI setelah respons pertama ditahan menghasilkan 200 dengan key/body/receipt identik dan satu posting. Order Rp37.500, dua posting total, kas fisik Rp60.000, selisih Rp0. Route struk tanpa sesi memberi 401. Tracking mengembalikan hanya empat field publik.
- PWA Edge — suite fixture lulus untuk CSP, installability browser, cache sembilan aset, kegagalan jaringan tanpa replay, pembaruan dua tab, aktivasi/reload manual, dan rollback worker. Pemeriksaan prompt sintetis dijalankan dalam satu evaluasi agar event browser tidak menyela assertion.
- Paket lokal Linux amd64 dari basis `d725d36` dengan perubahan Hari 29, `dirty=true` — checksum arsip/payload dan metadata skema 12 lulus. Migrator, admin, dan server dari paket berjalan non-root di WSL. Smoke mengecek aset/worker, health, sesi dan privasi. Saat DB dihentikan ready=503 dan live=200, lalu SIGTERM berakhir dengan exit 0.
- Recovery terisolasi — dump/restore DB acceptance mencocokkan satu order, dua payment dan ledger, Rp37.500, satu shift tertutup, dan checksum/history 12 migration. Helper Linux memverifikasi 21 tabel dan restore baru yang mempertahankan payment/refund/ledger/audit/sequence. Guard checksum, target existing, passfile dan retention juga lulus.
- Bukti kriteria — **Verified pada fixture lokal** untuk AC01 setup/fresh/upgrade, AC02 config/lifecycle, AC03 sesi, AC04 izin, AC05 privasi, AC06 katalog, AC07 order, AC08 status/versi, AC09 uang, AC10 shift, AC11 laporan, AC12 audit, AC13 HTTP/DB, serta AC14 frontend/CSP. AC15, AC16, AC17 dan AC18 memiliki bukti lokal di atas dan masih **Not Verified** untuk gate target. Keputusan **Accepted Risk** menunggu pemilik.

## Perubahan Penting

- `cmd/server`, `cmd/admin`, `internal/migrate`, dan `internal/http/assets.go` — validasi startup dengan katalog/checksum dan daftar aset publik yang sama dengan router.
- `deploy/runtime-grants.sql` dan `cmd/release` — DML runtime terbatas, policy skema tepat 12, serta berkas instalasi dan recovery di paket.
- `README.md`, `CHANGELOG.md`, dan `docs/release-checklist.md` — setup, fixture, checklist, dan gate operasional dengan rujukan ke dokumentasi teknis.

## Risiko atau Sisa Pekerjaan

- **AC15–AC16 — Not Verified.** Penerimaan owner/admin/cashier di staging, identitas/kontak final struk, perangkat Android fisik, pemasangan PWA OS, dan printer thermal 58/80 mm masih perlu pemeriksaan.
- **AC17 — Not Verified.** Domain, UID/systemd dan restart, TLS PostgreSQL, HTTPS/cookie, Nginx/Cloudflare Tunnel/cache, backup terjadwal/terenkripsi off-host, RPO/RTO terukur dan rollback di infrastruktur pemilik belum dibuktikan. Aktivasi publik memerlukan otorisasi.
- **AC18 — Not Verified.** Candidate bersih dari commit yang direview dan CI GitHub hosted belum diverifikasi. Gate rilis serta kebijakan operasional membutuhkan persetujuan pemilik.
- **Data legacy.** Migrasi fixture mempertahankan data lama. Jika bisnis beralih dari DB legacy, mapping/import akun/order/ledger, rehearsal pada salinan, rekonsiliasi dan satu writer perlu diselesaikan sebelum cutover.
