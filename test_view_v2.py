from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from threading import Thread
import unittest

from archive_v2 import run
from view_v2 import viewer


class ViewerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = Path(tmp.name) / "sample.simc"
        self.path = source.with_suffix(".sqlite")
        source.write_bytes(subprocess.check_output(
            ["node", "browser-test.cjs", "--fixture"], cwd=Path(__file__).resolve().parent))
        run("import", source, self.path)

    def start(self):
        db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, check_same_thread=False)
        self.addCleanup(db.close)
        self.server = viewer(db)
        self.addCleanup(self.server.server_close)
        thread = Thread(target=self.server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, path, status=200, method="GET", auth=True):
        headers = {"X-SIMC-Viewer": self.server.token} if auth else {}
        with closing(HTTPConnection(self.server.address, timeout=5)) as client:
            client.request(method, path, headers=headers)
            response = client.getresponse()
            self.assertEqual(response.status, status)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.read()

    def test_session(self):
        self.start()
        self.assertIn(b"globalThis.simcV2=true", self.request("/", auth=False))
        self.request("/snapshot", 403, auth=False)
        self.request("/copy/0", 403, auth=False)
        self.request("/snapshot", 405, method="POST")
        self.request("/copy/1", 404)
        snapshot = json.loads(self.request("/snapshot"))
        self.assertEqual(snapshot["messages"][1]["body"], "답변")
        self.assertEqual(snapshot["files"][0][1], "application/pdf")
        self.assertEqual(self.request("/copy/0"), bytes(4194306) + bytes([187]))

    def test_damaged_copy(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE chunks SET content=x'00' WHERE seq=2")
        self.start()
        self.request("/copy/0", 500)

    def test_damaged_message(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE messages SET raw='{}'")
        with self.assertRaises(ValueError):
            self.start()

    def post(self, path, payload, expected=200, origin=None):
        headers = {"X-SIMC-Viewer": self.server.token, "Content-Type": "application/json",
                   "Origin": origin or "http://" + self.server.address}
        with closing(HTTPConnection(self.server.address, timeout=5)) as client:
            client.request("POST", path, json.dumps(payload).encode(), headers)
            response = client.getresponse()
            self.assertEqual(response.status, expected)
            if expected == 200:
                return json.loads(response.read())

    def test_add_favorite_and_export(self):
        self.start()
        old, reply = json.loads(self.request("/snapshot"))["messages"]
        new = dict(reply, url="https://example.org/3", body="추가", starred=False)
        self.post("/messages", [new], 403, origin="https://example.org")
        self.post("/messages", [new, {}], 400)
        self.assertEqual(self.post("/messages", [new, new, dict(old, body="수정")]),
                         {"added": 1, "skipped": 2})
        self.post("/favorite", {"url": new["url"], "starred": True})
        self.post("/favorite", {"url": reply["url"], "starred": False})
        self.post("/favorite", {"url": old["url"], "starred": "true"}, 400)
        self.assertEqual(self.post("/messages", [new])["added"], 0)
        expected = [old, dict(reply, starred=False), dict(new, starred=True)]
        self.assertEqual(json.loads(self.request("/snapshot"))["messages"], expected)
        backup = self.path.with_suffix(".out.simc")
        restored = self.path.with_suffix(".restored")
        self.assertEqual(run("export", backup, self.path), (3, 1, 0))
        run("import", backup, restored)
        for path in [self.path, restored]:
            with closing(sqlite3.connect(path)) as db:
                rows = db.execute("SELECT raw FROM messages ORDER BY rowid")
                self.assertEqual([json.loads(r[0]) for r in rows], expected)
