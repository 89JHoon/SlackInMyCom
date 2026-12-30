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

from archive_v2 import location, run, check
from slack_connect import Handler, HTML


class Viewer(Handler):
    def authorized(self):
        token = self.headers.get("X-SIMC-Viewer", "")
        return (self.headers.get("Host") == self.server.address and token.isascii()
                and secrets.compare_digest(token, self.server.token))

    def do_POST(self):
        if self.path not in ("/messages", "/favorite"):
            return self.reply(405)
        if not self.authorized() or self.headers.get("Origin") != "http://" + self.server.address:
            return self.reply(403)
        if self.headers.get_content_type() != "application/json":
            return self.reply(415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 32 * 1024**2:
                return self.reply(413)
            raw = self.rfile.read(size)
            check(len(raw) == size)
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
            if self.path == "/snapshot":
                rows = self.server.db.execute("SELECT raw FROM messages ORDER BY rowid")
                messages = [json.loads(row[0]) for row in rows]
                return self.json_reply(dict(messages=messages, files=[
                    [entry["key"], entry["type"]] for entry in self.server.entries]))
            match = re.fullmatch(r"/copy/([0-9]{1,9})", self.path)
            if not match or int(match[1]) >= len(self.server.entries):
                return self.reply(404)
            entry = self.server.entries[int(match[1])]
            rows = self.server.db.execute(
                "SELECT content FROM chunks WHERE file_key=? ORDER BY seq", (entry["key"],))
            parts = []
            for (part,), digest in zip(rows, entry["hashes"]):
                check(hashlib.sha256(part).hexdigest() == digest)
                parts.append(part)
            check(len(parts) == len(entry["hashes"]) and sum(map(len, parts)) == entry["size"])
            self.reply(200, b"".join(parts), "application/octet-stream", Content_Disposition="attachment")
        except (sqlite3.Error, ValueError, KeyError, TypeError):
            self.reply(500)


def read_source(db):
    check(db.execute("PRAGMA user_version").fetchone() == (2,))
    header, meta = db.execute("SELECT header,metadata FROM source").fetchone()
    check(header == f"SIMC1 {len(meta)} {hashlib.sha256(meta).hexdigest()}\n".encode())
    source = json.loads(meta)
    check(source["messages"])
    rows = db.execute("SELECT url,raw FROM messages ORDER BY rowid")
    for expected in source["messages"]:
        row = rows.fetchone()
        check(row and row[0] == expected["url"] and json.loads(row[1]) == expected)
    check(rows.fetchone() is None)
    return source


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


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
            if not added:
                return result
        meta = encode(source).encode()
        check(len(meta) <= 256 * 1024**2)
        header = f"SIMC1 {len(meta)} {hashlib.sha256(meta).hexdigest()}\n".encode()
        db.execute("UPDATE source SET header=?, metadata=?", (header, meta))
        return result


def viewer(db):
    with db:
        db.execute("BEGIN")
        source = read_source(db)
    server = HTTPServer(("127.0.0.1", 0), Viewer)
    server.address = "127.0.0.1:%d" % server.server_port
    server.token = secrets.token_urlsafe(32)
    server.db = db
    server.entries = source["entries"]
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
