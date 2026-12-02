# Checklist rilis ULaundry

Isi untuk setiap kandidat dengan commit, status working tree, ID/SHA-256 paket, target OS/CPU, versi Go/PostgreSQL, versi worker, schema sebelum/sesudah, tanggal WITA dan pelaksana. Simpan rujukan hasil tanpa credential, token tracking atau data pelanggan. Gunakan **Verified**, **Accepted Risk** dengan alasan/pemilik/tindak lanjut, atau **Not Verified** untuk tiap [kriteria penerimaan](acceptance-criteria.md).

## Gate kandidat

- [ ] Checkout dan konfigurasi contoh dapat direproduksi. Format, verifikasi modul, build, vet dan unit/HTTP lulus. Gunakan [perintah pengujian](testing.md).
- [ ] PostgreSQL suite membuktikan fresh dan upgrade, validasi histori/checksum, constraint, rollback dan integritas uang. Guard memastikan hasil integration lengkap dan tanpa skip.
- [ ] Race terarah memeriksa state proses dan order/payment/refund/shift. Assertion transaksi memeriksa saldo, versi dan jumlah posting.
- [ ] Paket Linux dari checkout bersih diverifikasi. Jalankan versi paket untuk migrator, bootstrap, server dan smoke read-only. Buktikan startup menolak skema/aset salah dan role runtime tidak memiliki hak DDL atau mutasi ledger/audit.
- [ ] Browser menjalankan fixture di bawah melalui API dan DB sungguhan. Periksa izin negatif dan retry payment. Catat perangkat, viewport dan keluaran print yang benar-benar diperiksa.
- [ ] Backup dari lingkungan acceptance berhasil diverifikasi. Restore ke DB baru membuktikan histori skema dan data/ledger. Ikuti [backup/restore](backup-restore.md).

## Fixture acceptance

Gunakan cluster PostgreSQL terisolasi, database baru berakhiran `_demo` dan konfigurasi lokal terpisah. Jalankan migrator sampai versi 12. Sebagai role maintenance, isi katalog kosong dengan `psql -X -v ON_ERROR_STOP=1 -h DEMO_HOST -p DEMO_PORT -U DEMO_MIGRATOR -d ulaundry_rc_demo -f scripts/catalog-demo.sql`. Seed berisi layanan kg Rp7.000, item Rp20.000 dan satu layanan nonaktif. Gunakan secret sementara dan bootstrap `owner_demo`. Buat akun `kasir_demo` melalui UI **Staf** dengan role `cashier` dan kata sandi yang dibuat untuk sesi acceptance.

| Langkah | Bukti yang diperiksa |
|---|---|
| Masuk sebagai owner, buat kasir, keluar dan masuk sebagai kasir | Sesi aktif. Kasir tidak dapat mengakses API konfigurasi layanan, staf, laporan global dan audit. |
| Buka shift Rp50.000. Buat pelanggan **Pelanggan Contoh A**, kosongkan nomor dan alamat | Shift aktif milik kasir. Pelanggan dapat dipilih di POS. |
| Masukkan 2,5 kg **Contoh Cuci Setrika**, 1 **Contoh Selimut**, catatan **Pisahkan warna**, tanpa diskon | Hanya dua layanan aktif muncul. Harga Rp17.500 + Rp20.000, total Rp37.500. Simpan link tracking secara lokal selama skenario. |
| Ubah menjadi Diproses, lalu Siap diambil | Urutan transisi berlaku. Pengambilan sebelum lunas ditolak. |
| Bayar tunai Rp10.000, lalu ulangi pengiriman dengan key/body/akun yang sama | Receipt sama dan satu posting saja. Bila menguji lewat UI, simulasikan respons pertama hilang setelah server commit lalu pakai **Periksa / kirim ulang**. Saldo tersisa Rp27.500. |
| Bayar QRIS Rp27.500 dan ubah menjadi Sudah diambil | Saldo nol. Struk staf 58/80 mm menampilkan data yang benar. Pengunjung tanpa sesi mendapat 401 untuk struk, sementara tracking bertoken menampilkan progres dan estimasi tanpa pelanggan, nominal atau ID internal. |
| Tutup shift dengan saldo fisik Rp60.000. Periksa dashboard kasir dan laporan owner untuk hari WITA yang sama | Saldo sistem Rp60.000, selisih Rp0. Omzet/penerimaan Rp37.500, dua pembayaran dan satu order. Saldo awal bukan omzet. |
| Verifikasi backup dan restore ke database baru | Jumlah order/payment/ledger, integer rupiah, status dan migration history sesuai snapshot. |

Jalankan kalkulasi periode pada hari WITA yang sama atau pilih rentang yang mencakup seluruh transaksi. Gunakan satu database baru per pengulangan. Rincian setup dan bootstrap memakai [README](../README.md).

## Gate aktivasi produksi

- [ ] Owner menyetujui kebijakan operasional, identitas/kontak struk, domain, metode pembayaran, retensi, RPO/RTO dan jendela maintenance.
- [ ] Jika memakai data legacy, rehearsal pada salinan memetakan akun/status/nominal dan merekonsiliasi jumlah serta buku kas. Tetapkan sumber data dan satu writer untuk cutover.
- [ ] Di staging pada topologi target, verifikasi TLS PostgreSQL, role/grants, service non-root, SIGTERM, health saat DB putus, HTTPS/cookie/CSRF, proxy/Tunnel, cache edge dan privasi path tracking.
- [ ] Periksa Android fisik, pemasangan PWA dan printer 58/80 mm sesuai perangkat usaha. Selesaikan acceptance penuh tiap role yang akan dipakai.
- [ ] Buktikan backup terjadwal, penyimpanan off-host terenkripsi, restore terukur, dan rollback artifact/schema yang kompatibel sesuai [deployment](deployment.md) dan [runbook](runbook.md).
- [ ] Status tiap AC dicatat dan owner menyetujui aktivasi. Gap pada uang, keamanan, migrasi, restore atau workflow utama menahan rilis.
