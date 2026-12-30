"""Opt-in SIMC1 snapshot migration. Never open the v1 database."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

BLOCK = 4194304


def location():
    home = Path.home()
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or "")
        if not base.is_absolute():
            base = home / "AppData" / "Local"
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = home / ".local" / "share"
    return base / "SlackInMyCom" / "v2" / "archive.sqlite"


def check(ok):
    if not ok:
        raise ValueError("백업 형식 또는 무결성 오류")


def inspect_bundle(src, db=None):
    header = src.readline(128)
    match = re.fullmatch(rb"SIMC1 ([0-9]+) ([a-f0-9]{64})\n", header)
    check(match)
    length = int(match[1])
    check(length <= 256 * 1024**2)
    meta = src.read(length)
    check(len(meta) == length and hashlib.sha256(meta).hexdigest().encode() == match[2])
    doc = json.loads(meta.decode())
    messages, entries = doc["messages"], doc["entries"]
    check(isinstance(messages, list) and messages and isinstance(entries, list))
    if db is not None:
        db.execute("PRAGMA user_version=2")
        db.execute("CREATE TABLE source(header BLOB, metadata BLOB)")
        db.execute("INSERT INTO source VALUES (?,?)", (header, meta))
        db.execute("CREATE TABLE messages(url TEXT PRIMARY KEY, channel TEXT, sent TEXT, author TEXT, body TEXT, raw TEXT)")
        db.execute("CREATE INDEX timeline ON messages(channel,sent)")
        db.execute("CREATE TABLE chunks(seq INTEGER PRIMARY KEY, file_key TEXT, content BLOB)")
    seen, refs = set(), set()
    for m in messages:
        check(all(isinstance(m[k], str) and m[k].strip() for k in
                  ("url", "channel", "sent", "author", "body")))
        url = m["url"]
        check(url.startswith("https://") and url not in seen)
        seen.add(url)
        parent = m.get("parentUrl") or ""
        check(parent != url and (not parent or parent.startswith("https://")))
        files = m.get("files", [])
        check(isinstance(files, list))
        counts = {}
        for f in files:
            name, link = f["name"], f.get("url") or ""
            check(isinstance(name, str) and name.strip() and isinstance(link, str))
            pair = (name, link)
            index = counts.get(pair, 0)
            counts[pair] = index + 1
            refs.add(json.dumps([url, name, link, index], ensure_ascii=False, separators=(",", ":")))
        if db is not None:
            db.execute("INSERT INTO messages VALUES (?,?,?,?,?,?)",
                       (url, m["channel"], m["sent"], m["author"], m["body"], json.dumps(m, ensure_ascii=False)))
    for entry in entries:
        key, size, hashes = entry["key"], entry["size"], entry["hashes"]
        check(key in refs and type(size) is int and size >= 0 and isinstance(entry["type"], str))
        refs.remove(key)
        check(isinstance(hashes, list) and len(hashes) == (size + BLOCK - 1) // BLOCK)
        for digest in hashes:
            count = min(size, BLOCK)
            data = src.read(count)
            check(len(data) == count and hashlib.sha256(data).hexdigest() == digest)
            if db is not None:
                db.execute("INSERT INTO chunks(file_key,content) VALUES (?,?)", (key, data))
            size -= count
    check(not src.read(1))
    return len(seen), len(entries), len(refs)


def storage_key(db, key):
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='copy_refs'").fetchone():
        row = db.execute("SELECT original FROM copy_refs WHERE file_key=?", (key,)).fetchone()
        if row:
            return row[0]
    return key


def verified_parts(db, entry):
    key = storage_key(db, entry["key"])
    rows = db.execute("SELECT content FROM chunks WHERE file_key=? ORDER BY seq", (key,))
    remaining = entry["size"]
    for digest in entry["hashes"]:
        row = rows.fetchone()
        check(row and len(row[0]) == min(BLOCK, remaining))
        check(hashlib.sha256(row[0]).hexdigest() == digest)
        remaining -= len(row[0])
        yield row[0]
    check(remaining == 0 and rows.fetchone() is None)


def run(action, path, database):
    if action == "verify":
        with path.open("rb") as src:
            return inspect_bundle(src)
    importing = action == "import"
    dest = database if importing else path
    if dest.exists():
        raise FileExistsError(dest)
    if importing:
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Publish only a complete snapshot. A hard link fails if another writer won.
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder) / "snapshot"
        if importing:
            tmp.touch(mode=0o600)
            with path.open("rb") as src, closing(sqlite3.connect(tmp)) as db, db:
                result = inspect_bundle(src, db)
                check(db.execute("PRAGMA integrity_check").fetchone() == ("ok",))
        else:
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
                db.execute("BEGIN")
                check(db.execute("PRAGMA user_version").fetchone() == (2,))
                header, meta = db.execute("SELECT header, metadata FROM source").fetchone()
                tmp.touch(mode=0o600)
                with tmp.open("wb") as out:
                    out.write(header)
                    out.write(meta)
                    for entry in json.loads(meta)["entries"]:
                        for part in verified_parts(db, entry):
                            out.write(part)
            with tmp.open("rb") as src:
                result = inspect_bundle(src)
        os.link(tmp, dest)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["verify", "import", "export"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        print("메시지 %d건, 원본 %d개, 원본 없는 참조 %d개" % run(args.action, args.file, location()))
    except FileExistsError:
        parser.exit(1, "대상이 이미 존재합니다. 덮어쓰지 않았습니다.\n")
    except (ValueError, TypeError, AttributeError, KeyError, OSError, sqlite3.Error, RecursionError):
        parser.exit(1, "실패했습니다. 백업 형식, 파일 경로와 저장 공간, 하드 링크 지원을 확인하세요.\n")
