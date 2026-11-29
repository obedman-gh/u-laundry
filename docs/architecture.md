# Arsitektur ULaundry — hari 26

Go/net/http, PostgreSQL dan frontend sederhana dipertahankan. Service/use case kini aktif pada composition root dan handler. Tidak ada SQL, handle DB, atau pengaturan transaksi dalam handler. Ini belum merupakan bukti kesiapan produksi atau migrasi data operasional.

Hari 26 menambah packaging tanpa perubahan runtime wiring: cmd/release membangun tiga ELF Linux CGO=0 dan mengemas frontend allowlist dengan worker versi rilis, metadata/checksum serta policy schema. Deployment memakai release directory immutable + symlink current; systemd memisahkan UID/env runtime dan maintenance. Nginx serta connector Tunnel satu host mengakses loopback, PostgreSQL tetap TLS existing. Domain/host aktual belum ditetapkan. Template, urutan maintenance dan compatibility/rollback ada di [deployment.md](deployment.md); tidak ada Compose/Kubernetes, DB baru atau public deployment.

Hari 25 menambah `internal/telemetry` berbasis slog/std-library: logger JSON, context label request dan registry metrics dengan mutex serta batas series. Router menetapkan label dari pola route terdaftar sebelum CORS/auth/body-limit; path mentah, query, token, identitas dan header tidak masuk log/label. RequestContext terluar menerbitkan request ID, merekam status/durasi/klasifikasi dan memulihkan panic sebelum respons; setelah respons dimulai koneksi di-abort dengan ErrAbortHandler. ErrorLog net/http memakai adapter yang membuang pesan mentah.

Health dipisah: liveness tanpa dependency, readiness membatasi PingContext dengan context timeout dan memeriksa flag draining sebelum/sesudah ping. `/api/health` tetap alias readiness. App mengubah readiness saat shutdown, menguras request dengan deadline, memaksa close HTTP bila perlu lalu menutup DB; semua error cleanup dipropagasikan dan dicatat sebagai klasifikasi aman. HTTP timeouts/pool/connect/ping existing tetap terkonfigurasi; readiness timeout harus lebih pendek dari write timeout.

Metrics JSON hanya owner aktif melalui service Operations dengan permission ManageConfiguration existing dan access-denial audit. Snapshot request count/duration/error, pool sql.DB.Stats dari callback composition root dan tiga counter bisnis non-sensitive tersimpan dalam proses. Handler menambah counter order/payment/refund sesudah use case sukses, hanya untuk hasil non-replay; tidak mengubah service transaction/ledger/audit. Counter bukan fakta finansial persisten dan dapat hilang saat restart. Tidak ada exporter publik, polling goroutine, dependency atau migration baru. Kontrak operasional, batas bukti dan pemulihan ada di [runbook.md](runbook.md).

Frontend Hari 18–22 memakai `frontend/ui/` untuk tokens/komponen/shell dan modul session bersama, ditambah CSS/JavaScript per halaman. HTML login/antrean/staf tidak memuat blok inline; URL dan handler bisnis tetap. Halaman terlindungi memakai ULaundrySession untuk pemeriksaan sesi terdeduplikasi, transport cookie/CSRF, logout dan expiry; UI menyembunyikan konten selama pemeriksaan atau sesudah sesi berakhir. Permission tetap di service/API. POS memisahkan validasi/perkiraan BigInt pada pos-model.js dari DOM/command lifecycle pada pos.js; total final dan snapshot tetap dihitung/disimpan service order existing. Key/body pending hanya di memori tab, tanpa antrean offline. Antrean memakai queue-model.js untuk validasi snapshot/izin dan queue.js untuk DOM/command lifecycle. Search ID/nama difilter di repository sebelum pagination; saldo detail berasal dari order snapshot. Payment/refund tetap memakai transaksi existing; konflik memerlukan refresh dan peninjauan ulang, sementara hasil tidak pasti menahan key/body yang sama. Receipt privat dirender html/template dengan CSS fisik 58/80 mm dan script lokal, tanpa inline event handler. Dashboard membaca endpoint laporan existing untuk owner/admin; cashier hanya shift sendiri. reports-model.js memvalidasi nilai/snapshot dan rentang WITA; dashboard.js mengelola summary, tabel berhalaman, CSV dari server dan states. shifts.js mempertahankan transaksi kas dengan intent idempotent yang dibekukan saat hasil tidak pasti. Semua pembacaan laporan mempunyai metadata sendiri, tanpa snapshot gabungan lintas request. Seluruh aset lokal tanpa build frontend/dependency baru; server masih memakai STATIC_DIR/http.Dir, belum embed.FS. Lihat [ui.md](ui.md) untuk komponen dan batas verifikasi frontend.

PWA Hari 23 menambahkan manifest/ikon, `sw.js`, offline shell dan panel `frontend/pwa/` tanpa mengubah wiring Go. Cache hanya sembilan aset publik yang ditetapkan saat install; halaman bisnis/API tetap jaringan, tanpa queue tulis. Worker baru menunggu aktivasi pengguna dan reload manual; setiap rilis/rollback memerlukan versi unik. Syarat HTTPS/proxy, batas offline, bukti browser fixture dan recovery ada di [pwa.md](pwa.md).

## Arah dependency yang sudah tersedia

```text
cmd/server
  -> config + platform.OpenDatabase
  -> postgres.New(pool) + clock/ID/token/password/JWT adapters
  -> service.Customers / Catalog / Orders / Payments / Shifts / Tracking / Reports / Auth / Health
  -> app.New(settings, pool, handler.Dependencies)

handler -> use-case interfaces -> service -> repository contracts -> domain
postgres -> repository + domain + database/sql + lib/pq -> PostgreSQL
middleware -> JWT validation + actor ID in context
```

`cmd/server` menyusun dependency konkret. App hanya memiliki lifecycle server/pool dan router; pool ditutup setelah HTTP drain. Handler menerima interface use case untuk decode/response/template. Service tidak mengimpor HTTP, database/sql atau adapter postgres. Repository contracts mengimpor domain, bukan adapter. Domain hanya standard library. Tidak ada DB global, framework DI atau dependency baru.

## Pemilik workflow

Audit Hari 17: `AuditTrail` memeriksa owner aktif lalu membaca projection gabungan audit_events/auth_events melalui `AuditQueries` pada snapshot View. Handler menangani query/DTO; halaman menggunakan safe DOM. Adapter append audit menambahkan korelasi HTTP server atau ID acak untuk command, serta menyimpan metadata domain bertipe. Semua mutasi bisnis tetap mengirim audit dalam transaksi semula. credentials_verified dibedakan dari login_success atomik registrasi sesi. Detail batas/retensi/upgrade pada [audit.md](audit.md).

| Service | Intent dan hasil |
|---|---|
| Customers | Memuat staf aktif, membuat/menormalisasi customer, menyimpan dan mengaudit dalam satu transaksi |
| Catalog | Owner/admin mengonfigurasi layanan baru atau memperbarui harga/satuan/durasi/aktif dengan lock + expected version; menyimpan audit |
| Orders | Mengambil customer/katalog/actor tepercaya, menghitung total/snapshot domain, membuat hash tracking dan audit; change status/cancel memakai lock/version dan aturan domain |
| Payments | Memuat actor/order, mengunci sebelum replay, memvalidasi payment/refund, lalu menyimpan receipt + ledger + version + audit dalam satu transaksi; history privat |
| Shifts | Membuka satu shift aktif per pencatat, mengunci shift untuk mutasi/close, rekonsiliasi tunai dan laporan harian WITA; mutasi sendiri dan baca semua hanya owner/admin |
| Tracking | Hash token valid → projection status/estimasi/milestone, tanpa ID pesanan, customer, kontak, catatan, layanan, harga atau payment |
| Reports | Owner/admin mendapatkan cash-flow ledger periode [from,to) dan audit akses laporan; bukan menghitung pendapatan dari label status order |
| Auth | Kredensial staf domain aktif, verifikasi bcrypt, penerbitan JWT dan audit login sukses; kegagalan username/password generik |
| Health | PingContext melalui port Pinger; handler hanya membentuk respons health |

Tidak ada service raksasa yang memuat seluruh operasi. Runtime bersama hanya clock dan generator; policy authorization/audit dipakai ulang. Get/list/receipt melewati Orders.Get/List dengan pemeriksaan staf aktif. Kontrak HTTP rinci ada di [api.md](api.md).

## Authorization intent

Use case menerima actor ID, bukan role pilihan klien. Pada setiap command, actor dimuat melalui repository di dalam transaction/view dan diperiksa active + perannya. Middleware memvalidasi JWT HS256 dari cookie HttpOnly dan sesi PostgreSQL; role/active dimuat ulang pada use case. Mutasi memerlukan Origin/CSRF. Body/header tidak dapat memilih identitas aktor; Bearer tidak diterima. Detail claims dan sesi mengikuti [security.md](security.md).

| Intent | Cashier | Admin/Owner |
|---|---|---|
| Create customer/order, perubahan progres, record payment, baca daftar/detail/struk | Ya | Ya |
| Diskon nominal | Tidak | Ya, alasan wajib |
| Configure service, cancel order, generate financial report | Tidak | Ya |
| Tracking publik | Token capability saja; tidak memberi akses internal | Token capability saja |

Pembatalan tetap hanya pada transisi domain yang sah dan saldo payment net nol; role owner bukan bypass invarian. Mengambil order harus lunas. `cancelled` tidak diterima melalui ChangeStatus; Cancel memerlukan alasan. Refund penuh hanya owner/admin sebelum pengambilan. Matriks lengkap dan pengelolaan staf mengikuti [api.md](api.md). Audit actions mencakup customer_created, service_configured, order_created/status_changed/cancelled, discount_approved, payment_recorded/refunded, report_generated dan staff_logged_in.

## Transaction boundary dan hasil

Setiap use case mutasi memakai UnitOfWork.WithinTransaction. Semua repository pada callback berbagi sql.Tx READ COMMITTED; order/configuration dikunci FOR UPDATE dan perubahan memakai version. Callback mengembalikan setiap error. Tidak ada hasil sukses, ID baru, JWT atau tracking token yang dikembalikan bila callback/commit gagal. Efek generator lokal boleh mengonsumsi ID pada percobaan yang dibatalkan; tidak ada network side effect di callback.

View memakai read-only REPEATABLE READ untuk state konsisten header/item/payment. GetOrder membangun OrderState dan RestoreOrder memvalidasi snapshot/histori tanpa membaca harga atau nama customer terkini. Service/report tidak menggunakan clock global: clock, ID dan token generator diinjeksi; bootstrap menyediakan system clock dan crypto/rand (ID 16 byte, tracking 32 byte). Waktu server dinormalisasi UTC/mikrodetik sesuai presisi PostgreSQL.

Payments mengunci order sebelum lookup key agar dua request identik tidak gagal karena saldo yang telah berubah. Replay order/key/amount/method/actor sama mengembalikan payment asli tanpa ID/audit/ledger baru. Payload bisnis berbeda menjadi conflict. Payment/ledger serta audit berada pada callback yang sama; adapter juga mengulangi pemeriksaan domain/lock sebagai pertahanan storage. UNIQUE(order_id,idempotency_key), UNIQUE ledger.payment_id dan FK komposit payment/order/amount melindungi posting. Tidak ada klaim jaminan bagi penulis SQL manual yang melanggar boundary ini.

Jika commit putus dan hasilnya tidak diketahui, retry order/payment/refund/shift dengan key dan payload semula melalui transaksi baru. Tidak ada automatic retry callback/side effect. Create customer belum memiliki idempotency key; kegagalan jaringan setelah commit harus ditinjau sebelum mengirim create customer ulang. Refund penuh satu payment tersedia sebelum pengambilan sejak schema 10; shift dan mutasi kas tersedia sejak schema 11. Koreksi lain belum tersedia. Lihat [finance.md](finance.md).

Shift memakai ledger_entries.shift_id dan receipt shift_cash_movements; payment/refund menurunkan relasi shift dari ledger immutable. Service memegang lock order lalu shift sebelum memilih waktu posting; close/mutasi hanya mengunci shift sehingga tidak membalik urutan lock. Partial UNIQUE index memastikan satu shift aktif per pencatat. Buka/tutup tidak membuat ledger uang; close menyimpan snapshot saldo/fisik/selisih dan audit atomik. Read-only REPEATABLE READ menjaga laporan beberapa query pada snapshot sama; cashier difilter actor server, owner/admin dapat membaca semua. Data historis tanpa shift/metode tetap dikenali terpisah, tanpa backfill dana fiktif. Halaman shifts memakai DOM aman, cookie/CSRF dan key retry dalam memori; tidak membuat antrean offline.

Schema 10 menambah refunds append-only dan method pada ledger. Status payment refunded diturunkan dari refund; saldo detail/daftar mengecualikan receipt refunded, sementara laporan tetap menjumlahkan DEBIT/KREDIT historis. Trigger finansial mengunci order untuk guard saldo/status/waktu dan deferred constraint mewajibkan satu ledger dengan nominal/metode/actor/waktu cocok saat commit. Payment/refund/ledger menolak UPDATE/DELETE; hak runtime harus menolak TRUNCATE/DDL. Audit tetap tanggung jawab use case transaction, bukan dibuat otomatis untuk SQL manual. Refund dan cancel adalah dua transaksi terpisah yang keduanya memeriksa invarian terkini.

## Query, error dan batas presentation

Hari 13 menambahkan port command receipt/status event pada repository yang sama. Advisory transaction lock actor/key diambil sebelum lock order untuk create/status/cancel; fingerprint operasi/payload dibandingkan sebelum replay. Receipt dan riwayat append-only disimpan atomik bersama order/audit; rollback tidak meninggalkan key yang terpakai. Replay memuat state terkini, mengembalikan applied_version terpisah dari version, dan tidak mengembalikan raw tracking token. API/history privat tetap melalui Orders dan authorization intent ReadOrders. Migration 9 memberi baseline status tanpa mengarang processing time lama dan trigger DB untuk version/graph/milestone. Rincian retry/conflict ada di [api.md](api.md#command-order-dan-riwayat-hari-13).

Semua SQL hanya di adapter PostgreSQL, memakai context dan bind. Scan/rows.Err/rows.Close/RowsAffected, commit dan rollback-relevant errors diperiksa. Error repository hanya Kind/Operation/Retryable dengan safe sentinels; driver tidak di-Unwrap ke handler. Domain errors bertipe; boundary HTTP memiliki mapping dasar validation 400, forbidden 403, not-found 404, conflict 409, deadline 504, selain itu 500 generik. Hari 08 menuntaskan DTO boundary dan error `error.code/message/request_id` dengan X-Request-ID server pada seluruh error endpoint, termasuk auth/CORS/router. Repository unavailable dipetakan 503, canceled 408 dan invalid stored data tetap 500; rincian kontrak di api.md.

Daftar memakai status/customer WHERE parameter, LIMIT default 20/maksimal 100, OFFSET nonnegatif dan created_at DESC,id DESC; nama layanan berasal dari snapshot item. Slice kosong menjadi []. Pagination offset antar-request masih dapat bergeser jika ada data baru. Layanan aktif/search customer/audit/ledger tetap kontrak repository; tidak ada generic CRUD/delete API.

Handler membatasi JSON UTF-8 64 KiB, membutuhkan application/json, menolak unknown field/multiple JSON/duplicate keys (termasuk nested dan alias kapitalisasi). Router memisahkan namespace API dari file statis, memberi JSON 404/405 dengan Allow dan HEAD tanpa body. RequestContext terluar menerbitkan correlation ID dan mengubah panic sebelum header menjadi safe 500; panic setelah respons dimulai mengakhiri koneksi. DTO create tidak memiliki harga/total/status atau actor dari klien. Struk memakai html/template escaping dan auth. Tracking hanya projection minimal, raw token diberikan sekali saat create dan tidak disimpan; database menyimpan SHA-256. Respons bisnis no-store. Hari 11 menambahkan expiry 90 hari dan rotasi privat dengan lock/version/audit; reverse proxy/access log tidak boleh mencatat raw token URL. Lihat [privacy.md](privacy.md).

Report default adalah hari berjalan WITA; rentang eksplisit RFC3339 diperbolehkan dengan batas akhir eksklusif. Inflow/outflow int64 nonnegatif; saldo dapat negatif. Satu query agregat memakai snapshot statement yang sama, kemudian audit report dalam transaksi. Overflow/kegagalan scan tidak diubah menjadi nol. Ini buku kas sederhana, bukan double-entry atau laporan revenue akrual.

## Storage dan kompatibilitas deployment

Dashboard/laporan Hari 16 memakai port `DashboardQueries` dan projection minimum order/ledger. `Reports` membaca semua query satu laporan lewat `View` REPEATABLE READ, lalu menulis audit dalam transaksi terpisah dengan pengecekan ulang izin sebelum hasil dikirim. Kegagalan query/read commit/audit menahan seluruh respons. Lima query dashboard tetap, tanpa loop query per order/shift. Handler hanya memetakan DTO atau encoding CSV berhalaman; SQL dan penghitungan uang tetap di adapter/service. Tidak ada dependency/schema baru. Laporan periode transaksi dan keadaan saat ini dibedakan pada [reports.md](reports.md); `/neraca` existing tetap memakai alur sebelumnya.

Migration 000004 menambah version layanan, order_tracking_tokens dan perluasan allowed audit actions. Constraint audit diganti dengan superset yang tetap menerima event lama; tabel/row/ID/sequence legacy tidak dikonversi atau dihapus. Migration 000001–000003 tetap immutable. Audit UPDATE/DELETE diblok trigger; hak TRUNCATE/DDL tetap harus dibatasi saat deployment.

**Server hasil hari 07 membaca/menulis tabel domain** customers/services/staff/orders/order_items/payments/ledger_entries/audit_events, bukan pesanan/kasir/keuangan. Tidak ada fallback akun legacy, import otomatis, dual-write atau penggabungan dua ledger. Akun kasir lama dan token tanpa subject tidak otomatis berlaku. Menyalin file kode ini ke server dengan data lama bukan proses import yang sah.

Sebelum aktivasi operasional: hentikan penulisan, backup dan restore salinan, inventaris/mapping akun/status/customer/layanan/payment legacy, rekonsiliasi uang, import melalui migration/command yang ditinjau, siapkan akun staf domain, verifikasi role dan pilih satu writer. Prosedur import/secure bootstrap belum dibangun; jangan menyamakan tabel domain kosong dengan hilangnya data legacy. Data asli tetap tersedia. Rollback binary lama tidak membaca transaksi baru di tabel domain; rekonsiliasi/recovery perlu direncanakan sebelum cutover. Lihat [database.md](database.md).

## Verifikasi dan risiko tersisa

Unit fake repository memeriksa calculation, authorization, dependencies/failure propagation, rollback intent, stale/forbidden transition, cancellation, payment replay, report dan privacy projection. Fake membuktikan intent, bukan rollback PostgreSQL. Satu alur integration terisolasi membuktikan payment-ledger-audit rollback saat audit gagal, retry/replay, report/tracking, serta upgrade 3→4 yang mempertahankan history/data legacy. Tidak menjalankan seluruh integration/UI/acceptance.

Frontend POS lengkap, printer, production TLS/roles/restore/import/cutover dan release checks masih terbuka. Login rate limit, cookie/CSRF/session dan safe DOM daftar sudah diperbarui pada hari 09; tidak ada klaim produksi aman. Command/bukti aktual ada di README dan [laporan hari 09](progress/day-09.md).

## Autentikasi/session hari 09

internal/security memuat policy JWT/cookie/CSRF, limiter dan port Store khusus sesi/event autentikasi. Adapter PostgreSQL Store menerapkan registrasi sesi+audit dan pencabutan+audit atomik; handler tetap tidak memiliki SQL. Auth use case existing memverifikasi credential dan audit bisnis; fingerprint credential dibawa internal ke registrasi agar perubahan password di antara fase tidak membuka sesi dari credential lama. Composition root menginjeksi satu manager ke handler/middleware; tidak ada jalur Bearer tanpa registrasi.

Migration 000005 menambah staff_sessions/auth_events dan trigger pencabutan ketika credential/role/status/username berubah. JWT hanya di cookie HttpOnly; role/active/fingerprint diperiksa pada setiap request dan permission tetap di service. Frontend tidak menyimpan JWT; GET /api/session memberi identitas/CSRF, POST /api/logout mencabut sesi persisten. Rate limit per proses dan risiko multi-instance/proxy, kebijakan password baru, audit anonim dan batas cutover dijelaskan di [security.md](security.md). Histori batas transaksi bisnis hari 07/08 tetap berlaku; policy autentikasi terbaru mengikuti bagian ini.

## Hari 11 — Tindakan — Hasil

- Customers — create/get/search/update lewat use case dan port repository; edit memakai row lock/version serta customer_updated audit atomik. Alamat hanya pada profil, snapshot order existing tetap. UI HTML/JavaScript sederhana tanpa dependency baru.
- Tracking — domain memusatkan parsing hash, kode tampilan, pesan status dan lifetime. Lookup menerima waktu clock use case untuk filter expires_at di PostgreSQL; projection SQL hanya status/estimasi. Rotasi Orders memakai order lock, expected version, penggantian hash unik dan audit dalam satu transaksi. Tidak ada jalur public receipt atau ID order publik.
- Kontrak — projection publik kini tracking_code/status/estimated_ready_at/message; milestone ready_at/collected_at dihapus. NewTracking menerima Runtime untuk clock terinjeksi. Migration 000007 dan aturan rollback dibahas di [privacy.md](privacy.md).

## Hari 12 — Tindakan — Hasil

- Catalog — create/update/list/detail/history menggunakan repository ports; owner/admin mengelola semua konfigurasi dan cashier membaca daftar aktif. Mutasi memakai row lock/version, insert revisi penuh dan audit atomik. Harga HTTP wajib eksplisit termasuk Rp0; satuan publik item dipetakan ke storage piece untuk mempertahankan snapshot existing.
- Orders — layanan dikunci menurut ID terurut sebelum domain menghitung snapshot nama/satuan/harga/jumlah/total baris serta subtotal/diskon/total. Lock yang sama menserialkan penerimaan order terhadap editor harga. Rehidrasi detail/struk memakai snapshot order, bukan join harga katalog terbaru.
- Storage — migration 000008 menambahkan urutan dan histori append-only dengan baseline. Tidak ada penyalinan ulang order, perubahan ledger atau seed dalam migration. Seed demo terpisah dari migration. Kebijakan kalkulasi ada di [business-rules.md](business-rules.md), kontrak di [api.md](api.md), upgrade/rollback di [database.md](database.md).
