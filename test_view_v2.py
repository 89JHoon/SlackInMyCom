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

    def attach(self, key, name, data, status=200, digest=None):
        import hashlib
        info = dict(key=key, name=name, size=len(data), digest=digest or hashlib.sha256(data).hexdigest())
        headers = {"X-SIMC-Viewer": self.server.token, "Content-Type": "application/octet-stream",
                   "Origin": "http://" + self.server.address}
        with closing(HTTPConnection(self.server.address, timeout=5)) as client:
            client.request("POST", "/attach", json.dumps(info).encode() + b"\n" + data, headers)
            response = client.getresponse()
            self.assertEqual(response.status, status)
            if status == 200:
                return json.loads(response.read())["state"]

    def test_attachment_lifecycle(self):
        self.start()
        old = json.loads(self.request("/snapshot"))["messages"][0]
        name = "문서.txt"
        new = dict(old, url="https://example.org/5", files=[dict(name=name)] * 2)
        self.post("/messages", [new])
        keys = [json.dumps([new["url"], name, "", i], ensure_ascii=False, separators=(",", ":"))
                for i in range(3)]
        content = b"A" * (4194304 + 7)
        self.attach(keys[0], "wrong", b"x", 400)
        self.attach(keys[0], name, b"", 400)
        self.attach(keys[0], name, b"x", 400, "wrong")
        self.attach(keys[2], name, b"x", 400)
        self.assertEqual(self.attach(keys[0], name, content), "stored")
        self.assertEqual(self.attach(keys[0], name, content), "existing")
        self.assertEqual(self.attach(keys[0], name, b"other"), "conflict")
        self.assertEqual(self.attach(keys[1], name, content), "shared")
        self.assertEqual(self.request("/copy/2"), content)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM chunks").fetchone(), (4,))
            db.execute("UPDATE chunks SET content=x'00' WHERE seq=3")
        self.assertEqual(json.loads(self.request("/audit"))["damaged"], keys[:2])
        self.request("/backup", 500)
        self.assertEqual(self.attach(keys[1], name, content), "repaired")
        self.assertFalse(json.loads(self.request("/audit"))["damaged"])
        backup = self.path.with_suffix(".full.simc")
        backup.write_bytes(self.request("/backup"))
        restored = self.path.with_suffix(".full.sqlite")
        self.assertEqual(run("import", backup, restored), (3, 3, 0))
        with closing(sqlite3.connect(restored)) as db:
            for key in keys[:2]:
                rows = db.execute("SELECT content FROM chunks WHERE file_key=? ORDER BY seq", (key,))
                self.assertEqual(b"".join(r[0] for r in rows), content)

    def test_gpt_batch(self):
        import hashlib
        self.start()
        old = json.loads(self.request("/snapshot"))["messages"][0]
        name = "업무.pdf"
        item = dict(old, url="https://demo.slack.com/archives/C123/p42", files=[dict(name=name)] * 2)
        def batch(rows, parts, status=200, bad=False):
            files = [dict(key=json.dumps([item["url"], name, "", i], ensure_ascii=False, separators=(",", ":")),
                          name=name, size=len(blob), digest=hashlib.sha256(blob).hexdigest())
                     for i, blob in enumerate(parts)]
            if bad:
                files[-1]["digest"] = "bad"
            body = json.dumps(dict(messages=rows, files=files)).encode() + b"\n" + b"".join(parts)
            headers = {"X-SIMC-Viewer": self.server.token, "Content-Type": "application/octet-stream",
                       "Origin": "http://" + self.server.address}
            with closing(HTTPConnection(self.server.address, timeout=5)) as client:
                client.request("POST", "/gpt-import", body, headers)
                response = client.getresponse()
                self.assertEqual(response.status, status)
                if status == 200:
                    return json.loads(response.read())["stored"]
        batch([item], [b"one", b"two"], 400, bad=True)
        snapshot = json.loads(self.request("/snapshot"))
        self.assertEqual((len(snapshot["messages"]), len(snapshot["files"])), (2, 1))
        self.assertEqual(batch([item], [b"one"]), 1)
        self.assertEqual(batch([], [b"one", b"two"]), 1)
        self.assertEqual(batch([item], [b"one", b"two"]), 0)
        batch([], [b"new"], 400)
        self.assertEqual(self.request("/copy/1"), b"one")
        self.assertEqual(self.request("/copy/2"), b"two")
        backup = self.path.with_suffix(".gpt.simc")
        backup.write_bytes(self.request("/backup"))
        self.assertEqual(run("verify", backup, self.path), (3, 3, 0))
