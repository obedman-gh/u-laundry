# Production readiness ULaundry

**Keputusan 3 Desember 2026 WITA — NO-GO produksi.** RC3 tersedia untuk acceptance terisolasi. Deploy publik menunggu gate target dan otorisasi pemilik.

| Metadata | Nilai |
|---|---|
| Artifact | `ulaundry-2026.12.03-rc3-linux-amd64.tar.gz` |
| Commit dan build | `56b7eff8360791d9a1082877417bd7f57a7caf20`, `dirty=false`, Go 1.27.3, Linux amd64 |
| SHA-256 arsip | `70fca2d86462ec89e180ac0fd566965a26897f79e6f7e7fd3e1a27b9c5f67134` |
| Skema dan worker | Katalog 000001–000012, policy 12..12, worker `release-2026.12.03-rc3` |
| Identitas layanan | `release.json` dan checksum mengidentifikasi build. Field `version=1.0.0` pada readiness dipertahankan untuk kompatibilitas. |

Gunakan [perintah deployment dan rollback Hari 30](deployment.md#systemd-migration-dan-aktivasi) dari repository. RC3 adalah snapshot commit bersih sebelum koreksi dokumentasi tersebut. `CHANGELOG.md` menempatkan perubahan ini pada bagian belum dirilis.

## Verified

Bukti berikut berlaku pada fixture lokal. Nilai hash binary, SQL, template, dan aset RC3 sama dengan RC2, dengan ID worker baru pada `sw.js`. Hasil unit/HTTP, suite PostgreSQL, race, serta UI/PWA Hari 29 tetap menjadi bukti untuk komponen yang sama. RC3 menambah bukti pada paket bersih melalui mode production, TLS PostgreSQL, dan proxy HTTPS lokal. [Hari 29](progress/day-29.md) · [Hari 30](progress/day-30.md)

| Kriteria | Hasil |
|---|---|
| AC01 Setup dan migrasi | Paket bersih dan checksum diperiksa. CLI RC3 memasang 12 versi pada DB baru melalui TLS dan membuat owner dengan input privat. Upgrade fixture legacy dan incremental sampai skema 12 lulus pada Hari 29. |
| AC02 Konfigurasi dan lifecycle | Template production berjalan dengan secret fixture, TLS `verify-full` dan SCRAM. Startup menolak skema kosong dan hostname DB yang salah. Liveness/readiness dan berhenti via SIGTERM dibuktikan lokal. |
| AC03 Sesi | Cookie Secure/HttpOnly/SameSite, origin dan CSRF diuji melalui HTTPS lokal. Verifikasi algoritme, rate limit dan pencabutan sesi memakai suite Hari 29. |
| AC04 Otorisasi | Kasir ditolak dari staf, konfigurasi katalog, laporan global dan audit. Role DB runtime non-superuser tanpa CREATE schema atau mutasi ledger/audit. |
| AC05 Privasi | Struk tanpa sesi 401. Tracking hanya menampilkan kode, status, estimasi dan pesan. Respons melalui Nginx `no-store`. |
| AC06 Katalog dan AC07 Order | Katalog fixture menampilkan layanan aktif. Harga dihitung dari snapshot. Bukti kalkulasi, diskon dan perubahan harga berasal dari unit dan PostgreSQL Hari 29. |
| AC08 Workflow dan AC09 Uang | Pengambilan sebelum lunas memberi 409. Payment retry mengembalikan receipt yang sama dengan satu posting. Race order/payment/refund/shift dan rollback posting Hari 29 tetap berlaku. |
| AC10 Shift dan AC11 Laporan | Shift Rp60.000 dengan selisih Rp0. Laporan mencatat Rp37.500 dalam dua posting. |
| AC12 Audit dan AC13 HTTP/DB | Audit mencatat dua payment. Constraint, validasi boundary, izin dan atomicity teruji pada suite Hari 29. Restore RC3 mempertahankan nilai ledger dan histori migrasi. |
| AC14 Frontend aman | DOM/CSP, CORS dan cache privat diperiksa Hari 29. Smoke RC3 memastikan rute privat, header dan penolakan akses `.env` melalui Nginx. |

Bagian lokal AC15–AC18 juga memiliki bukti. Edge headless Hari 29 menjalankan POS sampai laporan pada viewport 1280/390 px, preview PDF 58/80 mm dan update PWA. RC3 menambah `systemd-analyze verify`, `nginx -t`, validasi ingress Tunnel tanpa koneksi, smoke 8080/9080, backup/restore 21 tabel dalam DB baru, serta rehearsal symlink rollback yang mempertahankan skema dan saldo.

## Accepted Risk

Belum ada risiko yang disetujui pemilik. Limiter berbagi kuota di belakang proxy, draft retry hanya ada di memori tab, dan dump mengikuti batas RPO snapshot. Kondisi tersebut tetap tercatat untuk keputusan berdasarkan pengukuran target. [Keamanan](security.md) · [PWA](pwa.md) · [Backup dan RPO/RTO](backup-restore.md#rporto-dan-recovery-checklist)

## Not Verified

| Gate | Bukti yang masih diperlukan |
|---|---|
| AC15 UI dan struk | Penerimaan owner/admin/cashier pada staging target, identitas/kontak struk yang disetujui, Android fisik serta printer 58/80 mm milik usaha. |
| AC16 PWA | Pemasangan dan update pada OS/perangkat target, origin HTTPS target, dan cache edge sesuai kontrak. |
| AC17 Infrastruktur, backup dan rollback | Konfirmasi domain, OS/CPU dan connector. Uji UID/systemd aktif dan restart, TLS dengan CA DB target, HTTPS/Tunnel, bypass cache dan redaksi path tracking. Buktikan jadwal backup, enkripsi/off-host, RPO/RTO terukur dan rollback pada staging target. |
| AC18 Gate rilis | GitHub tidak menampilkan run `push` atau `workflow_dispatch` untuk commit kandidat saat diperiksa. Bukti CI hosted, penerimaan final release dan persetujuan pemilik masih terbuka. |
| Cutover legacy jika berlaku | Mapping/import dan rekonsiliasi akun, ID order, status dan ledger pada salinan DB target, backup terverifikasi, dan satu writer yang disepakati. |

Jalankan transaksi demo pada DB staging yang dapat dibuang. Sebelum aktivasi, siapkan rollback yang kompatibel dengan histori skema 12 dan worker ber-ID unik. Sesudah aktivasi terotorisasi, pantau health, error, saldo shift/ledger WITA dan backup terjadwal. [Checklist rilis](release-checklist.md) · [Runbook](runbook.md)
