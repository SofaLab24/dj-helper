import importlib.metadata
import os
import re
import sys
import tempfile
import unittest

from sqlcipher3 import dbapi2 as sqlite

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'vendor'))
import licenses


class Licenses(unittest.TestCase):
    """The file with the licenses that comes with every release."""
    kind = 'slow'

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'Licenses.txt')
            licenses.main(path)
            cls.text = licenses.read(path)

    def test_every_package_is_in_it(self):
        for d in importlib.metadata.distributions():
            if d.metadata['Name'] != 'pip':
                self.assertIn(f"\n{d.metadata['Name']} {d.version}\n", self.text)

    def test_starts_with_our_own(self):
        self.assertIn('DJ Helper is free software under the GNU General Public License, version 3', self.text)
        self.assertLess(self.text.index('GNU GENERAL PUBLIC LICENSE\n                       Version 3'), self.text.index('GNU LESSER GENERAL PUBLIC LICENSE'))

    def test_the_versions_that_are_typed_in_are_right(self):
        with open(os.path.join(ROOT, 'vendor', 'ffmpeg.sh'), encoding='utf-8') as f:
            self.assertIn(f"\nFFmpeg {re.search(r'^VERSION=(\S+)', f.read(), re.M)[1]}\n", self.text)
        db = sqlite.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("PRAGMA key='x'")
        cipher, ssl = (db.execute(f'PRAGMA {p}').fetchone()[0] for p in ('cipher_version', 'cipher_provider_version'))
        self.assertIn(f'\nSQLCipher {cipher.split()[0]}\n', self.text)
        self.assertIn(f'\nOpenSSL {ssl.split()[1]}, in SQLCipher\n', self.text)
