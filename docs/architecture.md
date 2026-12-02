# Arsitektur ULaundry

```text
Browser (HTML/CSS/JS, sesi cookie)
  → internal/http (router, middleware, handler, DTO)
  → internal/service (izin dan use case)
  → internal/repository (kontrak)
  ← internal/repository/postgres (SQL dan transaksi)
  → PostgreSQL
```

`cmd/server` menyusun seluruh dependency. `internal/config` memvalidasi environment sekali; `internal/platform` membuka pool dan menyediakan clock, password, JWT dan generator kriptografis. Startup memeriksa direktori aset dan kecocokan seluruh histori migrasi. `internal/app` memiliki listener dan pool, menandai draining sebelum shutdown, lalu menutup pool setelah drain atau timeout. Migrasi dikerjakan oleh `cmd/migrate`; bootstrap owner pertama memakai `cmd/admin`.

## Batas tanggung jawab

| Lapisan | Tanggung jawab |
|---|---|
| HTTP | Content type, batas body, DTO, pagination, cookie/CSRF, mapping error aman, dan template struk escaped. |
| Service | Staf aktif dan izin, keputusan bisnis, kontrol transaksi, idempotensi, dan audit. Role aplikasi berbeda dari role PostgreSQL. |
| Domain | Nilai rupiah integer, kuantitas, kalkulasi snapshot, status, pembayaran dan aturan validasi. Hanya mengimpor standard library. |
| Repository | SQL berparameter dan context-aware, scan/invarian penyimpanan, lock dan query berhalaman. Kontrak transaksi dipakai service tanpa mengimpor driver PostgreSQL. |
| Frontend | Halaman statis satu origin, state sesi dan request, input, tampilan dan retry eksplisit. Otorisasi dan angka final berasal dari server. |

## Aliran data transaksi

1. Middleware memberi request ID, memvalidasi origin, ukuran request, JWT HS256, sesi PostgreSQL dan CSRF sesuai rute. Handler mendekode input menjadi DTO.
2. Service memuat aktor aktif dan policy. Create order mengunci layanan dalam urutan stabil dan menyimpan snapshot. Status memakai versi yang dilihat staf. Payment dan refund mengunci order sebelum membaca key/saldo, serta mengunci shift bila diperlukan.
3. Mutasi memakai satu `sql.Tx` dan mengembalikan hasil setelah commit. Receipt, ledger, perubahan order/shift dan audit yang terkait tersimpan atomik. Jika koneksi putus sebelum klien menerima hasil, klien melakukan retry dengan key dan payload yang sama pada perintah yang mendukungnya.
4. Pembacaan detail memakai snapshot PostgreSQL read-only REPEATABLE READ. Dashboard, detail dan ekspor merupakan request terpisah. Jadwal bisnis memakai WITA; timestamp domain disimpan dengan presisi mikrodetik.
5. Tracking menghitung hash dari token pelanggan lalu mengambil status, estimasi dan kode tampilan. Struk internal mengambil snapshot order yang diotorisasi. Cache PWA terbatas pada shell publik.

Kontrak rute, permission, status respons dan header ada di [API](api.md). Invarian dan angka operasional dijelaskan di [aturan bisnis](business-rules.md), [keuangan](finance.md) dan [laporan](reports.md). Lihat [keamanan](security.md), [privasi](privacy.md) dan [PWA](pwa.md) untuk batas sesi dan cache.

## Penyimpanan dan operasi

Migrasi 000001–000012 berurutan dan tercatat dengan checksum. Storage domain terpisah dari tiga tabel legacy. Migrator tidak mengimpor akun, order atau uang lama. Rollback bergantung pada kompatibilitas kode dan skema, dengan forward fix ketika writer lama tidak kompatibel. Lihat [database](database.md).

Paket Linux memasangkan binary, aset, katalog SQL dan metadata. systemd memisahkan UID runtime dan maintenance; Nginx serta Cloudflare Tunnel mengantar trafik ke listener loopback. Log memakai label rute tanpa URL mentah. Liveness independen dari DB dan readiness membatasi ping serta menolak selama drain. Detail ada di [deployment](deployment.md), [runbook](runbook.md) dan [backup/restore](backup-restore.md).
