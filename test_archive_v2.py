from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest

from archive_v2 import run


class SnapshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = subprocess.check_output(
            ["node", "browser-test.cjs", "--fixture"], cwd=Path(__file__).resolve().parent)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.db = root / "v2" / "archive.sqlite"
        self.source = root / "input.simc"
        self.output = root / "output.simc"
        self.source.write_bytes(self.data)

    def test_roundtrip(self):
        self.assertEqual(run("verify", self.source, self.db), (2, 1, 0))
        self.assertFalse(self.db.exists())
        run("import", self.source, self.db)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM messages").fetchone(), (2,))
        with self.assertRaises(FileExistsError):
            run("import", self.source, self.db)
        run("export", self.output, self.db)
        with self.assertRaises(FileExistsError):
            run("export", self.output, self.db)
        self.assertEqual(self.output.read_bytes(), self.data)

    def test_damage(self):
        for data in (self.data[:10], self.data[:-1], self.data[:-1]+b"x", self.data+b"x",
                     self.data.replace(b'"messages"', b'"meSSages"', 1)):
            self.source.write_bytes(data)
            with self.assertRaises(ValueError):
                run("import", self.source, self.db)
            self.assertFalse(self.db.exists())

    def test_bad_database(self):
        run("import", self.source, self.db)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DELETE FROM chunks")
        with self.assertRaises(ValueError):
            run("export", self.output, self.db)
        self.assertFalse(self.output.exists())
