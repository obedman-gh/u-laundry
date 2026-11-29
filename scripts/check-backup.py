#!/usr/bin/env python3
"""One synthetic restore drill + negative guards on a fresh private PostgreSQL cluster."""
import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--pg-bin', required=True, type=Path)
p.add_argument('--migrator', required=True, type=Path)
p.add_argument('--work-parent', required=True, type=Path)
p.add_argument('--allow-new-test-cluster', action='store_true', required=True)
a = p.parse_args()
assert sys.platform == 'linux' and os.geteuid() != 0, 'Run Linux non-root only'
source = Path(__file__).resolve().parents[1]


def command(args, **kwargs):
    r = subprocess.run([str(v) for v in args], capture_output=True, text=True, timeout=120, **kwargs)
    if r.returncode:
        raise RuntimeError(f'Test fixture command failed: {Path(str(args[0])).name}; {r.stderr}')
    return r.stdout.strip()


started = time.monotonic()
with tempfile.TemporaryDirectory(prefix='ulaundry-day27-', dir=a.work_parent) as scratch:
    root = Path(scratch)
    root.chmod(0o700)
    data, sock, ops, backups, configs = [root / n for n in ('pgdata', 'socket', 'ops', 'backups', 'configs')]
    for directory in (sock, ops, backups, configs):
        directory.mkdir(mode=0o700)
    shutil.copytree(source / 'migrations', ops / 'migrations')
    for path in (ops / 'migrations').iterdir():
        path.chmod(0o644)
    shutil.copyfile(source / 'deploy/schema.json', ops / 'schema.json')
    (ops / 'schema.json').chmod(0o644)
    script = ops / 'pg-backup.py'
    shutil.copyfile(source / 'scripts/pg-backup.py', script)
    script.chmod(0o644)
    migrator = ops / 'migrate'
    shutil.copyfile(a.migrator, migrator)
    migrator.chmod(0o755)
    spec = importlib.util.spec_from_file_location('pgbackup', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in module.CONFIG_FILES:
        if name == 'ulaundry.service' or name == 'ulaundry-migrate@.service':
            content = (source / 'deploy/systemd' / name).read_bytes()
        elif name == 'nginx.conf':
            content = (source / 'deploy/nginx/ulaundry.conf.example').read_bytes()
        elif name == 'cloudflared.yml':
            content = (source / 'deploy/cloudflared/ulaundry.yml.example').read_bytes()
        elif name == 'postgres-ca.pem':
            content = b'Synthetic fixture; socket-only test, no TLS certificate\n'
        else:
            content = b'{"fixture":"synthetic-only"}\n'
        (configs / name).write_bytes(content)
        (configs / name).chmod(0o600)
    passfile = root / 'test.pgpass'
    passfile.write_text('# Private socket fixture uses trust; no real credentials\n')
    passfile.chmod(0o600)
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    connection = dict(host=str(sock), port=port, database='ulaundry_test_source', user='fixture_backup',
                      passfile=str(passfile), sslmode='disable', sslrootcert='')
    settings = dict(connection=connection, pg_bin=str(a.pg_bin), backup_root=str(backups),
                    catalog_dir=str(ops / 'migrations'), schema_policy=str(ops / 'schema.json'),
                    config_dir=str(configs), config_reviewed=True, test_local_socket=True)
    settings_file = root / 'backup.json'

    def save(path, obj):
        path.write_text(json.dumps(obj))
        path.chmod(0o600)

    def cli(*args, fail=None):
        result = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True, timeout=180)
        if fail is None:
            assert result.returncode == 0, result.stderr
        else:
            assert result.returncode != 0 and fail in result.stderr, (fail, result.stdout, result.stderr)
        return result.stdout

    def sql(text, db='postgres', user='fixture_admin', fail=False):
        r = subprocess.run([str(a.pg_bin / 'psql'), '-XqAt', '-v', 'ON_ERROR_STOP=1', '-h', str(sock),
                            '-p', str(port), '-U', user, '-d', db], input=text, capture_output=True, text=True, timeout=30)
        assert (r.returncode != 0) if fail else (r.returncode == 0), r.stderr
        return r.stdout.strip()

    command([a.pg_bin / 'initdb', '-D', data, '-U', 'fixture_admin', '--auth=trust', '--no-locale', '--encoding=UTF8'])
    running = False
    try:
        command([a.pg_bin / 'pg_ctl', '-D', data, '-l', root / 'postgres.log', '-o', f"-c listen_addresses=127.0.0.1 -k {sock} -p {port}", '-w', 'start'])
        running = True
        print(command([a.pg_bin / 'pg_dump', '--version']), flush=True)
        sql('CREATE ROLE fixture_backup LOGIN NOSUPERUSER NOCREATEDB; CREATE ROLE fixture_restore LOGIN NOSUPERUSER CREATEDB; CREATE DATABASE ulaundry_test_source;')
        env = {k: v for k, v in os.environ.items() if not k.startswith(('DB_', 'PG', 'APP_'))}
        env.update(APP_ENV='test', DB_HOST='127.0.0.1', DB_PORT=str(port), DB_USER='fixture_admin', DB_NAME='ulaundry_test_source', DB_SSLMODE='disable')
        command([migrator, 'up'], env=env, cwd=root)
        # All records below are synthetic, including an order, payment, full refund,
        # matching ledger postings, audit, legacy sequence and customer/catalog rows.
        sql("""BEGIN;
INSERT INTO staff(id,username,name,role,active,password_hash,created_at,updated_at) VALUES('fixture-staff','fixture_owner','Fixture Owner','owner',true,'not-a-login-hash',now(),now());
INSERT INTO customers(id,name,created_at,updated_at) VALUES('fixture-customer','Fixture Customer',now(),now());
INSERT INTO services(id,name,unit,unit_price,turnaround_ns,active,created_at,updated_at) VALUES('fixture-service','Fixture Service','piece',12000,86400000000000,true,now(),now());
INSERT INTO orders(id,customer_id,customer_name,customer_contact,customer_notes,customer_created_at,customer_updated_at,created_by,item_count,subtotal,discount,discount_reason,total,notes,status,created_at,updated_at,estimated_ready_at)
VALUES('fixture-order','fixture-customer','Fixture Customer','','',now(),now(),'fixture-staff',1,12000,0,'',12000,'','received',now(),now(),now()+interval '1 day');
INSERT INTO order_items(order_id,line_no,service_id,service_name,unit,unit_price,grams,pieces,line_total) VALUES('fixture-order',1,'fixture-service','Fixture Service','piece',12000,0,1,12000);
INSERT INTO payments(id,order_id,idempotency_key,amount,method,recorded_by,received_at) VALUES('fixture-payment','fixture-order','fixture-payment-key',12000,'bank_transfer','fixture-staff',now());
INSERT INTO ledger_entries(id,order_id,payment_id,type,amount,description,recorded_by,occurred_at,method) VALUES('fixture-ledger-in','fixture-order','fixture-payment','DEBIT',12000,'Fixture receipt','fixture-staff',now(),'bank_transfer');
INSERT INTO refunds(id,order_id,payment_id,idempotency_key,amount,method,recorded_by,refunded_at,reason) VALUES('fixture-refund','fixture-order','fixture-payment','fixture-refund-key',12000,'bank_transfer','fixture-staff',now(),'Fixture reversal');
INSERT INTO ledger_entries(id,order_id,refund_id,type,amount,description,recorded_by,occurred_at,method) VALUES('fixture-ledger-out','fixture-order','fixture-refund','KREDIT',12000,'Fixture refund','fixture-staff',now(),'bank_transfer');
INSERT INTO audit_events(id,actor_id,action,entity,entity_id,occurred_at,request_id) VALUES('fixture-audit','fixture-staff','order_created','order','fixture-order',now(),'fixture-request');
INSERT INTO kasir(username,password,nama_lengkap) VALUES('fixture_legacy','not-a-login-hash','Fixture Legacy');
GRANT CONNECT ON DATABASE ulaundry_test_source TO fixture_backup;
GRANT USAGE ON SCHEMA public TO fixture_backup;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO fixture_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO fixture_backup;
COMMIT;""", 'ulaundry_test_source')
        save(settings_file, settings)
        cli('init', '--root', backups)
        out = cli('backup', '--settings', settings_file)
        record = json.loads(out)
        bundle = backups / record['id']
        manifest_hash = record['manifest_sha256']
        cli('verify', '--bundle', bundle, '--pg-bin', a.pg_bin, '--manifest-sha256', manifest_hash)
        print(f"PASS backup/full-scan/checksums, tables={record['tables']}, schema={record['schema']}, POSIX 0700/0600", flush=True)
        # A source row committed AFTER the dump must not appear in restored inventory.
        sql("INSERT INTO customers(id,name,created_at,updated_at) VALUES('after-snapshot','Later Fixture',now(),now());", 'ulaundry_test_source')
        target_settings = json.loads(json.dumps(settings))
        target_settings['connection'].update(database='ulaundry_restore_day27', user='fixture_restore')
        target_file = root / 'restore.json'
        save(target_file, target_settings)
        restore_args = ['restore', '--settings', target_file, '--bundle', bundle,
                        '--confirm-create', 'ulaundry_restore_day27', '--manifest-sha256', manifest_hash, '--isolated-target']
        # Pre-create negative paths must leave zero target databases.
        cli(*restore_args[:-1], fail='--isolated-target')
        wrong_confirm = list(restore_args)
        wrong_confirm[wrong_confirm.index('--confirm-create') + 1] = 'ulaundry'
        cli(*wrong_confirm, fail='--confirm-create')
        original = (ops / 'migrations/000012_audit_trail.up.sql').read_bytes()
        (ops / 'migrations/000012_audit_trail.up.sql').write_bytes(original + b'\n-- mismatch fixture\n')
        cli(*restore_args, fail='tidak kompatibel')
        (ops / 'migrations/000012_audit_trail.up.sql').write_bytes(original)
        assert sql("SELECT count(*) FROM pg_database WHERE datname='ulaundry_restore_day27';") == '0'
        restore_start = time.monotonic()
        cli(*restore_args)
        restore_seconds = time.monotonic() - restore_start
        assert sql('SELECT count(*) FROM customers;', 'ulaundry_restore_day27', 'fixture_restore') == '1'
        assert sql("SELECT sum(CASE WHEN type='DEBIT' THEN amount ELSE -amount END) FROM ledger_entries;", 'ulaundry_restore_day27', 'fixture_restore') == '0'
        assert sql('SELECT last_value FROM kasir_id_kasir_seq;', 'ulaundry_restore_day27', 'fixture_restore') == '1'
        sql('UPDATE audit_events SET action=action;', 'ulaundry_restore_day27', 'fixture_restore', fail=True)
        sql('DELETE FROM payments;', 'ulaundry_restore_day27', 'fixture_restore', fail=True)
        cli(*restore_args, fail='sudah ada')
        sql('CREATE DATABASE ulaundry_restore_other;')
        wrong_target = json.loads(json.dumps(target_settings))
        wrong_target['connection']['database'] = 'ulaundry_test_source'
        save(target_file, wrong_target)
        cli(*restore_args, fail='Target wajib')
        save(target_file, target_settings)
        print(f'PASS exactly one successful restore, inventory/payment/refund/ledger/audit/sequence/constraints; restore_seconds={restore_seconds:.2f}', flush=True)
        print('PASS missing acknowledgement, wrong confirmation/name, incompatible catalog and existing target rejected without overwrite', flush=True)
        # Corruption detection and retention protections use only synthetic copies.
        dump = bundle / 'database.dump'
        with dump.open('r+b') as f:
            first = f.read(1); f.seek(0); f.write(bytes([first[0] ^ 1]))
        cli('verify', '--bundle', bundle, '--pg-bin', a.pg_bin, '--manifest-sha256', manifest_hash, fail='Checksum')
        with dump.open('r+b') as f:
            f.write(first)
        passfile.chmod(0o644)
        cli('backup', '--settings', settings_file, fail='Passfile')
        passfile.chmod(0o600)
        (configs / 'server.env').write_text('SYNTHETIC=not-secret\n')
        cli('backup', '--settings', settings_file, fail='allowlist')
        (configs / 'server.env').unlink()
        retention_args = ['retention', '--root', backups, '--pg-bin', a.pg_bin, '--days', '14', '--keep-min', '7']
        cli(*retention_args)
        cli(*retention_args, '--apply', '--confirm-root', '/tmp/wrong-root', fail='--confirm-root')
        manifest = json.loads((bundle / 'manifest.json').read_text())
        old = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=40)
        synthetic = []
        for n in range(8):
            timestamp = old - dt.timedelta(days=n)
            name = 'ulaundry-' + timestamp.strftime('%Y%m%dT%H%M%S.%fZ-') + f'{n:08x}'
            path = backups / name
            shutil.copytree(bundle, path)
            saved = dict(manifest, id=name, started_utc=timestamp.isoformat())
            (path / 'manifest.json').write_text(json.dumps(saved))
            synthetic.append(path)
        preview = json.loads(cli(*retention_args))
        assert len(preview['expired']) == 2 and all(path.exists() for path in synthetic)
        cli(*retention_args, '--apply', '--confirm-root', backups)
        assert len([p for p in backups.iterdir() if module.NAME.fullmatch(p.name)]) == 7
        print('PASS corruption, unsafe passfile/config allowlist rejected; retention preview and explicit apply affect synthetic expired copies only; 7 retained', flush=True)
        print(f'PASS drill elapsed_seconds={time.monotonic()-started:.2f}; no UI, production connection or real backup deletion', flush=True)
    finally:
        if running:
            command([a.pg_bin / 'pg_ctl', '-D', data, '-m', 'fast', '-w', 'stop'])
