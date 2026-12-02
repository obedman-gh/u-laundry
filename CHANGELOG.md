# Changelog ULaundry

## Belum dirilis

### Operasional

- POS menyediakan pelanggan, katalog dengan riwayat harga, kalkulasi server, antrean dan transisi pesanan, struk 58/80 mm, serta tracking publik dengan token berumur terbatas.
- Pembayaran manual mendukung DP, metode campuran, replay idempotent, refund penuh, shift dan rekonsiliasi. Dashboard owner/admin menyediakan detail dan CSV per halaman.
- Sesi staf memakai cookie HttpOnly dan CSRF. Hak akses diperiksa kembali oleh layanan. Owner mengelola akun dan membaca audit append-only.
- Aplikasi menyediakan shell PWA untuk kondisi offline, health live/ready, log terstruktur dan metrik owner.

### Release candidate Hari 29

- Startup memvalidasi aset publik dan histori migration sebelum menerima trafik. Skema tetap 000012.
- Command bootstrap kasir legacy berkredensial tetap dinonaktifkan. Jalur bootstrap memakai input privat dan akun staf domain.
- Paket Linux menyertakan grant runtime, katalog SQL, panduan rilis dan perangkat backup/restore yang dirujuk oleh dokumentasi.
- Setup dari checkout, fixture sintetis, alur acceptance, rollback dan gate sebelum penggunaan operasional didokumentasikan.

### Review rilis Hari 30

- Prosedur Ubuntu memverifikasi instance migrasi kandidat, memeriksa seluruh 12 versi terpasang sebelum aktivasi atau rollback, dan memisahkan verifikasi startup dari pembukaan trafik.
- Kandidat lokal `2026.12.03-rc3` memakai skema 12 dan worker `release-2026.12.03-rc3`. Status aktivasi tercatat di [release report](RELEASE_REPORT.md).
