# Laporan Hari 27 — Backup dan Restore PostgreSQL

## Tindakan — Hasil

- Backup aman — helper Linux Python stdlib + PostgreSQL 16 menghasilkan custom dump bertimestamp UTC, inventory tabel, history/catalog/policy schema dan tujuh konfigurasi non-secret. Dump dan inventory memakai exported snapshot read-only yang sama; publish setelah full scan/checksum berhasil, tanpa mengubah runtime/schema aplikasi.
- Permission dan secret — root backup di luar Git, mode direktori 0700/file 0600, passfile eksplisit, env PG* warisan dibuang, .psqlrc diabaikan dan lock mencegah backup/retention bersamaan. Settings/config non-secret direview; env aplikasi, password, signing key, private TLS key dan credential Tunnel ditangani vault pemilik secara terpisah. Dump tetap diklasifikasikan rahasia.
- Jadwal dan retention — unit non-root dan timer setiap empat jam WITA tersedia; default retention preview, simpan 14 hari dan sedikitnya tujuh terbaru. Apply memerlukan flag/path root exact; timer prune mingguan opt-in, tidak diaktifkan. Tidak menghapus backup nyata.
- Restore — target wajib database baru `ulaundry_restore_*`, acknowledgement terisolasi, konfirmasi nama exact, manifest SHA dari catatan tepercaya dan role DB non-superuser. Database existing/catalog tidak kompatibel ditolak sebelum CREATE; tidak ada drop/clean/overwrite/migration otomatis atau promosi ke produksi.
- Recovery — prosedur mencakup fingerprint/count seluruh tabel public, history/checksum migration, constraint, sequence, ledger/order/refund/audit, grants dan secret terpisah, rekonsiliasi serta gate cutover satu writer. RPO lokal rencana ≤4 jam 15 menit dan RTO host siap 2–4 jam bersyarat; kehilangan host/off-host harian memakai sasaran RPO sekitar 24 jam dan RTO 8–24 jam atau lebih.

## Verifikasi

- Build `cmd/migrate` Linux amd64 CGO=0 dengan `-mod=readonly -trimpath -buildvcs=false` — berhasil; output `.cache/day27-migrate-linux` di luar Git. Tidak mengubah dependency, migration atau wiring aplikasi.
- `python3 scripts/check-backup.py --pg-bin /usr/lib/postgresql/16/bin --migrator /path/day27-migrate-linux --work-parent /tmp --allow-new-test-cluster` — lulus pada WSL Ubuntu 24.04, UID non-root, PostgreSQL client/server 16.16. Cluster/data/socket privat baru, port TCP hanya loopback; schema dibuat melalui runner resmi 1–12. Cluster ditutup dan fixture sintetis dibersihkan setelah pemeriksaan.
- Satu restore berhasil pada drill final — 21 tabel/count/fingerprint dan history schema 12 cocok, perubahan customer sumber setelah snapshot tidak ikut restore. Payment/refund masing-masing Rp12.000, dua ledger net nol, audit append-only, sequence legacy dan constraint terverifikasi. Tahap restore+verifikasi fixture tercatat 0,27 detik; total checker 2,20 detik, bukan estimasi RTO produksi.
- Negative guards — acknowledgement hilang, konfirmasi/nama salah, target existing dan catalog checksum berbeda ditolak tanpa overwrite. Dump korup, passfile 0644 dan config tambahan ditolak. Retention preview tidak menghapus fixture, root apply salah ditolak, apply dengan root exact hanya menghapus dua salinan sintetis expired dan menyisakan tujuh bundle.
- Validasi non-destructive — AST dua script Python, tiga JSON contoh, empat unit systemd dan dua ekspresi calendar WITA lulus pada systemd 255; tidak start/enable service/timer. Mode 0700/0600 diuji pada filesystem native Linux, tanpa mengandalkan permission mount Windows.
- Review dokumentasi, tautan lokal, Git diff/status dan whitespace — diperiksa. Tidak menjalankan test UI/full suite, mengakses DB produksi, menjadwalkan backup host nyata, mengubah Cloudflare, melakukan commit/push atau menghapus backup nyata.

## Perubahan Penting

- `scripts/pg-backup.py` — command init/backup/verify/restore/retention dengan input eksplisit, snapshot, checksum, permission dan guard.
- `scripts/check-backup.py` — checker cluster sintetis baru, restore drill dan negative paths tanpa credential operasional.
- `deploy/backup/`, `deploy/systemd/ulaundry-backup*` — contoh settings/recovery inventory, scheduler non-root dan retention opt-in.
- `.gitignore` — mengabaikan direktori backup, dump/archive DB, passfile dan bytecode Python; helper menolak root backup dalam checkout Git.
- `docs/backup-restore.md`, README, deployment dan runbook — prosedur resmi, batas alat/secret, storage/off-host, RPO/RTO dan recovery checklist.

## Risiko atau Sisa Pekerjaan

- Host/domain/DB TLS/role nyata, volume terenkripsi, copy off-host, monitoring alert, vault/kunci dekripsi dan job scheduler belum diprovision atau diverifikasi. Template tidak berarti backup produksi sudah berjalan.
- Helper hanya diverifikasi PostgreSQL major 16; compatibility versi lain memerlukan review/drill. Inventory fingerprint MD5 adalah pembanding data non-adversarial, bukan autentikasi; dump/manifest memakai SHA-256 dan hash manifest harus disimpan terpisah pada catatan tepercaya.
- Backup dump bukan PITR dan tidak menyimpan cluster roles/tablespaces, WAL, env/secret atau seluruh artifact binary/static assets. Restore memerlukan grants/secret/artifact terpisah, kontrol sesi historis, rekonsiliasi transaksi sesudah snapshot dan acceptance sebelum cutover terotorisasi.
- RPO/RTO produksi belum diukur; fixture sangat kecil, tanpa TLS/volume/data pelanggan nyata. Retention penuh memindai/dekompresi bundle dan fingerprint memerlukan resource sesuai ukuran DB. Tidak ada blocker implementasi lokal yang diketahui.
