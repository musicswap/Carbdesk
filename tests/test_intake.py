"""Check rejection paths and the synthetic reproduction of published SG values."""
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

from intake import LICENCE, SOURCE, make_draft

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / 'fixtures' / 'sector.sample.csv'
CSV = SAMPLE.read_text(encoding='utf-8')
STAMP = '2026-12-20'


def build(data=CSV, year='2023', stamp=STAMP, confirm=True):
    return make_draft(io.StringIO(data), year, stamp, confirm_origin=confirm)


class IntakeTest(unittest.TestCase):
    def test_cli(self):
        cmd = [sys.executable, '-B', str(ROOT / 'intake.py'), str(SAMPLE),
               '--year', '2023', '--accessed', STAMP]
        failed = subprocess.run(cmd, capture_output=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(failed.stdout, b'')
        result = subprocess.run(cmd + ['--confirm-origin'], capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), build())

    def test_fields(self):
        d = build()
        self.assertEqual(set(d), set('id title body summary category asset_id stage version source source_date rights'.split()))
        self.assertEqual(d['source'], SOURCE)
        self.assertEqual(d['source_date'], '2023')
        self.assertEqual(d['id'], 'CD-SG-2023')
        self.assertEqual((d['stage'], d['asset_id'], d['version']), ('', '', 0))
        self.assertEqual((d['category'], d['rights']), ('数据图解', 'allowed'))
        for text in (SOURCE, LICENCE, STAMP, '47.3%', '38.7%', '11.7%', '未获政府背书'):
            self.assertIn(text, d['body'])

    def test_multiple_years_and_no_row_leak(self):
        data = '\n'.join(line + (',2022' if not i else ',0') for i, line in enumerate(CSV.splitlines()))
        data += '\nSecondary Emissions - Industry,95.1,0\nother,private@example.org,95\n'
        self.assertEqual(build(data), build())
        self.assertEqual(build(data, '2022')['summary'].count(' 0%'), 3)
        self.assertEqual(build(data, '2022')['source_date'], '2022')

    def test_numbers(self):
        for bad in ['101', '100.1', '-5', '.5', 'NaN', '', '±2', '+13', '1e2', '10%', ' 2', '2 ', '0.00001', '=5', '2/3', '003', '47.3\t']:
            with self.subTest(value=bad), self.assertRaises(ValueError):
                build(CSV.replace('47.3', bad))
        with self.assertRaises(ValueError):
            build(CSV.replace('47.3', '99.9'))

    def test_dates_and_attestation(self):
        for stamp in ['2022-01-01', '2026-02-30', '20261220', '2026-12-2', '']:
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                build(stamp=stamp)
        with self.assertRaises(ValueError):
            build(confirm=False)
        with self.assertRaises(ValueError):
            build(year='2020')

    def test_schema(self):
        for bad in ['', CSV + 'Primary Emissions - Industry,1\n',
                    CSV.replace('2023', '2023,2023'), CSV.replace('2023', '2023,Contact'),
                    CSV.replace('2023', '2023,2022'), CSV.replace('Power', 'Other'),
                    CSV.replace('Data Series', 'Email'), CSV.replace('11.7', '11,7')]:
            with self.subTest(value=bad), self.assertRaises(ValueError):
                build(bad)
