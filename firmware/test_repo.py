"""Offline repository consistency checks."""
import hashlib
import re
from firmware import manifest
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RepositoryTests(unittest.TestCase):
    def test_licence(self):
        licence = (ROOT / 'LICENSE').read_text()
        self.assertTrue(licence.startswith('MIT License'))
        self.assertIn('Copyright (c) 2026 ViezeVingertjes and contributors', licence)

    def test_notice(self):
        notice = (ROOT / 'NOTICE').read_text()
        self.assertIn('Autel-MS509-M45PE16-Stock.bin', notice)
        self.assertIn('not covered', notice)

    def test_ignored(self):
        for path in ('__pycache__/x.pyc', '.ruff_cache/x', 'firmware/out/x.bin'):
            subprocess.run(['git', 'check-ignore', '-q', path], cwd=ROOT, check=True)

    def test_no_tracked_caches(self):
        files = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True)
        self.assertNotRegex(files, r'__pycache__|\.ruff_cache')

    def test_manifest_shape(self):
        images = manifest.load()['images']
        self.assertEqual(sum(i['default'] for i in images), 1)
        self.assertEqual(len({i['id'] for i in images}), len(images))
        for entry in images:
            data = (ROOT / 'docs' / entry['file']).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), entry['sha256'])
        for index, version in enumerate(('1.7.0', '1.7.1', '1.8.0', '1.9.0')):
            self.assertEqual(manifest.image(version)['build'], 0x9C + index)

    def test_firmware_md_hashes(self):
        rows = re.findall(r'\(docs/([^)]+\.bin)\) \| `([a-f0-9]{64})`', (ROOT / 'FIRMWARE.md').read_text())
        self.assertCountEqual(rows, [(i['file'], i['sha256']) for i in manifest.load()['images']])

    def test_rev_consistent(self):
        rev = str(manifest.load()['rev'])
        docs = ROOT / 'docs'
        for page in [*docs.glob('*.html'), *docs.glob('*.mjs')]:
            for value in re.findall(r'\?rev=([\w.-]+)', page.read_text()):
                self.assertEqual(value, rev, page.name)
        self.assertNotIn('v1.', (docs / 'index.html').read_text())

    def test_verify_cli(self):
        import sys
        help_text = subprocess.check_output(
            [sys.executable, 'firmware/versions.py', '--help'], cwd=ROOT, text=True)
        self.assertIn('--verify', help_text)
        self.assertEqual(manifest.load()['tools']['sdcc'], '4.5.0')

    def test_v200_identity(self):
        import sys
        sys.path.insert(0, str(ROOT / 'firmware'))
        from build import decode
        entry = manifest.image('2.0.0')
        app = decode((ROOT / 'docs' / entry['file']).read_bytes())
        for address in (0x2DBB, 0xEBAB, 0xEBB5):
            self.assertEqual(app[address:address+5], b'2.0.0')
        self.assertEqual(app[0x2CE6], 0xA0)
        self.assertIn(entry['date'].encode(), app[0xC3BF:0xC42F])

    def test_manifest_sum(self):
        import sys
        sys.path.insert(0, str(ROOT / 'firmware'))
        from build import decode, fletcher16
        self.assertEqual(fletcher16(b'abcde'), 0xC8F0)
        self.assertEqual(fletcher16(b'abcdef'), 0x2057)
        for entry in manifest.load()['images']:
            if entry['checksum']:
                app = decode((ROOT / 'docs' / entry['file']).read_bytes())
                self.assertEqual(fletcher16(app), entry['sum'])
            else:
                self.assertIsNone(entry['sum'])

    def test_optional_tool_unavailable(self):
        import sys
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT / 'firmware'))
        import build
        with patch.object(build.subprocess, 'run', side_effect=PermissionError), \
             patch('builtins.print') as output:
            build.tool_versions()
            output.assert_any_call("Warning: tested with sdcc 4.5.0", file=sys.stderr)

    def test_docs_v200(self):
        from firmware import recovery
        reference = (ROOT / 'FIRMWARE.md').read_text()
        readme = (ROOT / 'README.md').read_text()
        for token in ('7A', '7C', '52 4D 43 2D 50 43 23'):
            self.assertIn(token, reference.split('## USB program update')[1].split('## ')[0])
        self.assertIn('v1.7.0 tag predates the published sources', reference)
        table = reference.split('## Recovery-critical code\n')[1].split('## ')[0]
        self.assertCountEqual(
            re.findall(r'\| `(0x[0-9A-F]{4}–0x[0-9A-F]{4})`', table),
            [f'0x{lo:04X}–0x{hi:04X}' for lo, hi, _ in recovery.RECOVERY_CRITICAL])
        ram = reference.split('## External RAM map\n')[1].split('## ')[0]
        self.assertCountEqual(
            re.findall(r'\| `(x_\w+)` \| `(0x[\da-f]+)`', ram),
            re.findall(r'^(x_\w+)\s*=\s*(0x[\da-f]+)', (ROOT/'firmware/xram.inc').read_text(), re.M))
        self.assertCountEqual(
            re.findall(r'^\| (\d+\.\d+\.\d+) \|', readme, re.M),
            [entry['version'] for entry in manifest.load()['images'] if entry['version']])

    def test_binary_bytes_preserved(self):
        for path in ('test/fixtures/export-populated.bin', 'docs/Autel-MS509-M45PE16-Stock.bin'):
            result = subprocess.check_output(['git', 'check-attr', 'text', '--', path],
                                             cwd=ROOT, text=True)
            self.assertTrue(result.strip().endswith(': unset'), result)
