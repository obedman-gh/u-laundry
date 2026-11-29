#!/usr/bin/env python3
"""ULaundry PostgreSQL operations, Python stdlib + PostgreSQL 16 CLI, Linux only."""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shutil
import stat
import subprocess
import sys
import uuid


class Refused(Exception):
    pass


MARKER = 'ULaundry PostgreSQL backups v1\n'
NAME = re.compile(r'ulaundry-\d{8}T\d{6}\.\d{6}Z-[a-f0-9]{8}')
DBNAME = re.compile(r'[a-z][a-z0-9_]{0,62}')
CONFIG_FILES = {'ulaundry.service', 'ulaundry-migrate@.service', 'nginx.conf',
                'cloudflared.yml', 'recovery.json', 'postgres-ca.pem', 'release.json'}


def require(ok, message):
    if not ok:
        raise Refused(message)


def regular(path):
    path = Path(path).absolute()
    require(path == path.resolve() and path.is_file() and not path.is_symlink(),
            'File wajib reguler, tanpa symlink/path alias.')
    require(not path.stat().st_mode & 0o022, 'File input tidak boleh group/world-writable.')
    return path


def private_dir(path):
    path = Path(path).absolute()
    require(path == path.resolve() and path.is_dir(), 'Direktori wajib ada dan tanpa symlink.')
    info = path.stat()
    require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
            'Direktori backup wajib dimiliki UID operator dengan mode 0700.')
    require(not any((p / '.git').exists() for p in (path, *path.parents)),
            'Backup tidak boleh berada dalam Git checkout.')
    return path


def root_dir(path):
    root = private_dir(path)
    require(regular(root / '.ulaundry-backups').read_text() == MARKER, 'Marker root backup tidak valid.')
    return root


@contextlib.contextmanager
def locked(root):
    # Root must be private; O_NOFOLLOW prevents following a replaced lock symlink.
    fd = os.open(root / '.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused('Operasi backup/retention lain masih aktif.') from None
        yield
    finally:
        os.close(fd)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def read_settings(path):
    settings = json.loads(regular(path).read_text())
    c = settings['connection']
    require(set(c) == {'host', 'port', 'database', 'user', 'passfile', 'sslmode', 'sslrootcert'},
            'Connection harus memakai field eksplisit; DSN/password inline tidak didukung.')
    require(DBNAME.fullmatch(c['database']) and DBNAME.fullmatch(c['user']), 'Identifier koneksi tidak valid.')
    require(isinstance(c['port'], int) and 1 <= c['port'] <= 65535, 'Port tidak valid.')
    require(isinstance(c['host'], str) and c['host'] and not re.search(r'[\s,=@?#]', c['host']), 'Host tunggal wajib eksplisit.')
    password_file = regular(c['passfile'])
    info = password_file.stat()
    require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600,
            'Passfile wajib dimiliki UID operator dengan mode 0600.')
    if settings.get('test_local_socket') is True:
        socket_dir = private_dir(c['host'])
        require(str(socket_dir).startswith('/tmp/ulaundry-') and c['sslmode'] == 'disable' and c['sslrootcert'] == '',
                'Test tanpa TLS hanya pada private Unix socket /tmp/ulaundry-*.')
        require(c['database'].startswith(('ulaundry_test_', 'ulaundry_restore_')), 'Database test harus bernama khusus.')
    else:
        require(c['sslmode'] == 'verify-full' and c['sslrootcert'], 'Production wajib TLS verify-full dan CA eksplisit.')
        regular(c['sslrootcert'])
    require(Path(settings['pg_bin']).is_absolute(), 'pg_bin wajib path absolut.')
    return settings


class PG:
    def __init__(self, settings):
        self.settings = settings
        self.c = settings['connection']
        # Do not inherit PG*, service files, .psqlrc, password or startup SQL options.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
        self.env.update(PGPASSFILE=self.c['passfile'], PGSSLMODE=self.c['sslmode'],
                        PGSSLROOTCERT=self.c['sslrootcert'], PGCONNECT_TIMEOUT='5',
                        PGAPPNAME='ulaundry-backup', PGOPTIONS='-c timezone=UTC -c statement_timeout=300000',
                        PGSERVICEFILE='/dev/null', PGSYSCONFDIR='/nonexistent', LC_ALL='C')

    def tool(self, name):
        return str(regular(Path(self.settings['pg_bin']) / name))

    def connection(self, database=None):
        return ['--host', self.c['host'], '--port', str(self.c['port']),
                '--username', self.c['user'], '--dbname', database or self.c['database'], '--no-password']

    def run(self, name, args, sql=None, timeout=900):
        result = subprocess.run([self.tool(name), *args], input=sql, text=True, capture_output=True,
                                env=self.env, timeout=timeout)
        require(result.returncode == 0 and not result.stderr.strip(),
                f'{name} gagal/menampilkan peringatan; detail data/credential tidak dicetak.')
        return result.stdout.strip()

    def sql_args(self, database=None):
        return ['-X', '-qAt', '-v', 'ON_ERROR_STOP=1', *self.connection(database)]

    def sql(self, query, database=None, snapshot=None):
        if snapshot:
            query = f"BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SET TRANSACTION SNAPSHOT '{snapshot}';\n{query}\nCOMMIT;"
        return self.run('psql', self.sql_args(database), query)

    def major(self, database=None):
        server = int(self.sql('SHOW server_version_num;', database)) // 10000
        client = self.run('pg_dump', ['--version'])
        require(server == 16 and re.search(r'PostgreSQL\) 16\.', client),
                'Helper ini diverifikasi hanya untuk client/server PostgreSQL major 16.')
        return server


@contextlib.contextmanager
def snapshot(pg):
    process = subprocess.Popen([pg.tool('psql'), *pg.sql_args()], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=pg.env)
    try:
        process.stdin.write('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SELECT pg_export_snapshot();\n')
        process.stdin.flush()
        require(select.select([process.stdout], [], [], 15)[0], 'Snapshot timeout.')
        token = process.stdout.readline().strip()
        require(re.fullmatch(r'[0-9A-F]+-[0-9A-F]+-[0-9]+', token), 'Snapshot tidak dapat dibuka.')
        yield token
    finally:
        try:
            process.communicate('ROLLBACK;\n', timeout=10)
        except (subprocess.TimeoutExpired, BrokenPipeError):
            process.kill()
            process.communicate(timeout=10)
        require(process.returncode == 0, 'Penutupan snapshot gagal.')


def ident(value):
    return '"' + value.replace('"', '""') + '"'


def literal(value):
    return "'" + value.replace("'", "''") + "'"


def catalog(settings):
    directory = Path(settings['catalog_dir'])
    files = sorted(directory.glob('*.up.sql'))
    rows = []
    for version, path in enumerate(files, 1):
        require(re.fullmatch(rf'{version:06d}_[a-z0-9_]+\.up\.sql', path.name), 'Catalog migration harus berurutan.')
        rows.append({'version': version, 'name': path.name, 'checksum': digest(regular(path))})
    policy = json.loads(regular(settings['schema_policy']).read_text())
    require(rows and 1 <= policy['minimum'] <= policy['maximum'] == len(rows), 'Policy/catalog migration tidak cocok.')
    return rows, policy


def schema(pg, rows, policy, database=None, snap=None):
    raw = pg.sql("SELECT coalesce(json_agg(x ORDER BY version), '[]') FROM (SELECT version,name,checksum FROM public.schema_migrations) x;", database, snap)
    history = json.loads(raw)
    require(history == rows[:len(history)] and policy['minimum'] <= len(history) <= policy['maximum'],
            'History/checksum/schema di luar compatibility policy; tidak ada migration otomatis.')
    return history


def inventory(pg, database=None, snap=None):
    tables = json.loads(pg.sql("SELECT coalesce(json_agg(relname ORDER BY relname),'[]') FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='r';", database, snap))
    require(tables, 'Tidak ada tabel public untuk diverifikasi.')
    queries = []
    for table in tables:
        queries.append(f"SELECT json_build_object('table', {literal(table)}, 'rows', count(*), 'fingerprint', md5(coalesce(string_agg(h,'' ORDER BY h),''))) FROM (SELECT md5(row_to_json(t)::text) h FROM public.{ident(table)} t) hashes")
    return [json.loads(line) for line in pg.sql(';\n'.join(queries) + ';', database, snap).splitlines()]


def copy_configs(settings, destination):
    require(settings.get('config_reviewed') is True, 'Snapshot konfigurasi non-secret harus direview operator.')
    source = Path(settings['config_dir'])
    require({p.name for p in source.iterdir()} == CONFIG_FILES, 'Snapshot config harus memakai allowlist lengkap, tanpa file tambahan.')
    destination.mkdir(mode=0o700)
    for name in sorted(CONFIG_FILES):
        data = regular(source / name).read_bytes()
        # Defense in depth; review operator tetap diperlukan untuk secret tanpa label.
        require(not re.search(rb'(?im)(BEGIN .*PRIVATE KEY|--token(?:[=\s])|^\s*(?:token|password|DB_PASS|JWT_SECRET|COOKIE_SECRET)\s*[:=]\s*\S|^\s*Environment\s*=)', data),
                'Snapshot konfigurasi berisi field secret/inline environment yang dilarang.')
        with (destination / name).open('xb') as output:
            output.write(data)


def verify(bundle, pg_bin, expected_hash=None, staged_id=None):
    bundle = private_dir(bundle)
    require(NAME.fullmatch(staged_id or bundle.name), 'Nama bundle tidak valid.')
    manifest_path = regular(bundle / 'manifest.json')
    require(stat.S_IMODE(manifest_path.stat().st_mode) == 0o600, 'Manifest wajib 0600.')
    if expected_hash is not None:
        require(re.fullmatch('[a-f0-9]{64}', expected_hash) and digest(manifest_path) == expected_hash,
                'Checksum manifest tidak cocok dengan catatan tepercaya.')
    manifest = json.loads(manifest_path.read_text())
    require(manifest['format'] == 1 and manifest['id'] == (staged_id or bundle.name) and manifest['postgres_major'] == 16, 'Manifest tidak valid.')
    required = {'database.dump', 'inventory.json', 'catalog.json', 'schema-policy.json'} | {'config/' + n for n in CONFIG_FILES}
    require(set(manifest['sha256']) == required, 'Allowlist payload manifest tidak valid.')
    require(not any(p.is_symlink() for p in bundle.rglob('*')), 'Symlink tidak boleh berada dalam bundle.')
    actual = {p.relative_to(bundle).as_posix() for p in bundle.rglob('*') if not p.is_dir()}
    require(actual == required | {'manifest.json'}, 'Bundle memiliki file tidak dikenal atau hilang.')
    for name, expected in manifest['sha256'].items():
        path = regular(bundle / name)
        require(stat.S_IMODE(path.stat().st_mode) == 0o600 and digest(path) == expected, 'Checksum/permission payload tidak cocok.')
    # Scan all compressed data, not just the TOC. Never connect to a database.
    tool = str(regular(Path(pg_bin) / 'pg_restore'))
    result = subprocess.run([tool, '--file=/dev/null', str(bundle / 'database.dump')], capture_output=True, timeout=900)
    require(result.returncode == 0 and not result.stderr.strip(), 'Dump tidak dapat dibaca penuh oleh pg_restore.')
    return manifest


def backup(settings):
    root = root_dir(settings['backup_root'])
    with locked(root):
        rows, policy = catalog(settings)
        pg = PG(settings)
        pg.major()
        now = dt.datetime.now(dt.timezone.utc)
        name = 'ulaundry-' + now.strftime('%Y%m%dT%H%M%S.%fZ-') + uuid.uuid4().hex[:8]
        stage = root / ('.partial-' + name)
        stage.mkdir(mode=0o700)
        # Failed stages are retained privately for diagnosis; never treated as successful backups.
        copy_configs(settings, stage / 'config')
        with snapshot(pg) as snap:
            history = schema(pg, rows, policy, snap=snap)
            data = inventory(pg, snap=snap)
            pg.run('pg_dump', [*pg.connection(), '--format=custom', '--no-owner', '--no-privileges',
                              '--lock-wait-timeout=5s', '--snapshot', snap, '--file', str(stage / 'database.dump')])
        write_json(stage / 'inventory.json', data)
        write_json(stage / 'catalog.json', rows)
        write_json(stage / 'schema-policy.json', policy)
        hashes = {p.relative_to(stage).as_posix(): digest(p) for p in sorted(stage.rglob('*')) if p.is_file()}
        manifest = {'format': 1, 'id': name, 'started_utc': now.isoformat(),
                    'source_database': pg.c['database'], 'postgres_major': 16, 'schema': history,
                    'sha256': hashes}
        write_json(stage / 'manifest.json', manifest)
        for path in stage.rglob('*'):
            if path.is_file():
                with path.open('rb') as stream:
                    os.fsync(stream.fileno())
        # Verify before atomically publishing a successful bundle name.
        final = root / name
        verify(stage, settings['pg_bin'], staged_id=name)
        stage.rename(final)
        fd = os.open(root, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        print(json.dumps({'event': 'backup.ok', 'id': name, 'tables': len(data), 'schema': len(history),
                          'manifest_sha256': digest(final / 'manifest.json')}))


def restore(settings, bundle, confirm, isolated, manifest_hash):
    require(isolated, 'Restore memerlukan --isolated-target; tidak untuk koneksi production.')
    target = settings['connection']['database']
    require(re.fullmatch(r'ulaundry_restore_[a-z0-9_]{1,40}', target) and confirm == target,
            'Target wajib ulaundry_restore_* dan --confirm-create harus sama persis.')
    manifest = verify(bundle, settings['pg_bin'], expected_hash=manifest_hash)
    require(target != manifest['source_database'], 'Target tidak boleh sama dengan nama database sumber.')
    rows, policy = catalog(settings)
    history = manifest['schema']
    require(history == rows[:len(history)] and policy['minimum'] <= len(history) <= policy['maximum'],
            'Backup tidak kompatibel dengan catalog/policy kandidat; restore ditolak sebelum CREATE.')
    pg = PG(settings)
    pg.major('postgres')
    is_super = pg.sql('SELECT rolsuper FROM pg_roles WHERE rolname=current_user;', 'postgres')
    require(is_super == 'f', 'Restore harus memakai role non-superuser pada cluster test/baru.')
    require(pg.sql(f'SELECT count(*) FROM pg_database WHERE datname={literal(target)};', 'postgres') == '0',
            'Database target sudah ada; tidak akan ditimpa atau dihapus.')
    pg.sql(f'CREATE DATABASE {ident(target)} TEMPLATE template0;', 'postgres')
    # No --clean, --create, drop, owner/ACL replay, disable-trigger or superuser mode.
    # A failed restore leaves a new DB for inspection; never drop it automatically.
    pg.run('pg_restore', [*pg.connection(), '--single-transaction', '--exit-on-error',
                          '--no-owner', '--no-privileges', '--no-tablespaces', str(Path(bundle) / 'database.dump')])
    require(schema(pg, rows, policy) == history, 'History restored tidak sesuai backup.')
    expected = json.loads((Path(bundle) / 'inventory.json').read_text())
    require(inventory(pg) == expected, 'Inventory/fingerprint restored tidak sesuai snapshot backup.')
    require(pg.sql("SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname='public' AND NOT c.convalidated;") == '0',
            'Ada constraint belum tervalidasi pada hasil restore.')
    # Analyze only restored application tables; a non-superuser cannot analyze
    # shared system catalogs and must not need elevated privileges to finish.
    pg.sql(';\n'.join(f'ANALYZE public.{ident(table["table"])}' for table in expected) + ';')
    print(json.dumps({'event': 'restore.verified', 'tables': len(expected), 'schema': len(history),
                      'note': 'Belum dipromosikan; grants, secret, acceptance dan rekonsiliasi tetap diperlukan.'}))


def retention(args):
    root = root_dir(args.root)
    require(args.days >= 7 and args.keep_min >= 7, 'Retention minimal 7 hari dan 7 backup.')
    with locked(root):
        candidates = []
        for path in sorted(root.iterdir(), reverse=True):
            if NAME.fullmatch(path.name):
                verify(path, args.pg_bin)  # Stop on damage; never prune around an unreadable backup.
                candidates.append(path)
        now = dt.datetime.now(dt.timezone.utc)
        require(candidates, 'Tidak ada backup sukses; retention ditolak.')
        latest = json.loads((candidates[0] / 'manifest.json').read_text())
        require(now - dt.datetime.fromisoformat(latest['started_utc']) < dt.timedelta(hours=36),
                'Backup terakhir lebih dari 36 jam; retention ditolak.')
        expired = []
        for path in candidates[args.keep_min:]:
            stamp = json.loads((path / 'manifest.json').read_text())['started_utc']
            if now - dt.datetime.fromisoformat(stamp) > dt.timedelta(days=args.days):
                expired.append(path)
        if args.apply:
            require(args.confirm_root == str(root), '--confirm-root harus path root absolut yang sama persis.')
            require(shutil.rmtree.avoids_symlink_attacks, 'Platform tidak mendukung penghapusan tahan symlink.')
            for path in expired:
                require(path.parent == root and path == path.resolve(), 'Target retention keluar root.')
                shutil.rmtree(path)
        print(json.dumps({'event': 'retention.applied' if args.apply else 'retention.plan',
                          'expired': [p.name for p in expired], 'kept': len(candidates) - len(expired)}))


def main(argv=None):
    os.umask(0o077)
    require(sys.platform == 'linux', 'Helper operasional ini hanya untuk Linux dengan permission POSIX.')
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='command', required=True)
    init = commands.add_parser('init')
    init.add_argument('--root', required=True)
    for name in ('backup', 'restore'):
        cmd = commands.add_parser(name)
        cmd.add_argument('--settings', required=True)
        if name == 'restore':
            cmd.add_argument('--bundle', required=True)
            cmd.add_argument('--confirm-create', required=True)
            cmd.add_argument('--isolated-target', action='store_true')
            cmd.add_argument('--manifest-sha256', required=True)
    check = commands.add_parser('verify')
    check.add_argument('--bundle', required=True)
    check.add_argument('--pg-bin', required=True)
    check.add_argument('--manifest-sha256', required=True)
    prune = commands.add_parser('retention')
    prune.add_argument('--root', required=True)
    prune.add_argument('--pg-bin', required=True)
    prune.add_argument('--days', type=int, required=True)
    prune.add_argument('--keep-min', type=int, required=True)
    prune.add_argument('--apply', action='store_true')
    prune.add_argument('--confirm-root')
    args = p.parse_args(argv)
    if args.command == 'init':
        root = private_dir(args.root)
        with (root / '.ulaundry-backups').open('x') as stream:
            stream.write(MARKER)
        print('backup root initialized')
    elif args.command == 'verify':
        verify(args.bundle, args.pg_bin, expected_hash=args.manifest_sha256)
        print('backup checksum/payload/full dump scan verified')
    elif args.command == 'retention':
        retention(args)
    elif args.command == 'backup':
        backup(read_settings(args.settings))
    else:
        restore(read_settings(args.settings), args.bundle, args.confirm_create, args.isolated_target, args.manifest_sha256)


if __name__ == '__main__':
    try:
        main()
    except Refused as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print('Operasi gagal; periksa file, permission, konfigurasi atau konektivitas melalui kanal privat.', file=sys.stderr)
        sys.exit(1)
