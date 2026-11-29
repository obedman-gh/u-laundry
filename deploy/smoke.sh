#!/usr/bin/env bash
# Read-only, bounded smoke. Loopback only; never posts orders/payments or logs tokens.
set -euo pipefail
base=${1:-http://127.0.0.1:9080}
host=${2:-ulaundry.example.com}
case "$base" in http://127.0.0.1:8080|http://127.0.0.1:9080) ;; *) echo 'Gunakan origin loopback 8080/9080' >&2; exit 2;; esac
[[ "$host" =~ ^[a-z0-9][a-z0-9.-]+[a-z0-9]$ ]] || { echo 'Host tidak valid' >&2; exit 2; }
release_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
expected_worker=$(sed -n 's/^  "worker_version": "\(release-[a-z0-9._-]*\)",$/\1/p' "$release_root/release.json")
[[ "$expected_worker" =~ ^release-[a-z0-9][a-z0-9._-]*$ ]] || { echo 'Metadata worker release tidak valid' >&2; exit 2; }
scratch=$(mktemp -d)
trap 'rm -f -- "$scratch/headers" "$scratch/body"; rmdir -- "$scratch"' EXIT
probe() {
    local route=$1 expected=$2 actual
    actual=$(curl --silent --show-error --max-time 5 --noproxy '*' --path-as-is \
        -H "Host: $host" -D "$scratch/headers" -o "$scratch/body" -w '%{http_code}' "$base$route")
    [[ "$actual" == "$expected" ]] || { echo "FAIL $route status=$actual expected=$expected" >&2; exit 1; }
    tr -d '\r' < "$scratch/headers" | grep -Eiq '^Cache-Control:.*no-store' || { echo 'Cache-Control tidak aman' >&2; exit 1; }
    echo "PASS $route status=$actual"
}
health_body() {
    tr -d '\r' < "$scratch/headers" | grep -Eiq '^Content-Type:.*application/json' || { echo 'MIME health salah' >&2; exit 1; }
    grep -Eq "\"status\"[[:space:]]*:[[:space:]]*\"$1\"" "$scratch/body" || { echo 'Respons health salah' >&2; exit 1; }
}
probe /api/health/live 200
health_body alive
probe /api/health/ready 200
health_body ok
probe /login.html 200
tr -d '\r' < "$scratch/headers" | grep -Eiq "^Content-Security-Policy:.*script-src 'self'" || { echo 'CSP tidak tersedia' >&2; exit 1; }
probe /manifest.webmanifest 200
tr -d '\r' < "$scratch/headers" | grep -Eiq '^Content-Type:.*(manifest\+json|application/json)' || { echo 'MIME manifest salah' >&2; exit 1; }
probe /sw.js 200
tr -d '\r' < "$scratch/headers" | grep -Eiq '^Content-Type:.*(javascript|ecmascript)' || { echo 'MIME worker salah' >&2; exit 1; }
grep -Fxq "const VERSION = '$expected_worker';" "$scratch/body" || { echo 'Worker tidak sesuai artifact release' >&2; exit 1; }
probe /api/pesanan/smoke-nonexistent/struk 401
probe /api/ops/metrics 401
probe /.env 404
echo 'Smoke loopback lulus; bukan acceptance transaksi atau Cloudflare publik.'
