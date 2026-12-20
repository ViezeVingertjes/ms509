"""Offline repository consistency checks."""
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
