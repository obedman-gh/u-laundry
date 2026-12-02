# Deployment Ubuntu

## Tindakan — Hasil

- Pola — binary Go + systemd, PostgreSQL existing, Nginx dan Cloudflare Tunnel pada host Ubuntu yang sama. Satu proses laundry tidak membutuhkan container orchestrator/Compose tambahan. Target build default Linux amd64; Ubuntu 24.04 menjadi baseline pemeriksaan lokal, bukan versi server pemilik yang sudah dikonfirmasi.
- Domain — pemilik belum menetapkan domain/OS/arsitektur final. `ulaundry.example.com`, hostname DB, UUID tunnel dan lokasi credential adalah placeholder. Tidak ada token/secret nyata, DNS, tunnel, service atau deployment publik yang dibuat oleh pekerjaan ini.
- Artifact — `cmd/release` mengemas tiga binary CGO=0, aset publik allowlist, konfigurasi contoh, dokumentasi, smoke script, katalog SQL dan perangkat backup. Metadata commit/toolchain/target/schema/worker dan checksum disertakan. Paket hanya mengambil berkas yang ditentukan builder dan aset dalam allowlist.

## Build yang dapat diulang

Gunakan checkout bersih dari commit yang sudah direview dan Go **sesuai persis go.mod**, saat ini 1.27.3. Install compiler pada mesin build, bukan keharusan pada server runtime. Dependency dipin go.mod/go.sum; builder menjalankan `go mod verify`, memakai `-mod=readonly -trimpath -buildvcs=false -ldflags='-s -w -buildid='`, CGO=0, baseline GOAMD64=v1 atau GOARM64=v8.0. Build memerlukan cache dependency yang tersedia atau akses registry yang dikendalikan operator; ini bukan vulnerability scan.

```powershell
# Dari root Git repository, output wajib di luar repository.
go run ./cmd/release -version 2026.11.29-r1 -arch amd64 -out ../.cache/releases
```

Perintah sama pada Ubuntu menggunakan shell biasa. `-arch arm64` hanya bila target dikonfirmasi ARM64. `--allow-dirty` disediakan untuk verifikasi lokal dan dicatat `dirty=true`; **jangan deploy artifact dirty sebagai rilis produksi**. Tidak ada commit/tag/push otomatis. ID hanya huruf kecil/angka/titik/dash/underscore dan tidak boleh dipakai kembali untuk deployment berbeda. Builder menolak menimpa archive pada output yang sama.

Hasilnya `ulaundry-2026.11.29-r1-linux-amd64.tar.gz` beserta checksum arsip. Di direktori hasil ekstraksi jalankan juga `sha256sum -c SHA256SUMS`. Policy `deploy/schema.json` dan katalog migrator saat ini mengharuskan skema tepat versi 12. Jalankan migration dengan binary migrator. Berkas SQL di paket dipakai oleh helper backup untuk memeriksa histori dan checksum.

Builder memberi worker versi `release-<ID>` pada **salinan paket**, tanpa mengubah source sw.js. Rilis/rollback baru wajib ID baru; jangan menyunting aset di direktori rilis aktif. Waktu tar berasal dari timestamp commit, bukan jam build. Pengulangan byte-identical mensyaratkan source/dependency/toolchain/target/version yang sama; manifest dirty tidak mengidentifikasi seluruh perubahan worktree dan hanya untuk bukti lokal. Field version health lama bukan ID artifact; gunakan release.json/checksum.

Verifikasi integritas dari sumber/artifact yang dipercaya:

```bash
sha256sum -c ulaundry-2026.11.29-r1-linux-amd64.tar.gz.sha256
tar -tzf ulaundry-2026.11.29-r1-linux-amd64.tar.gz
```

Checksum mendeteksi perubahan, bukan menggantikan provenance/otorisasi artifact. Jangan ekstrak archive tak dipercaya sebagai root. Pertahankan minimal rilis aktif dan satu kandidat rollback yang kompatibel, beserta metadata/checksum.

## Layout, akun dan permission

| Lokasi | Owner/mode | Kegunaan |
|---|---|---|
| `/srv/ulaundry/releases/<ID>` | root:root; direktori 0755, file publik 0644, binary/script 0755 | Rilis immutable; UID aplikasi tidak boleh menulis |
| `/srv/ulaundry/current` | symlink dikelola root | Menunjuk satu paket binary+frontend yang sama |
| `/etc/ulaundry` | root:root 0755 | Direktori konfigurasi, di luar paket/public root |
| `/etc/ulaundry/server.env` | root:root 0600 | Environment runtime; dibaca PID 1 dan diteruskan ke proses |
| `/etc/ulaundry/migrate.env` | root:root 0600 | Credential maintenance terpisah; tanpa JWT/cookie secret |
| `/etc/ulaundry/postgres-ca.pem` | root:root 0644 | Sertifikat CA publik; bukan private key |
| Unit systemd / konfigurasi Nginx | root:root 0644 | Dibaca supervisor, tidak ditulis aplikasi |

Contoh provisioning **hanya setelah akses host dan maintenance diotorisasi**:

```bash
sudo useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin ulaundry
sudo useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin ulaundry-maint
sudo install -d -o root -g root -m 0755 /srv/ulaundry/releases /etc/ulaundry
```

Periksa akun/path existing dahulu; jangan menimpa atau mengubah akun bisnis yang ada. Runtime memakai UID ulaundry, maintenance UID berbeda agar proses runtime tidak dapat membaca environment maintenance lewat UID yang sama. Environment bukan secret vault: root dan proses terkait tetap dapat mengaksesnya; batasi login/sudo dan jangan mencetak `/proc/*/environ`, `systemctl show ... Environment` atau file env ke tiket.

Tar dibuat hanya dengan regular file dan path relatif. Ekstrak artifact terverifikasi ke releases; normalisasikan direktori root dan parent yang dibuat tar agar dapat dibaca UID runtime:

```bash
# Isi ID nyata dari release.json/artifact yang sudah diverifikasi.
release_id=ulaundry-2026.11.29-r1-linux-amd64
sudo tar --no-same-owner --no-same-permissions -xzf "$release_id.tar.gz" -C /srv/ulaundry/releases
sudo chown -R root:root "/srv/ulaundry/releases/$release_id"
sudo find "/srv/ulaundry/releases/$release_id" -type d -exec chmod 0755 {} +
sudo find "/srv/ulaundry/releases/$release_id" -type f -exec chmod 0644 {} +
sudo chmod 0755 "/srv/ulaundry/releases/$release_id/bin/ulaundry-server" "/srv/ulaundry/releases/$release_id/bin/ulaundry-migrate" "/srv/ulaundry/releases/$release_id/bin/ulaundry-admin" "/srv/ulaundry/releases/$release_id/deploy/smoke.sh"
cd "/srv/ulaundry/releases/$release_id"
sha256sum -c SHA256SUMS
```

ID wajib berasal dari builder dan tidak mengandung slash/path traversal; jangan memakai command recursive di atas terhadap path yang belum diverifikasi. Jangan mengekstrak di atas rilis existing atau menghapus rilis aktif. Pada upgrade gunakan direktori baru.

## Environment dan database

Salin `deploy/server.env.example` dan `deploy/migrate.env.example` ke lokasi di atas dengan `install -m 0600`, lalu isi secara privat memakai `sudoedit`; jangan memakai password pada command line/history/Git. Contoh sengaja kosong pada secret sehingga startup gagal sampai diisi. File mengikuti sintaks EnvironmentFile systemd, tanpa `export`, shell substitution atau perluasan `$VAR`; pakai nilai literal. Secret acak independen minimal 32 byte JWT/cookie dan password DB non-placeholder minimal 16 byte. Jangan menaruh `.env` dalam rilis: aplikasi memakai cwd rilis dan dapat membaca `.env` bila operator menambahkannya.

Instal awal dari direktori rilis terverifikasi, hanya jika kedua file belum ada. Pada upgrade, tinjau diff contoh dan edit config existing; jangan menyalin contoh kosong di atas credential aktif.

```bash
sudo test ! -e /etc/ulaundry/server.env && sudo test ! -e /etc/ulaundry/migrate.env &&
  sudo install -o root -g root -m 0600 deploy/server.env.example /etc/ulaundry/server.env &&
  sudo install -o root -g root -m 0600 deploy/migrate.env.example /etc/ulaundry/migrate.env
sudoedit /etc/ulaundry/server.env /etc/ulaundry/migrate.env
# CA PostgreSQL diperoleh melalui kanal tepercaya; hanya sertifikat publik.
sudo install -o root -g root -m 0644 /path/verified-postgres-ca.pem /etc/ulaundry/postgres-ca.pem
sudo stat -c '%U:%G %a %n' /etc/ulaundry/*.env /etc/ulaundry/postgres-ca.pem
```

Ganti domain pada PUBLIC_BASE_URL, TRUSTED_ORIGINS dan JWT_ISSUER menjadi origin HTTPS **yang sama**, tanpa path. Cookie Secure=true, SameSite=lax dan issuer/audience/TTL exact tetap. STATIC_DIR=./frontend dengan WorkingDirectory=/srv/ulaundry/current membuat aset berasal dari cwd rilis yang dibuka saat proses start; binary dan aset tidak diarahkan ke folder terpisah. Bind server tetap 127.0.0.1:8080.

DB_HOST harus cocok sertifikat PostgreSQL existing; verify-full dan CA eksplisit wajib. Pastikan CA dapat dibaca kedua UID dan kebijakan pg_hba/network mengizinkan host aplikasi. Konfirmasi TLS server/role/backup pada infrastruktur pemilik; jangan menurunkan SSL mode untuk melewati guard. Runtime `ulaundry_app` tanpa superuser/DDL, hanya hak bisnis/session/audit yang dibutuhkan pada [security.md](security.md). `ulaundry_migrator` berhak migration/ownership schema yang ditinjau; jangan memakai credential itu pada server.env. Provisioning role/grants tidak dijalankan otomatis dan belum diverifikasi pada DB produksi.

DBA menyiapkan role LOGIN khusus tanpa superuser, CREATEDB, CREATEROLE, BYPASSRLS atau keanggotaan role istimewa. Beri CONNECT ke DB aplikasi untuk kedua role. Pastikan runtime tidak memiliki tabel, skema atau database dan tidak mendapat CREATE melalui PUBLIC atau role lain. Setelah migration sukses, jalankan dengan role yang memiliki objek:

```bash
psql -X -v ON_ERROR_STOP=1 -h postgres.internal.example -U ulaundry_migrator -d ulaundry -f deploy/runtime-grants.sql
```

Gunakan koneksi psql dengan `PGSSLMODE=verify-full`, `PGSSLROOTCERT` yang benar dan prompt atau passfile privat. Ulangi grant yang sudah direview setelah perubahan skema. Jalankan pemeriksaan [checklist rilis](release-checklist.md) dengan role yang benar-benar dipakai server.

## systemd, migration dan aktivasi

Prasyarat runtime Ubuntu: CA trust/timezone OS, curl, Nginx, systemd dan konektivitas PostgreSQL; PostgreSQL tidak perlu dipasang ulang di web server. Binary CGO=0 tidak memerlukan Go/libpq pada runtime. Periksa architecture (`uname -m`) dan checksum ELF yang benar.

Pasang unit terlampir sebagai `/etc/systemd/system/ulaundry.service` dan `/etc/systemd/system/ulaundry-migrate@.service`. Server Type=exec/non-root, filesystem read-only, tanpa capability, NoNewPrivileges, private tmp/devices, pembatasan kernel/address families dan journal. Restart on-failure 5s, maksimum 5 start/60s. ExecStartPost hanya probe GET readiness dengan timeout/retry terbatas; tidak melakukan transaksi. TimeoutStopSec=20s lebih panjang dari HTTP_SHUTDOWN_TIMEOUT=5s. Sesuaikan keduanya bersama bila DB membutuhkan drain lebih lama.

```bash
# Dari cwd rilis. Tinjau diff unit existing dan simpan salinan privat sebelum upgrade.
sudo install -o root -g root -m 0644 deploy/systemd/ulaundry.service /etc/systemd/system/ulaundry.service
sudo install -o root -g root -m 0644 deploy/systemd/ulaundry-migrate@.service /etc/systemd/system/ulaundry-migrate@.service
```

Maintenance adalah unit oneshot **tidak di-enable saat boot**, memakai UID/env terpisah dan status → up → status dari binary kandidat. Conflicts=ulaundry.service menghentikan writer; memulai migration adalah tindakan maintenance, bukan pemeriksaan read-only.

Prosedur [backup/restore Hari 27](backup-restore.md) mencakup root privat, jadwal, retention, pemulihan secret terpisah dan drill sintetis. Backup/restore produksi dan kesiapan storage/off-host tetap harus diverifikasi pada infrastruktur pemilik.

Urutan upgrade setelah backup **dan restore salinan terverifikasi**, serta persetujuan maintenance:

1. Catat rilis aktif, schema, config dan transaksi yang belum pasti. Tahan akses pengguna pada ingress yang sudah diotorisasi dan sisakan akses operator untuk smoke. Pertahankan pembatasan itu selama migrasi, startup dan penerimaan. Hentikan service, tunggu drain dan rekonsiliasi pembayaran yang tidak pasti.
2. Inspeksi `release.json` dan jalankan pemeriksaan status read-only sebagai UID maintenance. Verifikasi unit migrator dengan nama instance kandidat agar `%i` menunjuk direktori rilis yang sudah tersedia.
3. Terapkan pending migration melalui unit kandidat dan tinjau grant runtime. Runner dan startup menolak histori dengan versi/urutan/checksum berbeda. Sesudah up semua versi sampai 12 harus applied. Readiness berikutnya memeriksa koneksi dan draining. Pertahankan histori dan checksum migrasi.
4. Ubah symlink current secara atomik **saat writer berhenti**, lalu start, probe dan smoke sebelum membuka kembali trafik. Jangan otomatis memulihkan binary lama bila migration gagal atau schema berubah; ikuti rollback di bawah.

```bash
(
  set -euo pipefail
  candidate="/srv/ulaundry/releases/${release_id:?Isi ID artifact terverifikasi}"
  sudo systemd-analyze verify "ulaundry-migrate@$release_id.service"
  sudo systemctl daemon-reload
  sudo systemctl stop ulaundry.service
  sudo systemd-run --wait --pipe --collect -p User=ulaundry-maint -p Group=ulaundry-maint \
    -p EnvironmentFile=/etc/ulaundry/migrate.env --working-directory="$candidate" \
    "$candidate/bin/ulaundry-migrate" -timeout 30s status
  sudo systemctl start "ulaundry-migrate@$release_id.service"
  sudo journalctl -u "ulaundry-migrate@$release_id.service" --no-pager -o cat
  sudo systemd-run --wait --pipe --collect -p User=ulaundry-maint -p Group=ulaundry-maint \
    -p EnvironmentFile=/etc/ulaundry/migrate.env --working-directory="$candidate" \
    "$candidate/bin/ulaundry-migrate" -timeout 30s status |
    awk '{ print } $2 != "applied" { invalid=1 } END { exit (invalid || NR != 12) }'
)
```

Lanjutkan setelah blok migrasi berhasil. Terapkan grant runtime yang sudah direview. Ikuti [database](database.md) jika ada data legacy. Untuk fresh install, buat owner pertama dari terminal privat:

```bash
sudo systemd-run --wait --pty --collect -p User=ulaundry-maint -p Group=ulaundry-maint \
  -p EnvironmentFile=/etc/ulaundry/migrate.env --working-directory="/srv/ulaundry/releases/$release_id" \
  "/srv/ulaundry/releases/$release_id/bin/ulaundry-admin" bootstrap-owner -username owner -name "Owner"
```

Setelah status, grant dan bootstrap sesuai kebutuhan telah diperiksa, verifikasi unit server ketika symlink sudah tersedia. Jika langkah ini gagal, pertahankan maintenance dan gunakan prosedur rollback kompatibel di bawah.

```bash
(
  set -euo pipefail
  live=/srv/ulaundry/current
  sudo test ! -e "$live" || sudo test -L "$live"
  sudo test ! -e "$live.next"
  sudo test ! -L "$live.next"
  sudo ln -s "releases/${release_id:?Isi ID artifact terverifikasi}" "$live.next"
  sudo mv -Tf "$live.next" "$live"
  sudo systemd-analyze verify ulaundry.service
  sudo systemctl start ulaundry.service
  bash "$live/deploy/smoke.sh" http://127.0.0.1:8080 ulaundry.example.com
)
```

Selesaikan smoke proxy dan penerimaan terotorisasi sebelum membuka trafik. Setelah penerimaan lulus, jalankan `sudo systemctl enable ulaundry.service`. Unit migrator dijalankan manual sebagai bagian maintenance.

## Nginx dan Cloudflare Tunnel

Alur: browser HTTPS → Cloudflare → connector lokal → `127.0.0.1:9080` Nginx → `127.0.0.1:8080` Go → PostgreSQL TLS. Tidak perlu membuka port 80/443/8080/9080 ke Internet. Template ini mengasumsikan connector pada host yang sama; connector terpisah memerlukan desain TLS origin/firewall yang ditinjau, bukan bind publik atau noTLSVerify.

Render domain yang sama pada `deploy/nginx/ulaundry.conf.example`, instal ke `/etc/nginx/sites-available/ulaundry`, lalu link ke sites-enabled **setelah meninjau konfigurasi Nginx existing**. Config dimuat dalam http{}, mempunyai default vhost penolak Host lain, batas body 64 KiB, timeout dan no-store. Seluruh aset tetap melalui Go supaya allowlist/security headers/privacy checks tidak terlewati. Cookie, Origin, Sec-Fetch-Site, CSRF dan Idempotency-Key diteruskan; forwarding/client-IP dan caller request ID tidak dipercaya. Tidak ada response cache, body/response spooling, error interception atau retry upstream untuk transaksi. Access log dimatikan dan error URL Nginx dibuang; diagnosis request memakai log Go beredaksi.

```bash
sudo nginx -t
# Reload hanya konfigurasi yang disetujui pada host target.
sudo systemctl reload nginx
bash "/srv/ulaundry/releases/$release_id/deploy/smoke.sh" http://127.0.0.1:9080 ulaundry.example.com
```

Template `deploy/cloudflared/ulaundry.yml.example` memetakan hostname exact ke Nginx dengan httpHostHeader yang sama dan catch-all 404. UUID nol dan credentials-file adalah placeholder; simpan credential JSON privat di `/etc/cloudflared/ulaundry-tunnel.json`, root:group connector 0640, serta directory/config yang hanya dapat ditulis root. Pertahankan UID connector non-root existing. Jangan memasukkan account cert.pem/token/JSON credential ke artifact atau Git. Jangan mengganti service/config shared connector tanpa meninjau aplikasi lain.

Jika connector existing dikelola melalui dashboard/token, mapping hostname/service/httpHostHeader yang sama menjadi perubahan konfigurasi remote yang perlu disetujui. File lokal contoh ini tidak menggantikan konfigurasi remote dan tidak memerlukan token dummy untuk validasi ingress offline. Identitas tunnel, domain final dan jenis pengelolaan connector harus dikonfirmasi sebelum aktivasi.

Go melihat peer Nginx loopback, sehingga limiter peer login/tracking dibagi seluruh trafik host ini: default login 10/menit dan tracking 60/menit per proses/peer. Ini harus dinilai terhadap jumlah staf/pengunjung; jangan mempercayai forwarding header atau menaikkan batas tanpa review. Kontrol edge per-klien, jika dibutuhkan, adalah perubahan Cloudflare terpisah yang memerlukan otorisasi.

Pemeriksaan berikut lokal dan tidak membuat DNS atau koneksi tunnel:

```bash
cloudflared --config /etc/cloudflared/ulaundry.yml tunnel ingress validate
cloudflared --config /etc/cloudflared/ulaundry.yml tunnel ingress rule https://ulaundry.example.com/login.html
```

Published hostname/DNS, pemasangan/restart connector, Always Use HTTPS/edge TLS dan cache rules Cloudflare memerlukan otorisasi terpisah. Bypass cache **seluruh hostname ULaundry** (terutama API/session/struk/tracking/report serta HTML/JS/worker); jangan mengaktifkan Cache Everything/HTML rewrite/Rocket Loader pada hostname ini. Jangan mengandalkan header saja bila rule edge menimpanya. Log/analytics Cloudflare/proxy harus tidak merekam token tracking/query/header/body sensitif. Cookie/HSTS mengikuti PUBLIC_BASE_URL HTTPS, bukan header forwarding. HTTP lokal hanya hop loopback setelah koneksi terenkripsi Cloudflare; ini bukan dukungan akses browser HTTP untuk login produksi.

## Logs, health dan restart

```bash
sudo systemctl status ulaundry.service --no-pager
sudo journalctl -u ulaundry.service --since '-15 min' -o cat
curl --noproxy '*' --max-time 4 -i http://127.0.0.1:8080/api/health/live
curl --noproxy '*' --max-time 4 -i http://127.0.0.1:8080/api/health/ready
```

Journald menerima structured stdout/stderr; retention/persistence/disk cap ditetapkan operator tanpa mengubah policy semua service diam-diam. Tidak ada file log aplikasi yang harus ditulis UID runtime. Peringatan nginx -t/master startup tidak menggantikan request log Go. Probe live tidak bergantung DB; ready 503 saat DB gagal/timeout/draining. ExecStartPost hanya memeriksa saat start, bukan watchdog/restart otomatis karena DB sementara putus. Setelah memperbaiki penyebab start limit, gunakan `systemctl reset-failed ulaundry` lalu start sekali. Detail kelas error, metrics owner dan insiden ada di [runbook.md](runbook.md).

## Rollback binary, aset dan schema

- Pertahankan config/secrets/CA terpisah dari rilis. Catat perubahan config yang harus dikembalikan bersama binary; jangan merotasi key sebagai bagian rollback rutin atau menghidupkan kembali kontrol auth lama.
- Pilih source/artifact sebelumnya yang benar-benar kompatibel dengan schema **saat ini** dan kontrol keamanan yang disyaratkan. Policy/current schema/checksum migrator lama harus diperiksa. Rollback ke catalog yang lebih tua dari DB ditolak; pertahankan schema dan lakukan forward fix. Restore DB hanya rencana recovery pemilik dengan verifikasi/rekonsiliasi, bukan rollback binary otomatis.
- Untuk rollback frontend, **bangun rilis baru dari checkout bersih commit rollback dengan ID baru**, toolchain/policy build yang sama. Gunakan revisi yang sudah memiliki packaging ini sebagai baseline rollback; revisi sebelum baseline memerlukan peninjauan/paket forward fix. Binaries/aset lama dipulihkan sebagai satu paket, tetapi worker mendapat versi baru. Bandingkan checksum binary terhadap artifact lama untuk memastikan hasil build yang diharapkan. Jangan hanya mengganti sw.js atau menyalin binary di atas current.
- Stage dan verifikasi artifact rollback baru, hentikan writer, periksa schema tanpa menjalankan up/down baru, flip symlink atomik, start dan smoke. Bila schema tetap 12, artifact schema 12 yang kompatibel dapat dipilih; kesamaan angka bukan bukti compatibility data/semantik bila ada perubahan lain. Simpan rilis gagal untuk investigasi.
- Konfigurasi systemd/Nginx/Tunnel berada di `/etc`, sehingga perubahan symlink tidak memulihkannya. Simpan salinan config privat root-only sebelum upgrade; tinjau compatibility env/directive dan pulihkan hanya perubahan yang terkait rilis bila diperlukan. Jalankan ulang systemd verify, daemon-reload dan nginx -t sebelum reload config yang disetujui. Jangan memulihkan credential lama secara otomatis.
- Aktifkan update/reload PWA secara manual setelah transaksi tidak pasti diselesaikan; jangan membersihkan cache/sesi pelanggan secara global. [pwa.md](pwa.md) menjelaskan waiting/update/rollback dan versi unik.

Contoh aktivasi rollback sesudah gate compatibility di atas lulus (artifact rollback sudah diekstrak dengan ID baru):

```bash
(
  set -euo pipefail
  rollback="/srv/ulaundry/releases/${rollback_id:?Isi ID artifact rollback terverifikasi}"
  live=/srv/ulaundry/current
  sudo systemctl stop ulaundry.service
  sudo systemd-run --wait --pipe --collect -p User=ulaundry-maint -p Group=ulaundry-maint \
    -p EnvironmentFile=/etc/ulaundry/migrate.env --working-directory="$rollback" \
    "$rollback/bin/ulaundry-migrate" -timeout 30s status |
    awk '{ print } $2 != "applied" { invalid=1 } END { exit (invalid || NR != 12) }'
  sudo test -L "$live"
  sudo test ! -e "$live.next"
  sudo test ! -L "$live.next"
  sudo ln -s "releases/$rollback_id" "$live.next"
  sudo mv -Tf "$live.next" "$live"
  sudo systemd-analyze verify ulaundry.service
  sudo systemctl start ulaundry.service
  bash "$live/deploy/smoke.sh" http://127.0.0.1:8080 ulaundry.example.com
  bash "$live/deploy/smoke.sh" http://127.0.0.1:9080 ulaundry.example.com
)
```

Setiap command/gate yang gagal menghentikan urutan; jangan menyalin seluruh blok sebagai otomasi tanpa penanganan error. Tidak menjalankan migration up saat rollback binary. Jika DB sudah berubah di luar compatibility, pertahankan maintenance dan pilih forward fix atau recovery DB yang diotorisasi; restore dapat kehilangan transaksi setelah backup dan memerlukan rekonsiliasi ledger.

## Checklist deployment dan smoke

- [ ] Domain, Ubuntu/CPU, lokasi connector, DB TLS/CA/role, akses host dan maintenance disetujui pemilik; otorisasi publik/Cloudflare terpisah tersedia sebelum exposure.
- [ ] Commit bersih, dirty=false, toolchain/target/version/schema/worker tercatat; checksum archive/payload dan asal artifact diverifikasi.
- [ ] Backup dan restore salinan terverifikasi, legacy/cutover serta kandidat rollback kompatibel ditinjau; transaksi/key pending direkonsiliasi.
- [ ] UID/env/CA/release permissions benar; runtime tidak dapat menulis rilis atau membaca env maintenance; port hanya loopback, Nginx config existing tidak tertimpa.
- [ ] Migration status/up/status berhasil dan schema sesuai policy sebelum start; tidak ada bootstrap/seed/reset akun nyata tanpa kebutuhan terkontrol.
- [ ] systemd verify dan nginx -t pada host target lulus; connector ingress validate/rule benar; restart policy, grace dan journal retention diperiksa.
- [ ] Smoke script loopback 8080 dan 9080 lulus: live/ready beserta JSON status, login/CSP, manifest/MIME, worker/MIME sesuai tepat `release.json` artifact kandidat, anonymous receipt/metrics 401 dan `.env` 404. Script hanya read, tanpa login/POST atau akses publik; memakai metadata di paket tempat script berada.
- [ ] Jalankan alur tulis fixture, backup, dan rollback di staging terisolasi. Setelah aktivasi terotorisasi, periksa HTTPS, cookie, cache, health, akses role dan log pada origin target. Data fixture dan posting demo tetap pada DB staging.

## Verifikasi lokal dan batas bukti

`go test ./cmd/release ./internal/config -count=1 -timeout=60s` memeriksa packaging/checksum/path/guard serta config production sintetis. `go test ./internal/http -run '^TestReleaseAssetAllowlistMatchesServer$' -count=1 -timeout=45s` memastikan paket dan server menyajikan daftar aset yang sama. Build dua kali ke output berbeda dengan ID/source yang sama lalu bandingkan checksum untuk bukti repeatability. Tidak membutuhkan full suite/UI karena packaging tidak mengubah runtime wiring.

Pemeriksaan Linux terisolasi memakai alat yang tersedia pada host test, tanpa start/enable service, koneksi DB atau perubahan Cloudflare: systemd-analyze verify pada salinan unit dengan path fixture, cloudflared ingress validate/rule, serta nginx -t/proxy smoke dengan config/prefix/port loopback fixture. Jalankan pemeriksaan konfigurasi final pada host pemilik juga; dukungan directive/sandbox dan unit dependencies bergantung OS. Hasil nyata dan bagian yang belum diverifikasi dicatat pada [laporan Hari 26](progress/day-26.md).

Helper resmi memakai Python 3 stdlib pada Linux **non-root**, Nginx/systemd-analyze/cloudflared yang sudah disediakan, artifact yang sudah diekstrak dan direktori kerja test yang dapat ditulis. Gunakan host test dengan port 8080/9080 kosong; helper menolak root dan tidak menghentikan listener existing:

```bash
python3 scripts/check-deployment.py /path/test/ulaundry-2026.11.29-r1-linux-amd64 --nginx /usr/sbin/nginx --work-dir /path/test/work
```

Helper tidak menginstal paket, mengeksekusi unit, membuka tunnel, login atau menulis DB. Ia menjalankan binary dalam mode gagal-konfigurasi sebelum DB dan proxy dengan backend sintetis, bukan acceptance aplikasi dengan database. Tautan laporan historis/README pada dokumentasi paket merujuk repository source, bukan seluruh histori yang ikut dikemas.

Checker juga menolak respons health salah dan worker rilis lain meskipun HTTP 200. Bukti non-root Linux tidak membuktikan sandbox systemd aktif; unit tidak dijalankan oleh checker. Cache build Windows dapat diarahkan ke workspace bila cache profil tidak dapat diakses: `$env:GOCACHE='F:\project\ulaundry\.cache\go-build'`; ini tidak mengubah konfigurasi global.

Referensi resmi: [systemd execution/environment/sandbox](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html), [Nginx proxy dan retry](https://nginx.org/en/docs/http/ngx_http_proxy_module.html), [Cloudflare local-managed ingress](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/). Tidak ada klaim deployment publik/restore/produksi teruji hanya dari build atau konfigurasi contoh.
