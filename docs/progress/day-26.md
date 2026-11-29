# Laporan Hari 26 — Paket Deployment Ubuntu

## Tindakan — Hasil

- Pola deployment — binary Go + systemd dipilih sesuai target repository; PostgreSQL existing, Nginx dan Cloudflare Tunnel lokal tetap digunakan. Tidak menambah Compose/Kubernetes atau mengubah runtime wiring aplikasi.
- Production packaging — `cmd/release` membangun server, migrator dan admin Linux CGO=0 dengan toolchain persis go.mod, dependency terverifikasi, flags reproducible dan frontend allowlist. Satu tar.gz berisi 65 file reguler, metadata commit/target/schema/worker dan checksum; env nyata, source, credential dan dump tidak dikemas. Worker diberi versi unik pada salinan paket tanpa mengubah source.
- Operasi Ubuntu — dua unit systemd memisahkan UID/env runtime dan maintenance; lokasi env privat, permission, migration status/up/status, aktivasi symlink, readiness, restart terbatas dan akses journal terdokumentasi. Rilis immutable menyatukan binary dan static assets.
- Proxy dan Tunnel — template Nginx bind loopback 9080 menuju Go 8080, tanpa cache/retry transaksi; mapping hostname exact dan catch-all 404 tersedia. `ulaundry.example.com`, UUID dan hostname DB tetap placeholder tanpa secret nyata.
- Rollback — panduan mengharuskan schema/catalog/checksum kompatibel, pemulihan binary+aset melalui paket ber-ID/worker baru, serta review config `/etc` secara terpisah. Down/restore DB tidak dijalankan otomatis; schema tidak kompatibel memerlukan forward fix atau recovery terotorisasi dengan rekonsiliasi transaksi.
- Checklist dan smoke — panduan menyediakan gate deployment/backup/rollback serta script read-only loopback. Smoke memeriksa health JSON, CSP, MIME, versi worker tepat sesuai artifact, anonymous receipt/metrics 401 dan `.env` 404.

## Verifikasi

- `go test ./cmd/release ./internal/config -count=1 -timeout=60s` — lulus; mencakup archive deterministik/checksum/path, kontrol environment build dan template production sintetis dengan penolakan secret kosong. GOCACHE diarahkan ke `.cache/go-build` workspace karena cache profil tidak dapat diakses sandbox.
- `go test ./internal/http -run '^TestReleaseAssetAllowlistMatchesServer$' -count=1 -timeout=45s` dan `go vet ./cmd/release` — lulus. Allowlist paket cocok dengan server; tidak mengubah handler atau wiring runtime.
- Build Linux amd64 dua kali memakai Go 1.27.3, ID `day26-20261129-local` dan `--allow-dirty` — berhasil, kedua archive mempunyai SHA-256 `636031aaf8712689d203d10baffbd5943bdee1dbc1857428276bc761fb9717a3`. Output berada di `.cache/day26-20261129-a` dan `-b` di luar Git repository; metadata schema 12..12, `dirty=true`. Build tanpa allow-dirty pada worktree ini ditolak sesuai guard produksi.
- Pemeriksaan archive dan payload pada WSL Ubuntu 24.04 amd64 sebagai UID 65534 — checksum archive/payload, 65 file, path relatif, mode binary/script 0755 dan file 0644 valid; ketiga ELF dapat dieksekusi non-root. Startup server tanpa konfigurasi production berhenti sebelum DB; migrator/admin diperiksa melalui help tanpa koneksi DB.
- `scripts/check-deployment.py` pada WSL tersebut — lulus dengan systemd 255, Nginx 1.24.0 Ubuntu dari paket yang diekstrak di cache, dan cloudflared 2026.11.0. Dua unit lolos `systemd-analyze verify` dengan path fixture; ingress validate/rule cocok untuk hostname exact dan catch-all, tanpa menjalankan service/tunnel.
- Nginx `-t` dan proxy smoke loopback — lulus dengan backend sintetis; cookie/Origin/CSRF/idempotency diteruskan, forwarding IP dibuang, respons 503 tidak diintersep/retry, body lebih dari 64 KiB ditolak 413 sebelum upstream dan Host asing 404. Smoke menolak worker rilis lain serta health salah meskipun HTTP 200. Proses fixture ditutup setelah pemeriksaan.
- Review dokumentasi, diff whitespace dan Git status — diperiksa; perubahan existing dipertahankan. Tidak menjalankan full suite/UI/PostgreSQL integration karena tidak ada perubahan aplikasi/schema/transaksi. Tidak melakukan commit, push, deployment publik atau perubahan Cloudflare.

## Perubahan Penting

- `cmd/release`, `deploy/assets.list`, `deploy/schema.json`, `.gitattributes` — builder, allowlist, policy compatibility dan normalisasi input Linux.
- `deploy/systemd`, `deploy/*.env.example` — unit runtime/maintenance, non-root execution dan konfigurasi tanpa secret nyata.
- `deploy/nginx`, `deploy/cloudflared`, `deploy/smoke.sh`, `scripts/check-deployment.py` — konfigurasi proxy/Tunnel, smoke sesuai artifact dan checker Linux terisolasi.
- `internal/config/deployment_test.go`, `internal/http/deployment_test.go` — bukti template production dan kesesuaian aset.
- `docs/deployment.md`, README, arsitektur dan runbook — instruksi build/operasi/rollback, checklist serta batas bukti; laporan ini mencatat hasil Hari 26 pada 29 November 2026 WITA.

## Risiko atau Sisa Pekerjaan

- Domain, Ubuntu/CPU host pemilik, lokasi dan jenis pengelolaan connector, DB TLS/CA/role serta maintenance belum dikonfirmasi. Mapping contoh harus dirender dan diperiksa pada host target sebelum aktivasi terotorisasi.
- Artifact lokal ditandai dirty karena perubahan repository belum dikomit; bukan artifact rilis yang disetujui. Rilis produksi memerlukan commit bersih yang direview dan build ulang dengan ID unik. Tidak ada binary atau archive yang dimasukkan ke Git.
- Unit tidak dijalankan oleh systemd; sandbox/permission host Linux sebenarnya, TLS/izin PostgreSQL, migration data nyata, backup/restore drill, rollback drill dan alur acceptance HTTPS/Android/printer belum diverifikasi. Backend sintetis hanya membuktikan konfigurasi proxy/smoke.
- Readiness memeriksa ping DB, bukan schema compatibility. Aplikasi melihat peer Nginx loopback sehingga limiter per-peer dibagi seluruh pengunjung; evaluasi kapasitas staf dan kebijakan edge memerlukan review terpisah. Tidak ada blocker implementasi lokal yang diketahui; kesiapan produksi menyeluruh tidak diklaim.
