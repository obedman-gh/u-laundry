"""Regression checks for CI false-green cases, using only synthetic Go events."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CHECKER = Path(__file__).with_name('check-postgres-tests.py')
PACKAGE = 'ulaundry/internal/service'
TEST = 'TestPostgresFixture'


def event(action, test=TEST):
    result = {'Action': action, 'Package': PACKAGE}
    if test:
        result['Test'] = test
    return result


class PostgresResultsTest(unittest.TestCase):
    def check(self, events, required=PACKAGE):
        with tempfile.TemporaryDirectory() as temporary:
            results = Path(temporary) / 'results.json'
            results.write_text(''.join(json.dumps(item) + '\n' for item in events), encoding='utf-8')
            return subprocess.run([sys.executable, str(CHECKER), str(results), required],
                                  capture_output=True, text=True, timeout=10)

    def test_complete_run_passes(self):
        for required in (PACKAGE, f'{PACKAGE}:{TEST}'):
            with self.subTest(required=required):
                result = self.check([event('run'), event('pass'), event('pass', '')], required)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_false_green_runs_fail(self):
        complete = [event('run'), event('pass'), event('pass', '')]
        cases = {
            'empty': ([], PACKAGE),
            'no_matching_tests': ([event('pass', '')], PACKAGE),
            'skipped_test': ([event('run'), event('skip'), event('pass', '')], PACKAGE),
            'skipped_subtest': (complete + [event('skip', TEST + '/critical_path')], PACKAGE),
            'failed_test': ([event('run'), event('fail'), event('fail', '')], PACKAGE),
            'failed_package': (complete + [event('fail', '')], PACKAGE),
            'interrupted_test': ([event('run'), event('pass', '')], PACKAGE),
            'missing_package_pass': ([event('run'), event('pass')], PACKAGE),
            'missing_required_package': (complete, 'ulaundry/internal/migrate'),
            'missing_required_race_test': (complete, PACKAGE + ':TestPostgresOther'),
        }
        for name, (events, required) in cases.items():
            with self.subTest(name=name):
                self.assertNotEqual(self.check(events, required).returncode, 0)


if __name__ == '__main__':
    unittest.main()
