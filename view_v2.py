"""Serve a local v2 archive to one local browser session."""
import argparse
from contextlib import closing
import hashlib
from http.server import HTTPServer
import json
from pathlib import Path
import re
import secrets
import sqlite3
import webbrowser
import unicodedata
import tempfile
import shutil

from archive_v2 import location, run, check, BLOCK, storage_key, verified_parts
from slack_connect import Handler, HTML


class Viewer(Handler):
    def authorized(self):
        token = self.headers.get("X-SIMC-Viewer", "")
        return (self.headers.get("Host") == self.server.address and token.isascii()
                and secrets.compare_digest(token, self.server.token))

    def do_POST(self):
        if self.path not in ("/messages", "/favorite", "/attach", "/gpt-import"):
            return self.reply(405)
        if not self.authorized() or self.headers.get("Origin") != "http://" + self.server.address:
            return self.reply(403)
        upload = self.path in ("/attach", "/gpt-import")
        if self.headers.get_content_type() != ("application/octet-stream" if upload else "application/json"):
            return self.reply(415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            limit = {"/attach": 65, "/gpt-import": 96}.get(self.path, 32)
            if not 0 < size <= limit * 1024**2:
                return self.reply(413)
            raw = self.rfile.read(size)
            check(len(raw) == size)
            if upload:
                info, content = raw.split(b"\n", 1)
                if self.path == "/gpt-import":
                    check(len(info) <= 32 * 1024**2 and len(content) <= 64 * 1024**2)
                    result = import_gpt(self.server.db, json.loads(info), content)
                else:
                    check(len(info) <= 1024**2)
                    result = attach(self.server.db, json.loads(info), content)
            else:
                result = save(self.server.db, self.path, json.loads(raw.decode("utf-8-sig")))
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError):
            return self.reply(400)
        except sqlite3.Error:
            return self.reply(503)
        self.json_reply(result)

    def do_GET(self):
        if self.headers.get("Host") != self.server.address:
            return self.reply(403)
        if self.path == "/":
            page = HTML.read_text(encoding="utf-8").replace(
                "<script>", "<script>globalThis.simcV2=true;\n", 1)
            return self.reply(200, page.encode(), "text/html; charset=utf-8",
                              Content_Security_Policy="default-src 'none'; script-src 'unsafe-inline'; "
                              "style-src 'unsafe-inline'; img-src blob: data:; connect-src 'self'; "
                              "base-uri 'none'; frame-ancestors 'none'")
        if not self.authorized():
            return self.reply(403)
        try:
            db = self.server.db
            if self.path == "/backup":
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / "backup.simc"
                    run("export", path, self.server.database)
                    with path.open("rb") as src:
                        self.send_response(200)
                        self.send_header("Content-Length", str(path.stat().st_size))
                        self.send_header("Content-Type", "application/octet-stream")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Content-Disposition", "attachment")
                        self.end_headers()
                        return shutil.copyfileobj(src, self.wfile)
            if self.path in ("/snapshot", "/audit"):
                source = read_source(db)
                if self.path == "/snapshot":
                    return self.json_reply(dict(messages=source["messages"], files=[
                        [entry["key"], entry["type"]] for entry in source["entries"]]))
                damaged = []
                for entry in source["entries"]:
                    try:
                        for _ in verified_parts(db, entry):
                            pass
                    except ValueError:
                        damaged.append(entry["key"])
                return self.json_reply(dict(damaged=damaged))
            match = re.fullmatch(r"/copy/([0-9]{1,9})", self.path)
            if not match:
                return self.reply(404)
            entries = manifest(db)["entries"]
            if int(match[1]) >= len(entries):
                return self.reply(404)
            entry = entries[int(match[1])]
            self.reply(200, b"".join(verified_parts(db, entry)), "application/octet-stream",
                       Content_Disposition="attachment")
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
            self.reply(500)


def manifest(db):
    check(db.execute("PRAGMA user_version").fetchone() == (2,))
    header, meta = db.execute("SELECT header,metadata FROM source").fetchone()
    check(header == f"SIMC1 {len(meta)} {hashlib.sha256(meta).hexdigest()}\n".encode())
    source = json.loads(meta)
    check(source["messages"])
    return source


def read_source(db):
    source = manifest(db)
    rows = db.execute("SELECT url,raw FROM messages ORDER BY rowid")
    for expected in source["messages"]:
        row = rows.fetchone()
        check(row and row[0] == expected["url"] and json.loads(row[1]) == expected)
    check(rows.fetchone() is None)
    return source


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def insert_messages(db, messages, payload):
    added = 0
    for m in payload:
        check(isinstance(m, dict) and all(isinstance(m[k], str) and m[k].strip()
              for k in ("url", "channel", "sent", "author", "body")))
        url, parent = m["url"], m.get("parentUrl", "")
        check(url.startswith("https://") and url == url.strip())
        check(isinstance(parent, str) and parent != url and (not parent or parent.startswith("https://")))
        check(isinstance(m.get("starred", False), bool))
        check(isinstance(m.get("files", []), list))
        for f in m.get("files", []):
            check(isinstance(f["name"], str) and f["name"].strip()
                  and isinstance(f.get("url") or "", str))
        row = db.execute("INSERT INTO messages VALUES (?,?,?,?,?,?) ON CONFLICT(url) DO NOTHING",
                         (url, m["channel"], m["sent"], m["author"], m["body"], encode(m)))
        if row.rowcount:
            messages.append(m)
            added += 1
    result = {"added": added, "skipped": len(payload) - added}
    return result


def save(db, route, payload):
    # Keep the SIMC manifest and searchable rows in the same SQLite commit.
    with db:
        db.execute("BEGIN IMMEDIATE")
        source = read_source(db)
        messages = source["messages"]
        if route == "/favorite":
            url, starred = payload["url"], payload["starred"]
            check(isinstance(starred, bool))
            message = next((m for m in messages if m["url"] == url), None)
            check(message is not None)
            message["starred"] = starred
            db.execute("UPDATE messages SET raw=? WHERE url=?", (encode(message), url))
            result = {"starred": starred}
        else:
            check(route == "/messages" and isinstance(payload, list) and payload)
            result = insert_messages(db, messages, payload)
            if not result["added"]:
                return result
        update_manifest(db, source)
        return result


def update_manifest(db, source):
    meta = encode(source).encode()
    check(len(meta) <= 256 * 1024**2)
    header = f"SIMC1 {len(meta)} {hashlib.sha256(meta).hexdigest()}\n".encode()
    db.execute("UPDATE source SET header=?, metadata=?", (header, meta))


def import_gpt(db, meta, content):
    """Commit verified copies and message rows together, including late copies."""
    rows, files = meta["messages"], meta["files"]
    check(isinstance(rows, list) and isinstance(files, list) and files)
    with db:
        db.execute("BEGIN IMMEDIATE")
        source = read_source(db)
        result = insert_messages(db, source["messages"], rows)
        offset = stored = 0
        seen = set()
        for info in files:
            size = info["size"]
            check(type(size) is int and 0 < size <= len(content) - offset)
            check(info["key"] not in seen)
            seen.add(info["key"])
            state = insert_copy(db, source, info, content[offset:offset + size])["state"]
            check(state != "conflict")
            stored += state != "existing"
            offset += size
        check(offset == len(content))
        update_manifest(db, source)
        return dict(result, stored=stored)


def attach(db, info, content):
    with db:
        db.execute("BEGIN IMMEDIATE")
        source = read_source(db)
        result = insert_copy(db, source, info, content)
        if result["state"] in ("stored", "shared"):
            update_manifest(db, source)
        return result


def insert_copy(db, source, info, content):
    key, name = info["key"], info["name"]
    url, expected, link, index = json.loads(key)
    check(isinstance(name, str) and isinstance(expected, str) and type(index) is int)
    check(unicodedata.normalize("NFC", name) == unicodedata.normalize("NFC", expected))
    check(key == encode([url, expected, link, index]))
    check(0 < len(content) <= 64 * 1024**2 and len(content) == info["size"])
    check(hashlib.sha256(content).hexdigest() == info["digest"])
    hashes = [hashlib.sha256(content[i:i+BLOCK]).hexdigest() for i in range(0, len(content), BLOCK)]
    mime = "application/octet-stream"
    for signature, kind in [(b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpeg"),
                            (b"GIF87a", "gif"), (b"GIF89a", "gif")]:
        if content.startswith(signature):
            mime = "image/" + kind
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        mime = "image/webp"
    if re.search(r"\.(png|jpe?g|gif|webp)$", name, re.I):
        check(mime.startswith("image/"))
    message = next((m for m in source["messages"] if m["url"] == url), None)
    check(message and 0 <= index < sum(f["name"] == expected and (f.get("url") or "") == link
                                     for f in message.get("files", [])))
    entries = source["entries"]
    previous = next((e for e in entries if e["key"] == key), None)
    original = key
    state = "stored"
    if previous:
        if previous["hashes"] != hashes or previous["size"] != len(content):
            return {"state": "conflict"}
        try:
            for _ in verified_parts(db, previous):
                pass
            return {"state": "existing"}
        except ValueError:
            original = storage_key(db, key)
            db.execute("DELETE FROM chunks WHERE file_key=?", (original,))
            state = "repaired"
    else:
        same = next((e for e in entries if e["hashes"] == hashes and e["size"] == len(content)), None)
        if same:
            for _ in verified_parts(db, same):
                pass
            original = storage_key(db, same["key"])
            db.execute("CREATE TABLE IF NOT EXISTS copy_refs(file_key TEXT PRIMARY KEY, original TEXT)")
            db.execute("INSERT INTO copy_refs VALUES (?,?)", (key, original))
            state = "shared"
        entries.append(dict(key=key, size=len(content), type=mime, hashes=hashes))
    if state != "shared":
        db.executemany("INSERT INTO chunks(file_key,content) VALUES (?,?)",
                       ((original, content[i:i+BLOCK]) for i in range(0, len(content), BLOCK)))
    for _ in verified_parts(db, previous or entries[-1]):
        pass
    return {"state": state}


def viewer(db):
    with db:
        db.execute("BEGIN")
        read_source(db)
        db.execute("CREATE INDEX IF NOT EXISTS chunks_by_file ON chunks(file_key,seq)")
    server = HTTPServer(("127.0.0.1", 0), Viewer)
    server.address = "127.0.0.1:%d" % server.server_port
    server.token = secrets.token_urlsafe(32)
    server.db = db
    server.database = Path(db.execute("PRAGMA database_list").fetchone()[2])
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--import", dest="source", type=Path, help="최초 실행 시 SIMC1 사본 생성")
    args = parser.parse_args()
    path = location()
    try:
        if args.source:
            run("import", args.source, path)
        if not path.is_file():
            parser.error('보관함이 없습니다. view_v2.py --import "백업.simc"로 시작하세요.')
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, viewer(db) as server:
            url = f"http://{server.address}/#{server.token}"
            print("v2.0 SQLite · 종료 Ctrl+C · 개인용 주소를 공유하지 마세요.", url, flush=True)
            webbrowser.open(url)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except FileExistsError:
        parser.error("이미 보관함이 있습니다. --import 없이 실행하세요.")
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        parser.error("보관함을 열 수 없습니다. 백업 형식과 파일 상태를 확인하세요.")


if __name__ == "__main__":
    main()
