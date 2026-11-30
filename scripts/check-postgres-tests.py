#!/usr/bin/env python3
"""Reject skipped, failed, missing or incomplete PostgreSQL go test -json runs.

Arguments after the JSON file are required package names or package:TestName.
This complements the Go exit code; run pipelines with pipefail as well.
"""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('results', type=Path)
parser.add_argument('required', nargs='+')
args = parser.parse_args()

started = set()
passed = set()
packages = set()
errors = []
for line in args.results.read_text(encoding='utf-8-sig').splitlines():
    event = json.loads(line)
    package, test, action = (event.get(key, '') for key in ('Package', 'Test', 'Action'))
    if action == 'fail' or (action == 'skip' and test.startswith('TestPostgres')):
        errors.append(f'{action}: {package}:{test}')
    if not test and action == 'pass':
        packages.add(package)
    if test.startswith('TestPostgres') and '/' not in test:
        key = f'{package}:{test}'
        if action == 'run':
            started.add(key)
        elif action == 'pass':
            passed.add(key)

for required in args.required:
    package, separator, _ = required.partition(':')
    if package not in packages:
        errors.append(f'package did not pass: {package}')
    if separator:
        found = required in passed
    else:
        found = any(key.startswith(package + ':') for key in passed)
    if not found:
        errors.append(f'no required PostgreSQL test passed: {required}')
if not started or started != passed:
    errors.append('PostgreSQL test run is empty or incomplete')
if errors:
    raise SystemExit('\n'.join(errors))
print(f'PASS: {len(passed)} PostgreSQL tests, no skipped subtests; required packages/tests passed')
