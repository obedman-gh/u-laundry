# Laporan Hari 30 — Production Readiness dan Release Candidate

## Tindakan — Hasil

- Review final AC01–AC18 — correctness, concurrency, keamanan, privasi, operasi, UI dan pemulihan ditinjau dengan bukti Hari 29 dan smoke RC3. Keputusan produksi **NO-GO**.
- Build dari checkout bersih — `ulaundry-2026.12.03-rc3-linux-amd64.tar.gz`, commit `56b7eff`, Go 1.27.3, `dirty=false`, skema 12..12 dan worker `release-2026.12.03-rc3`.
- Perbaikan blocker prosedur — verifikasi unit migrator memakai nama instance kandidat. Unit server diperiksa setelah symlink tersedia. Status pending atau perintah gagal menghentikan blok aktivasi/rollback. Pembukaan trafik dan enable menunggu smoke dan penerimaan.

## Verifikasi

- Format dan checksum — `gofmt -l`, `git diff --check`, verifikasi modul melalui builder, build tiga ELF dan 128 hash payload lulus. Binary, migration, template dan aset cocok dengan RC2, dengan perubahan ID worker pada `sw.js`. Bukti suite unit/HTTP, 21 PostgreSQL termasuk fresh/upgrade, race dan Edge Hari 29 dipakai pada komponen yang sama.
- Paket RC3 di Ubuntu 24.04 WSL, PostgreSQL 16.16 — status 12 pending → up → 12 applied melalui TLS/SCRAM. Startup sebelum migrasi dan hostname TLS salah ditolak. Bootstrap dan server non-root, hak DB terbatas, verifikasi unit, `nginx -t`, ingress validate/rule, dan smoke loopback 8080/9080 lulus.
- Workflow HTTPS lokal — login/cookie Secure, penolakan CSRF/origin/role, create customer dan order, transisi status, 409 pickup sebelum lunas, payment 201 dan retry 200 dengan receipt yang sama, struk privat, tracking minimal, shift dan laporan lulus. Satu order Rp37.500, dua posting, kas Rp60.000 dan selisih Rp0.
- Recovery dan rollback lokal — helper paket memverifikasi dan memulihkan 21 tabel melalui TLS ke DB baru. Rehearsal stop, status read-only, symlink atomik, startup dan smoke rollback mempertahankan dua posting Rp37.500 serta histori skema 12. Cluster dan proses fixture dihentikan.
- Perintah operator — sembilan kasus shell dengan mock lulus, mencakup urutan benar dan penghentian saat status pending, migrator gagal, unit invalid, atau symlink sementara terisi. Tautan lokal dan Git diff/status diperiksa.

## Perubahan Penting

- [Production readiness](../production-readiness.md) memuat keputusan dan bukti per kriteria. [Release report](../../RELEASE_REPORT.md) memuat metadata dan tindak lanjut operator.
- [Deployment](../deployment.md#systemd-migration-dan-aktivasi) dan [rollback](../deployment.md#rollback-binary-aset-dan-schema) memuat perintah Hari 30. Arsip RC3 memuat dokumentasi dari commit bersih sebelum koreksi tersebut.

## Risiko atau Sisa Pekerjaan

- Deployment publik belum diotorisasi dan belum dijalankan. AC15–AC18 tetap terbuka untuk staging pemilik, perangkat fisik, Tunnel/edge, backup off-host, RPO/RTO, rollback target, dan CI hosted.
- Accepted Risk belum disetujui. Bila data legacy digunakan, selesaikan rehearsal import dan rekonsiliasi sebelum cutover. Setelah aktivasi terotorisasi, periksa health, error, rekonsiliasi shift/ledger dan hasil backup pertama.
