# Laporan Hari 30 — Status Rilis ULaundry

## Tindakan — Hasil

- Keputusan 3 Desember 2026 WITA — **NO-GO produksi**. RC3 telah dibuat untuk verifikasi lokal. Status deployment publik **belum dijalankan** karena lingkungan target dan otorisasi belum tersedia.
- Identitas kandidat — `ulaundry-2026.12.03-rc3-linux-amd64.tar.gz`, commit `56b7eff8360791d9a1082877417bd7f57a7caf20`, `dirty=false`, skema 12, worker `release-2026.12.03-rc3`. SHA-256 `70fca2d86462ec89e180ac0fd566965a26897f79e6f7e7fd3e1a27b9c5f67134`.

## Verifikasi

- Paket Linux — build dan integritas 128 payload lulus. Fresh migration sampai 12, bootstrap owner non-root, verifikasi unit, proxy Nginx, TLS DB dan smoke HTTPS pada fixture lulus.
- Operasional — order Rp37.500 menghasilkan dua posting. Retry mengembalikan receipt yang sama dan tracking menjaga data internal. Restore 21 tabel ke DB baru dan rehearsal rollback mempertahankan ledger dan skema 12. [Hasil verifikasi](docs/progress/day-30.md)

## Perubahan Penting

- Gunakan perintah aktivasi dan rollback pada salinan dokumentasi Hari 30 di repository. Arsip RC3 menyimpan snapshot dokumentasi dari commit bersih sebelum koreksi prosedur. [Aktivasi](docs/deployment.md#systemd-migration-dan-aktivasi) · [Rollback](docs/deployment.md#rollback-binary-aset-dan-schema)

## Risiko atau Sisa Pekerjaan

- Accepted Risk belum disetujui. Selesaikan penerimaan Android/PWA/printer, staging pada infrastruktur pemilik, CI hosted, backup off-host/RPO/RTO dan rollback target. Lakukan rehearsal legacy jika diperlukan. [Production readiness](docs/production-readiness.md)
- Setelah aktivasi terotorisasi, catat hasil probe dan penolakan akses, rekonsiliasi shift/ledger pertama, konfirmasi backup terjadwal, dan dokumentasikan insiden atau rollback menurut [runbook](docs/runbook.md).
