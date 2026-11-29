# Backup dan Restore PostgreSQL — Hari 27

## Tindakan — Hasil

- Backup — `scripts/pg-backup.py` membuat dump custom-format PostgreSQL 16, inventory 21 tabel `public` saat ini, history migration dan konfigurasi non-secret dalam bundle bertimestamp UTC. Dump dan inventory memakai satu exported snapshot read-only; transaksi setelah snapshot tidak menjadi bagian recovery point tersebut. Tidak menghentikan aplikasi untuk backup rutin; hentikan perubahan schema/deployment selama backup.
- Penyimpanan — direktori milik UID backup 0700, file 0600, umask 0077, root marker, lock backup/retention dan publish rename setelah verifikasi. Root di dalam Git, path alias/symlink serta passfile tidak aman ditolak. Gagal meninggalkan `.partial-*` privat yang tidak masuk retention/sukses.
- Jadwal — timer systemd setiap empat jam WITA dengan jitter maksimal lima menit dan catch-up setelah downtime. Unit hanya disediakan sebagai template; belum dipasang/diaktifkan pada server pemilik.
- Restore — hanya database **baru** `ulaundry_restore_*`, konfirmasi nama exact, acknowledgement target terisolasi dan SHA-256 manifest tepercaya. Role non-superuser, tanpa clean/drop/overwrite, owner/ACL replay atau migration otomatis. Recovery produksi tetap keputusan cutover terpisah.
- Bukti — satu restore drill berhasil dengan PostgreSQL 16.16 pada WSL Ubuntu 24.04 non-root, data sintetis dan cluster baru. Hasil/batas terukur ada pada [laporan Hari 27](progress/day-27.md). Tidak menjalankan restore produksi, menghapus backup nyata atau menjalankan test UI.

## Cakupan dan prasyarat

Target mengikuti [deployment Ubuntu](deployment.md): binary Go + systemd, PostgreSQL existing melalui TLS, Nginx dan Cloudflare Tunnel lokal. Helper membutuhkan Linux, Python 3.11+ stdlib dan client/server PostgreSQL **major 16**; patch terbaru yang disetujui operator. Versi lain ditolak sampai diuji. `pg_dump` bukan backup roles/tablespaces, PostgreSQL/OS config, WAL/PITR, file eksternal atau seluruh cluster. Semua schema/data DB masuk dump, sedangkan inventory mendalam dibatasi tabel aplikasi `public`; current catalog 000001–000012 wajib cocok. Permission membaca tidak boleh dilewati dengan superuser runtime.

Gunakan role `ulaundry_backup` khusus, LOGIN non-superuser, tanpa CREATEDB/CREATEROLE/BYPASSRLS/hak tulis. DBA memberi CONNECT hanya ke DB sumber, USAGE schema public dan SELECT semua tabel/sequences yang dibutuhkan. Contoh provisioning yang **direview dan dijalankan DBA**, bukan script otomatis:

```sql
GRANT CONNECT ON DATABASE ulaundry TO ulaundry_backup;
GRANT USAGE ON SCHEMA public TO ulaundry_backup;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO ulaundry_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO ulaundry_backup;
-- Jalankan untuk setiap role PEMILIK objek yang membuat migration berikutnya.
ALTER DEFAULT PRIVILEGES FOR ROLE ulaundry_migrator IN SCHEMA public
  GRANT SELECT ON TABLES TO ulaundry_backup;
ALTER DEFAULT PRIVILEGES FOR ROLE ulaundry_migrator IN SCHEMA public
  GRANT SELECT ON SEQUENCES TO ulaundry_backup;
```

Jika objek dimiliki role lain, sesuaikan grants/default privileges itu; pg_dump yang gagal atau memberi warning membuat job gagal. Jangan mengecualikan tabel agar job terlihat sukses. Backup memuat hash password, sesi, token capability yang tersimpan dan data pelanggan/keuangan: klasifikasi **rahasia**, walaupun konfigurasi pendamping non-secret. Jangan mengunggah dump/transcript ke Git/tiket/chat. `.gitignore` merupakan pertahanan tambahan; helper tetap menolak output di checkout Git.

## Layout dan instalasi terkontrol

| Lokasi | Owner/mode | Fungsi |
|---|---|---|
| `/opt/ulaundry-ops` | root:root; dir 0755/file 0644 | Script, catalog migration LF dan policy dari revisi source tepercaya yang cocok dengan rilis |
| `/var/backups/ulaundry` | ulaundry-backup:ulaundry-backup 0700 | Root bundle/lock/marker; volume terenkripsi dan kapasitas dimonitor |
| `/etc/ulaundry/backup.json` | root:ulaundry-backup 0640 | Settings non-secret; hanya root boleh mengubah |
| `/etc/ulaundry/backup.pgpass` | ulaundry-backup:ulaundry-backup 0600 | Password role read-only; tidak masuk bundle |
| `/etc/ulaundry/backup-config` | root:ulaundry-backup 0750; file 0640 | Snapshot config non-secret yang sudah direview |
| Lokasi restore pada host test | UID operator; dir 0700, file 0600 | Salinan bundle dan passfile khusus cluster test/baru |

Helper tidak mengenkripsi payload. Sebelum memakai data nyata, siapkan storage terenkripsi dan satu salinan off-host terenkripsi dengan akses/penghapusan terpisah dari host aplikasi. Jangan menganggap disk server yang sama sebagai disaster recovery. Simpan artifact rilis binary+aset dan checksum dari Hari 26 di salinan off-host juga; bundle DB hanya menyimpan metadata rilis/config, bukan seluruh binary/static assets. Kunci dekripsi berada pada pemilik, terpisah dari media backup dan ikut diuji pemulihannya. Jangan menambah layanan cloud/credential atau mengubah encryption existing tanpa otorisasi.

Setelah provisioning host disetujui, periksa akun/path existing sebelum menjalankan contoh berikut dari root source yang sudah direview. Tidak menimpa instalasi ops existing; untuk upgrade siapkan direktori revisi baru dan review diff. Jangan mengganti policy/catalog saat job aktif.

```bash
sudo useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin ulaundry-backup
sudo install -d -o ulaundry-backup -g ulaundry-backup -m 0700 /var/backups/ulaundry
sudo test ! -e /opt/ulaundry-ops &&
  sudo install -d -o root -g root -m 0755 /opt/ulaundry-ops/scripts /opt/ulaundry-ops/migrations /opt/ulaundry-ops/deploy
sudo install -o root -g root -m 0644 scripts/pg-backup.py /opt/ulaundry-ops/scripts/pg-backup.py
sudo install -o root -g root -m 0644 migrations/*.up.sql /opt/ulaundry-ops/migrations/
sudo install -o root -g root -m 0644 deploy/schema.json /opt/ulaundry-ops/deploy/schema.json
sudo install -d -o root -g ulaundry-backup -m 0750 /etc/ulaundry/backup-config
# Hanya jika file belum ada; contoh tidak berisi password.
sudo test ! -e /etc/ulaundry/backup.json &&
  sudo install -o root -g ulaundry-backup -m 0640 deploy/backup/settings.json.example /etc/ulaundry/backup.json
sudoedit /etc/ulaundry/backup.json
sudo -u ulaundry-backup python3 /opt/ulaundry-ops/scripts/pg-backup.py init --root /var/backups/ulaundry
```

Setiap guard/command gagal berarti **berhenti**, bukan melanjutkan blok sebagai otomasi. `init` hanya membuat marker baru pada root privat yang sudah ada; menolak marker existing. `.partial-*` dan bundle asing tidak dihapus otomatis. Jangan memakai find/rm rekursif untuk housekeeping backup nyata.

Isi passfile melalui editor privat tanpa password di argumen, history, stdout atau environment. Format satu baris `hostname:port:database:username:password`, dengan escape `:`/`\` sesuai libpq. Gunakan host/DB/user exact, hindari wildcard. Sertifikat CA publik boleh dibaca UID backup. `backup.json` memiliki komponen koneksi eksplisit; tidak menerima DSN/password inline. Helper membuang PG* warisan, mengabaikan .psqlrc/service config, memakai `--no-password`, connect timeout 5s dan statement timeout 5m. Kegagalan/warning client ditampilkan generik tanpa stderr mentah yang mungkin memuat data; diagnosis privat memakai log DB dan pemeriksaan role/path/konektivitas, tanpa `set -x`.

## Konfigurasi non-secret dan pemulihan secret

Isi **tepat tujuh file** pada `backup-config` berikut. Root menyalin hasil review konfigurasi efektif; jangan menyalin seluruh `/etc` atau mengumpulkan file secara rekursif:

- `ulaundry.service`, `ulaundry-migrate@.service` — unit aplikasi efektif dengan path EnvironmentFile, tanpa Environment inline/credential dalam ExecStart.
- `nginx.conf` — vhost efektif ULaundry, domain/port/header/cache yang sesuai; tidak menyertakan password basic-auth atau private key.
- `cloudflared.yml` — mapping hostname/service/httpHostHeader, UUID dan **path** credentials-file saja. Untuk connector remote-managed, simpan deskripsi mapping non-secret hasil review di file ini; jangan menyalin service `--token` atau export dashboard yang mengandung token.
- `postgres-ca.pem` — sertifikat CA publik terverifikasi, tanpa private key.
- `release.json` — metadata artifact binary+aset aktif yang sudah diperiksa.
- `recovery.json` — inventory non-secret dari contoh `deploy/backup/recovery.json.example`: semua nilai environment non-secret efektif (origin, timeout/pool, cookie flags, issuer/audience, DB/role, path), OS/CPU/versi tools, mode connector, referensi grants/role, checksum artifact dan lokasi vault pemilik. Jangan memasukkan nilai credential.

Setelah review, ubah `config_reviewed` menjadi true pada settings. Script menolak file tambahan seperti `server.env`, symlink, inline environment dan pola credential berlabel. Pemeriksaan pola bukan pembuktian semua teks bebas secret; review manusia tetap diperlukan. Pada setiap perubahan deployment, perbarui snapshot/config review date dan lakukan backup baru. Config dan DB bukan transaksi atomik bersama: jadwalkan backup rutin tanpa perubahan config/schema bersamaan, dan ambil backup sebelum/sesudah upgrade.

`server.env`, `migrate.env`, semua `.pgpass`, JWT_SECRET/COOKIE_SECRET, password role DB, tunnel token/JSON credentials, account cert.pem, private TLS key dan kunci dekripsi **tidak disalin**. Simpan melalui vault/offline backup terenkripsi milik pemilik, dengan akses pemulihan cadangan. Catat referensi versi secret, tanpa nilainya. Pemulihan secret/role/grants dilakukan terpisah ke path/private permission yang tepat; jangan otomatis memulihkan credential yang pernah bocor atau merotasi key pada drill ini. Restored DB dapat menghidupkan kembali sesi atau status akun lama; keputusan revocation sesi/key dan rekonsiliasi dibuat sebelum cutover.

## Backup, jadwal, retention dan monitoring

```bash
sudo -u ulaundry-backup python3 /opt/ulaundry-ops/scripts/pg-backup.py backup --settings /etc/ulaundry/backup.json
```

Hasil hanya bila semua tahap berhasil: `ulaundry-YYYYMMDDTHHMMSS.microsecondZ-<random8>/` berisi `database.dump`, `inventory.json`, `catalog.json`, `schema-policy.json`, tujuh config dan `manifest.json`. Log `backup.ok` berisi ID, jumlah tabel/schema dan SHA-256 manifest. Simpan hash manifest pada catatan/off-host inventory tepercaya yang terpisah; perubahan manifest lokal bersama dump tidak dapat dibuktikan hanya dengan checksum dalam bundle. SHA mendeteksi perubahan, bukan tanda tangan/provenance.

Template unit/timer berada di `deploy/systemd/ulaundry-backup{,.timer,.service}` (nama file konkret: `ulaundry-backup.service` dan `ulaundry-backup.timer`). Instal root:root 0644 ke `/etc/systemd/system` setelah mengisi settings/config/passfile. Jalankan `systemd-analyze verify` dan `systemd-analyze calendar '*-*-* 00,04,08,12,16,20:15:00 Asia/Makassar'`, daemon-reload, lalu **setelah backup manual sukses**, enable `ulaundry-backup.timer`. Jangan enable oneshot service. Tidak ada aktivasi host pada pekerjaan ini.

Jadwal pukul 00:15/04:15/08:15/12:15/16:15/20:15 WITA + jitter ≤5m; `Persistent=true` menjalankan satu catch-up, bukan mengulang semua slot yang terlewat. Restart=no, timeout job 1h. Failure tidak boleh dianggap backup sukses; exit code, timer state, usia backup dan disk bebas harus ditinjau operator setiap hari. Konfigurasikan alert melalui kanal yang disetujui pemilik; repo belum mengirim notifikasi otomatis.

```bash
sudo systemctl list-timers ulaundry-backup.timer
sudo systemctl status ulaundry-backup.service --no-pager
sudo journalctl -u ulaundry-backup.service --since '-1 day' -o cat
sudo -u ulaundry-backup python3 /opt/ulaundry-ops/scripts/pg-backup.py retention --root /var/backups/ulaundry --pg-bin /usr/lib/postgresql/16/bin --days 14 --keep-min 7
```

Policy awal: simpan **semua bundle sukses selama 14 hari** dan sedikitnya tujuh terbaru. Enam backup/hari berarti sekitar 84 bundle sebelum cadence prune; ukur ukuran dump × jumlah bundle, ruang `.partial`, dan overhead. Off-host: salinan terenkripsi harian dengan retention 30 harian + 3 bulanan sebagai kebijakan operator, belum diotomasi helper. Jangan menghapus satu-satunya salinan teruji. Perhatikan data pribadi saat menentukan retensi; backup tidak dipakai sebagai arsip tanpa batas.

Command retention di atas dan ExecStartPost backup hanya preview. Penghapusan memerlukan `--apply --confirm-root /var/backups/ulaundry` dengan root exact. Template **opt-in** `ulaundry-backup-retention.service/.timer` menyediakan apply mingguan Minggu 22:30 WITA; jangan enable sebelum salinan off-host dan policy diterima. Script memverifikasi semua bundle penuh, memegang lock yang sama, menolak root/symlink/manifest rusak atau backup terbaru lebih dari 36h, dan tidak menyentuh partial/file asing. Jangan menjalankan apply terhadap backup nyata dalam sesi ini. Pada volume besar scan/dekompresi dapat memakan waktu; ukur agar timeout tidak membuat backup/retention saling menghalangi.

## Restore ke database test atau baru

Restore menjalankan SQL/fungsi dari dump; hanya gunakan backup dari sumber tepercaya dan tool/checkout yang direview. Untuk investigasi awal, inspeksi TOC/SQL melalui kanal privat; output SQL berisi data, jangan dikirim ke laporan. Target wajib host/cluster test terisolasi atau cluster recovery baru yang belum melayani aplikasi, tanpa akses dari pengguna publik, tanpa pekerjaan pembayaran/outbound. Role restore memiliki CREATEDB pada cluster tersebut, non-superuser, tanpa credential/connect ke production. Nama baru saja bukan bukti endpoint terisolasi: cocokkan host/TLS/port/role secara independen.

1. Pilih recovery point menurut timestamp **awal snapshot** dan ledger/transaksi terakhir yang pasti. Salin bundle secara privat, cocokkan SHA manifest dari catatan terpisah, permission dan kapasitas. Jangan mengambil hash baru dari bundle rusak sebagai acuan.
2. Pilih artifact aplikasi dan catalog source tepercaya yang kompatibel. Settings restore memakai contoh `deploy/backup/restore-test.json.example`; isi CA/passfile target sendiri, `catalog_dir` dan `schema_policy` dari kandidat. Jangan memakai env/DSN aplikasi aktif.
3. Verifikasi tanpa koneksi DB, lalu restore ke nama baru yang belum ada:

```bash
# Ganti ketiga nilai berikut dengan nilai nyata yang sudah diverifikasi; bukan secret.
bundle=/path/private/ulaundry-YYYYMMDDTHHMMSS.microsecondZ-random8
manifest_sha256=REPLACE_WITH_TRUSTED_64_HEX_SHA256
target_db=ulaundry_restore_drill_20261129
python3 /opt/ulaundry-ops/scripts/pg-backup.py verify --bundle "$bundle" --pg-bin /usr/lib/postgresql/16/bin --manifest-sha256 "$manifest_sha256"
python3 /opt/ulaundry-ops/scripts/pg-backup.py restore --settings /path/private/restore-test.json --bundle "$bundle" --manifest-sha256 "$manifest_sha256" --confirm-create "$target_db" --isolated-target
```

Setiap kegagalan menghentikan urutan. Script menolak sebelum CREATE jika hash/catalog/policy/nama/role atau database existing tidak cocok. `CREATE DATABASE ... TEMPLATE template0` gagal aman bila proses lain membuat nama yang sama; tidak melakukan terminate/drop/clean. Restore memakai single transaction dan exit-on-error, tanpa owner/privilege/tablespace replay. Jika restore/verification gagal setelah CREATE, database baru dibiarkan untuk inspeksi; tidak dipromosikan atau dihapus otomatis. Gunakan nama baru setelah penyebab diperbaiki; cleanup DB test adalah tindakan terpisah setelah endpoint diverifikasi.

4. Script membandingkan version/name/checksum migration terhadap candidate SQL **sebelum dan sesudah restore**; policy saat ini wajib 12..12. Backup lama yang butuh migration tidak boleh dipaksa lewat: pilih kandidat pemulihan yang kompatibel dahulu, kemudian uji `ulaundry-migrate status → up → status` pada DB recovery menggunakan environment maintenance **target**, dengan backup baru sebelum upgrade. Pending pada status bukan sukses siap-start. Jangan mengubah history/checksum, down otomatis atau mengganti env produksi untuk mempermudah drill. Lihat [database.md](database.md).
5. Setelah restore, jumlah row dan fingerprint MD5 agregat setiap tabel public dibandingkan dengan snapshot sumber; constraint NOT VALID ditolak dan ANALYZE hanya tabel aplikasi. MD5 di sini alat perbandingan data non-adversarial, bukan pengganti SHA-256 dump/manifest tepercaya. Full scan `pg_restore --file=/dev/null` membaca data terkompresi, lebih kuat daripada `--list` saja, tetapi bukan bukti constraint/role/acceptance aplikasi sebelum restore.
6. Verifikasi finansial/operasional secara privat: jumlah order/payment/refund/audit, total gross payment, refund dan net ledger per metode, piutang order, shift saldo, foreign keys, sequence legacy (last_value/is_called vs max PK), trigger append-only, index dan timezone. Jangan menghitung uang dengan float. Drill sintetis memeriksa satu pembayaran dan refund Rp12.000, dua ledger bernilai net nol, satu audit/legacy sequence; transaksi nyata tetap perlu rekonsiliasi.
7. Owner/ACL asli sengaja tidak direplay. Rekonstruksi role/grants/default privileges menurut inventory yang direview; role aplikasi baru tidak boleh superuser/DDL atau memiliki tabel audit. Uji sesi/otorisasi, health/readiness dan focused acceptance ke DB recovery setelah secret target dipasang. Tidak ada UI test dalam pekerjaan Hari 27; acceptance produksi sebelum cutover tetap gate terpisah.

## RPO/RTO dan recovery checklist

| Skenario | Sasaran awal, bukan SLA | Syarat/batas |
|---|---|---|
| Kehilangan DB, backup lokal tersedia | RPO ≤4 jam 15 menit | Job tepat waktu, selesai <9m di luar jitter/accuracy; ukur umur snapshot terbaru dan alert. Job gagal/downtime memperpanjang RPO |
| Host/disk hilang, hanya salinan off-host harian | RPO sekitar 24 jam + waktu copy | Copy terenkripsi harian benar-benar sukses/diverifikasi; tanpa copy, perlindungan ini belum tersedia |
| Recovery DB kecil, host/tool/artifact/vault tersedia | RTO rencana 2–4 jam | Pemilik/operator tersedia, termasuk verifikasi, rekonsiliasi dan acceptance; ukuran/bandwidth nyata belum diukur |
| Perlu host pengganti atau akses jaringan/vault bermasalah | RTO rencana 8–24 jam atau lebih | Bergantung perangkat, akses dan dukungan; siapkan pencatatan struk/pembayaran manual selama gangguan |

Dump bukan PITR: semua transaksi sesudah snapshot dapat hilang. Jangan menjanjikan RPO menit atau RTO hasil fixture untuk data operasional. Ukur restore bulanan dan setelah perubahan schema/toolchain; update target jika volume, kapasitas atau jam operasional berubah. Catat waktu deteksi, recovery point, ukuran backup, transfer/restore/validasi/acceptance dan waktu layanan pulih, tanpa PII/credential.

- [ ] Identifikasi insiden; hentikan writer/cutover bila diperlukan, catat transaksi/status pembayaran yang belum pasti dan simpan DB lama untuk investigasi. Jangan restore di atas DB production.
- [ ] Konfirmasi endpoint recovery independen, role terbatas, ruang disk, waktu/TLS, asal bundle dan hash manifest/off-host tepercaya; pilih recovery point yang disetujui.
- [ ] Artifact binary+aset, catalog/schema compatibility, config non-secret, vault/kunci dekripsi serta grants inventory tersedia dan diverifikasi.
- [ ] Restore ke DB baru sukses; inventory/history/constraints/sequence dan rekonsiliasi ledger/order/shift/audit sesuai. Gagal berarti tetap recovery, jangan mengubah checksum agar lolos.
- [ ] Secret dan grants target dipasang privat; tentukan invalidasi sesi/akun lama dengan pemilik. Jangan membuka fixture/test berisi data nyata ke Internet.
- [ ] Catat selisih transaksi sesudah snapshot dari struk/catatan kas; jangan menganggap request timeout berarti belum commit atau mengulang pembayaran tanpa rekonsiliasi/idempotency.
- [ ] Sebelum cutover, dapatkan otorisasi terpisah, hentikan writer lama, focused acceptance target, config update atomik dan rollback plan tanpa dua writer. Jangan mengubah DNS/Tunnel pada drill ini.
- [ ] Setelah recovery terotorisasi, backup baru terverifikasi dan copy off-host dibuat; monitor health/log dan lakukan review insiden/RPO/RTO. Hapus DB/backup test hanya setelah identitasnya dipastikan dan cleanup disetujui kebijakan.

## Command verifikasi lokal

Build hanya migrator untuk fixture Linux, tanpa mengubah runtime aplikasi. Command build mengikuti Go di repository; cache/output di luar Git. Checker Linux non-root membuat cluster baru pada direktori privat native Linux, memilih port loopback kosong, memakai Unix socket privat untuk helper backup/restore, lalu menutup dan membersihkan **fixture sintetis miliknya sendiri**. Jangan memberi work-parent data PostgreSQL existing. `/tmp` WSL dipakai karena permission POSIX database/passfile harus nyata, bukan asumsi ACL mount Windows.

```powershell
$env:GOCACHE='F:\project\ulaundry\.cache\go-build'
$env:CGO_ENABLED='0'; $env:GOOS='linux'; $env:GOARCH='amd64'
go build -mod=readonly -trimpath -buildvcs=false -o ../.cache/day27-migrate-linux ./cmd/migrate
```

```bash
python3 scripts/check-backup.py --pg-bin /usr/lib/postgresql/16/bin --migrator /path/day27-migrate-linux --work-parent /tmp --allow-new-test-cluster
```

Checker tidak memakai `.env`, password nyata, DB production, UI atau service systemd aktif. Schema dibuat dengan runner migrasi resmi, bukan baseline-stamp. Negative paths mencakup confirmation/acknowledgement, nama/existing target, checksum/catalog salah, passfile/config allowlist, retention preview/exact root dan keep-min pada salinan sintetis. Keberhasilan drill ini bukan pembuktian TLS/grants/storage/off-host/backup produksi atau acceptance aplikasi menyeluruh.

Referensi: [PostgreSQL 16 pg_dump/snapshot](https://www.postgresql.org/docs/16/app-pgdump.html), [pg_restore/single transaction dan batas restore](https://www.postgresql.org/docs/16/app-pgrestore.html), [passfile/permission](https://www.postgresql.org/docs/16/libpq-pgpass.html), [backup dan PITR](https://www.postgresql.org/docs/16/backup.html).
