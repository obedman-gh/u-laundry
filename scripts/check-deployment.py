#!/usr/bin/env python3
"""Linux-only local packaging/proxy checks. No service activation, DB or tunnel run."""
import argparse
import http.client
import http.server
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import threading
import time

p = argparse.ArgumentParser()
p.add_argument('release', type=Path)
p.add_argument('--nginx', required=True)
p.add_argument('--work-dir', type=Path, required=True)
a = p.parse_args()
release = a.release.resolve(strict=True)
work = a.work_dir.resolve(strict=True)
if os.name != 'posix' or os.geteuid() == 0:
    raise SystemExit('Jalankan sebagai non-root pada Linux test terisolasi, dengan port 8080/9080 kosong.')
meta = json.loads((release / 'release.json').read_text())
assert meta['target'] == 'linux/amd64', 'Checker ini memerlukan runner amd64'

def run(*args, **options):
    r = subprocess.run(args, text=True, capture_output=True, timeout=30, **options)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    return r.stdout + r.stderr

run('sha256sum', '-c', 'SHA256SUMS', cwd=release)
for port in (8080, 9080):
    with socket.socket() as s:
        s.bind(('127.0.0.1', port))  # Fail safely; do not stop an existing listener.

with tempfile.TemporaryDirectory(prefix='ulaundry-check-', dir=work) as scratch:
    stage = Path(scratch)
    units = stage / 'units'
    units.mkdir()
    for source, name in [('ulaundry.service', 'ulaundry.service'), ('ulaundry-migrate@.service', 'ulaundry-migrate@fixture.service')]:
        text = (release / 'deploy/systemd' / source).read_text()
        text = text.replace('/srv/ulaundry/current', str(release)).replace('/srv/ulaundry/releases/%i', str(release))
        text = text.replace('/etc/ulaundry/server.env', str(release / 'deploy/server.env.example')).replace('/etc/ulaundry/migrate.env', str(release / 'deploy/migrate.env.example'))
        (units / name).write_text(text)
    run('systemd-analyze', 'verify', '--man=no', str(units / 'ulaundry.service'), str(units / 'ulaundry-migrate@fixture.service'))
    print('PASS systemd 2 units, path fixture only; no service started', flush=True)
    tunnel = str(release / 'deploy/cloudflared/ulaundry.yml.example')
    run('cloudflared', '--config', tunnel, 'tunnel', 'ingress', 'validate')
    assert 'http://127.0.0.1:9080' in run('cloudflared', '--config', tunnel, 'tunnel', 'ingress', 'rule', 'https://ulaundry.example.com/login.html')
    assert 'http_status:404' in run('cloudflared', '--config', tunnel, 'tunnel', 'ingress', 'rule', 'https://unmatched.example.org/login.html')
    print('PASS cloudflared validation/exact hostname/catch-all; no tunnel/DNS change', flush=True)
    # Start the actual packaged ELF only with an empty environment: fail before DB.
    guard = subprocess.run([str(release / 'bin/ulaundry-server')], cwd=release, env={'PATH': '/usr/bin:/bin', 'APP_ENV': 'production'}, capture_output=True, text=True, timeout=10)
    assert guard.returncode == 1 and '"error_class":"configuration"' in guard.stdout
    for command in ('ulaundry-migrate', 'ulaundry-admin'):
        result = subprocess.run([str(release / 'bin' / command), '-help'], cwd=release, env={'PATH': '/usr/bin:/bin'}, capture_output=True, text=True, timeout=10)
        assert result.returncode == 1 and ('penggunaan' in result.stderr or 'Usage of migrate' in result.stderr)
    print('PASS 3 packaged Linux ELF commands execute non-root; startup guard prevents DB access', flush=True)
    counts = {}
    fixture = {'stale_worker': False, 'bad_health': False}
    class Backend(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self): self.handle_fixture()
        def do_POST(self): self.handle_fixture()
        def handle_fixture(self):
            counts[self.path] = counts.get(self.path, 0) + 1
            self.rfile.read(int(self.headers.get('Content-Length', '0')))
            status, media, body = 200, 'application/json', b'{}'
            if self.path.startswith('/api/health/'):
                body = b'{"status":"alive"}' if self.path.endswith('/live') else b'{"status":"ok"}'
                if fixture['bad_health']: body = b'{"status":"unavailable"}'
            elif self.path == '/fixture/echo':
                body = json.dumps({k:self.headers.get(k) for k in ['Origin','Cookie','X-CSRF-Token','Idempotency-Key','Host','X-Forwarded-For']}).encode()
            elif self.path == '/fixture/unavailable': status = 503
            elif self.path.endswith('/struk') or self.path == '/api/ops/metrics': status = 401
            else:
                file = release / 'frontend' / self.path.lstrip('/')
                if not file.is_file() or self.path.startswith('/.'):
                    status = 404
                else:
                    body = file.read_bytes()
                    media = {'.html':'text/html', '.js':'text/javascript', '.webmanifest':'application/manifest+json'}.get(file.suffix, 'text/plain')
                    if self.path == '/sw.js' and fixture['stale_worker']:
                        body = body.replace(meta['worker_version'].encode(), b'release-stale-fixture')
            self.send_response(status)
            self.send_header('Content-Type', media)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'")
            self.send_header('Set-Cookie', '__Host-ulaundry_session=synthetic; Secure; HttpOnly; Path=/; SameSite=Lax')
            self.end_headers()
            self.wfile.write(body)
    backend = http.server.ThreadingHTTPServer(('127.0.0.1', 8080), Backend)
    thread = threading.Thread(target=backend.serve_forever, daemon=True)
    thread.start()
    config = stage / 'nginx.conf'
    temps = '\n'.join(f'{kind}_temp_path "{stage / kind}";' for kind in ['client_body', 'proxy', 'fastcgi', 'uwsgi', 'scgi'])
    config.write_text(f'pid "{stage / "nginx.pid"}";\nerror_log stderr;\nevents {{}}\nhttp {{\naccess_log off;\n{temps}\ninclude "{release / "deploy/nginx/ulaundry.conf.example"}";\n}}\n')
    nginx = None
    try:
        run(a.nginx, '-e', 'stderr', '-p', str(stage), '-c', str(config), '-t')
        nginx = subprocess.Popen([a.nginx, '-e', 'stderr', '-p', str(stage), '-c', str(config), '-g', 'daemon off;'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                with socket.create_connection(('127.0.0.1', 9080), timeout=.1): break
            except OSError: time.sleep(.05)
        else: raise RuntimeError('Nginx fixture startup gagal')
        smoke = run('bash', str(release / 'deploy/smoke.sh'), 'http://127.0.0.1:9080', 'ulaundry.example.com')
        print(smoke, end='', flush=True)
        for fault, message in [('stale_worker', 'Worker tidak sesuai artifact release'), ('bad_health', 'Respons health salah')]:
            fixture[fault] = True
            rejected = subprocess.run(['bash', str(release / 'deploy/smoke.sh'), 'http://127.0.0.1:9080', 'ulaundry.example.com'], capture_output=True, text=True, timeout=30)
            assert rejected.returncode == 1 and message in rejected.stderr, f'Smoke gagal menolak {fault}'
            fixture[fault] = False
        print('PASS smoke rejects stale worker and invalid health body despite HTTP 200', flush=True)
        def request(method, route, body=None, headers=None):
            c = http.client.HTTPConnection('127.0.0.1', 9080, timeout=5)
            c.request(method, route, body=body, headers={'Host':'ulaundry.example.com', **(headers or {})})
            r = c.getresponse(); data = r.read(); status, hdrs = r.status, r.headers; c.close()
            return status, hdrs, data
        values = {'Origin':'https://ulaundry.example.com', 'Cookie':'synthetic-cookie', 'X-CSRF-Token':'synthetic-csrf', 'Idempotency-Key':'synthetic-key', 'X-Forwarded-For':'192.0.2.1'}
        status, headers, data = request('POST','/fixture/echo', b'{}', values)
        echo = json.loads(data)
        assert status == 200 and all(echo[k] == values[k] for k in ['Origin','Cookie','X-CSRF-Token','Idempotency-Key']) and echo['X-Forwarded-For'] is None
        assert 'Secure; HttpOnly; Path=/; SameSite=Lax' in headers['Set-Cookie']
        assert request('POST','/fixture/unavailable', b'{}')[0] == 503 and counts['/fixture/unavailable'] == 1
        assert request('POST','/fixture/oversized', b'x' * 65537)[0] == 413 and '/fixture/oversized' not in counts
        assert request('GET','/login.html', headers={'Host':'unmatched.example.org'})[0] == 404
        print('PASS nginx -t, cookie/CSRF/idempotency forwarding, no retry/error interception, 413 before upstream, unknown host', flush=True)
    finally:
        if nginx is not None:
            nginx.send_signal(signal.SIGQUIT)
            try: nginx.wait(timeout=5)
            except subprocess.TimeoutExpired: nginx.kill(); nginx.wait(timeout=5)
        backend.shutdown(); backend.server_close(); thread.join(timeout=5)
print('PASS isolated configuration checks; fixture backend, not DB/systemd sandbox/public acceptance')
