"""Run the archive locally with read-only Slack OAuth and a private browser store."""
import argparse
import base64
from collections import Counter
from datetime import date, datetime, time as daytime, timedelta, timezone
import hashlib
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import webbrowser

PORT = 8765
ORIGIN = f"http://localhost:{PORT}"
CALLBACK = ORIGIN + "/slack/callback"
KST = timezone(timedelta(hours=9))
SCOPES = ",".join(
    [f"{kind}:{scope}" for kind in ("channels", "groups", "im", "mpim")
     for scope in ("read", "history")] + ["users:read", "files:read"]
)
FILE_CAP = 64 * 1024 * 1024
ID = re.compile(r"[CDG][A-Z0-9]+")
FILE_ID = re.compile(r"F[A-Z0-9]+")
TS = re.compile(r"\d+\.\d{6}")
HTML = Path(__file__).with_name("SlackInMyCom.html")


class SlackError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


HTTP = build_opener(NoRedirect())


def request(url, *, token=None, fields=None, limit=FILE_CAP, file_redirects=0):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    data = urlencode(fields).encode("ascii") if fields is not None else None
    try:
        with HTTP.open(Request(url, data=data, headers=headers), timeout=35) as response:
            if response.headers.get("Content-Length", "").isdigit():
                if int(response.headers["Content-Length"]) > limit:
                    raise SlackError("file_too_large")
            body = response.read(limit + 1)
            if len(body) > limit:
                raise SlackError("file_too_large")
            return body, response.headers.get_content_type()
    except HTTPError as error:
        if file_redirects and error.code in (301, 302, 303, 307, 308):
            target = permitted_file_url(urljoin(url, error.headers.get("Location", "")))
            if target and target != url:
                return request(target, token=token, limit=limit, file_redirects=file_redirects - 1)
        if error.code == 429:
            retry = error.headers.get("Retry-After", "")
            raise SlackError("ratelimited" + (":" + retry if retry.isdigit() else "")) from None
        raise SlackError(f"http_{error.code}") from None
    except (OSError, URLError):
        raise SlackError("network") from None


def slack_api(method, *, token=None, form=None, **params):
    query = "?" + urlencode(params) if params else ""
    body, _ = request("https://slack.com/api/" + method + query,
                      token=token, fields=form, limit=16 * 1024 * 1024)
    try:
        data = json.loads(body)
        if data["ok"]:
            return data
        error = data.get("error", "")
    except (ValueError, KeyError, TypeError):
        raise SlackError("invalid_slack_response") from None
    raise SlackError(error if re.fullmatch(r"[a-z_]+", error) else "slack_error")


def pages(api, method, key, **params):
    cursor = ""
    seen = set()
    while True:
        result = api(method, cursor=cursor, limit=100, **params)
        yield from result.get(key, [])
        cursor = result.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            if result.get("has_more"):
                raise SlackError("incomplete_pagination")
            return
        if cursor in seen:
            raise SlackError("incomplete_pagination")
        seen.add(cursor)


def credential_store():
    # Use only native credential stores; custom/plaintext backends are excluded.
    try:
        if sys.platform == "win32":
            from keyring.backends.Windows import WinVaultKeyring
            return WinVaultKeyring()
        if sys.platform == "darwin":
            from keyring.backends.macOS import Keyring
            return Keyring()
    except ImportError:
        pass
    return None


def permitted_file_url(value):
    if not isinstance(value, str):
        return ""
    try:
        url = urlsplit(value)
        if (url.scheme == "https" and url.netloc == "files.slack.com"
                and url.path.startswith("/files-pri/")):
            return value
    except ValueError:
        pass
    return ""


def bounds(first, last):
    try:
        start, finish = date.fromisoformat(first), date.fromisoformat(last)
        if start.isoformat() != first or finish.isoformat() != last or start > finish:
            raise ValueError
        lower = datetime.combine(start, daytime.min, KST)
        upper = datetime.combine(finish + timedelta(days=1), daytime.min, KST)
    except (TypeError, ValueError, OverflowError):
        raise SlackError("invalid_dates") from None
    return int(lower.timestamp()), int(upper.timestamp())


def message_row(message, label, reference, names):
    stamp = message.get("ts")
    if not isinstance(stamp, str) or not TS.fullmatch(stamp):
        raise SlackError("invalid_message_timestamp")
    body = message.get("text", "").strip()
    reactions = message.get("reactions") or []
    if reactions:
        body += "\n\nReactions: " + ", ".join(f"{r['name']} ({r['count']})" for r in reactions)
    user = message.get("user") or message.get("bot_id") or "Slack"
    parent = message.get("thread_ts")
    return {
        "url": reference(stamp),
        "parentUrl": reference(parent) if parent and parent != stamp else "",
        "channel": label,
        "author": names.get(user) or (message.get("bot_profile") or {}).get("name") or user,
        "sent": datetime.fromtimestamp(int(stamp.split(".")[0]), KST).isoformat(),
        "body": body.strip() or ("첨부파일" if message.get("files") else "Slack 시스템 메시지"),
        "files": [],
    }


class Session:
    def __init__(self, client_id, credentials):
        self.client_id = client_id
        self.credentials = credentials
        self.token = {}
        self.auth_state = None
        self.identity = None
        self.rooms = {}
        self.names = {}
        self.files = {}
        self.error = ""
        self.storage_warning = False
        if credentials:
            try:
                self.token = json.loads(credentials.get_password("SlackInMyCom", client_id) or "{}")
            except Exception:
                self.storage_warning = True

    def save_token(self, issued):
        access = issued.get("access_token")
        if not isinstance(access, str) or not access:
            raise SlackError("missing_user_token")
        self.token = {"access": access, "refresh": issued.get("refresh_token"),
                      "until": time.time() + issued["expires_in"] if issued.get("expires_in") else None}
        if self.credentials:
            try:
                self.credentials.set_password("SlackInMyCom", self.client_id, json.dumps(self.token))
            except Exception:
                self.storage_warning = True

    def bearer(self):
        if not self.token.get("access"):
            raise SlackError("not_connected")
        if self.token.get("until") and self.token["until"] < time.time() + 60:
            if not self.token.get("refresh"):
                raise SlackError("reconnect_required")
            refreshed = slack_api("oauth.v2.access", form={
                "client_id": self.client_id, "grant_type": "refresh_token",
                "refresh_token": self.token["refresh"],
            })
            self.save_token(refreshed.get("authed_user") or refreshed)
        return self.token["access"]

    def api(self, method, **params):
        return slack_api(method, token=self.bearer(), **params)

    def authorize(self):
        verifier = secrets.token_urlsafe(48)
        state = secrets.token_urlsafe(32)
        self.auth_state = (state, verifier, time.monotonic() + 600)
        self.error = ""
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        return "https://slack.com/oauth/v2/authorize?" + urlencode({
            "client_id": self.client_id, "redirect_uri": CALLBACK, "user_scope": SCOPES,
            "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
        })

    def finish(self, query):
        expected = self.auth_state
        state = query.get("state", [""])[0]
        if (not expected or expected[2] < time.monotonic() or not state.isascii()
                or not secrets.compare_digest(state, expected[0])):
            raise SlackError("invalid_state")
        self.auth_state = None
        if query.get("error"):
            raise SlackError("authorization_denied")
        code = query.get("code", [""])[0]
        if not code:
            raise SlackError("missing_code")
        response = slack_api("oauth.v2.access", form={
            "client_id": self.client_id, "code": code, "code_verifier": expected[1],
            "redirect_uri": CALLBACK,
        })
        self.save_token(response.get("authed_user") or {})
        self.identity = None
        self.rooms.clear()
        self.names.clear()
        self.files.clear()

    def disconnect(self):
        if self.credentials:
            try:
                if self.credentials.get_password("SlackInMyCom", self.client_id):
                    self.credentials.delete_password("SlackInMyCom", self.client_id)
            except Exception:
                raise SlackError("credential_store") from None
        self.token = {}
        self.identity = None
        self.auth_state = None
        self.error = ""
        self.rooms.clear()
        self.names.clear()
        self.files.clear()

    def catalog(self):
        ident = self.api("auth.test")
        workspace = urlsplit(ident["url"])
        if workspace.scheme != "https" or not re.fullmatch(r"[a-z0-9-]+\.slack\.com", workspace.netloc):
            raise SlackError("unsupported_workspace")
        rooms = list(pages(self.api, "users.conversations", "channels",
                           types="public_channel,private_channel,im,mpim", exclude_archived="false"))
        if any(room.get("is_im") or room.get("is_mpim") for room in rooms):
            for user in pages(self.api, "users.list", "members"):
                p = user.get("profile") or {}
                self.names[user["id"]] = p.get("display_name") or p.get("real_name") or user.get("name") or user["id"]
        display = {}
        for room in rooms:
            cid = room["id"]
            if not ID.fullmatch(cid):
                continue
            name = room.get("name") or cid
            if room.get("is_mpim"):
                title = (room.get("purpose") or {}).get("value", "")
                if name.startswith("mpdm-"):
                    member_ids = pages(self.api, "conversations.members", "members", channel=cid)
                    title = ", ".join(self.names.get(member, member) for member in member_ids
                                      if member != ident.get("user_id"))
                label = "단체 DM · " + (title or name)
            elif room.get("is_im"):
                member = room.get("user") or cid
                label = "DM · " + self.names.get(member, member)
            else:
                label = name
            display[cid] = label
        counts = Counter(display.values())
        self.rooms = {cid: f"{label} ({cid})" if counts[label] > 1 else label for cid, label in display.items()}
        self.identity = {"host": workspace.netloc, "team": ident["team"], "account": ident["user_id"]}
        return {**self.identity, "displayName": self.names.get(ident["user_id"]) or ident.get("user") or ident["user_id"],
                "rooms": [{"id": cid, "label": label} for cid, label in self.rooms.items()]}

    def sync(self, fields):
        cid = fields.get("channel")
        if not self.identity or not isinstance(cid, str) or cid not in self.rooms:
            raise SlackError("select_conversation")
        start, end = bounds(fields.get("from"), fields.get("to"))
        known = fields.get("threads", [])
        if not isinstance(known, list) or len(known) > 100:
            raise SlackError("invalid_threads")
        if any(not isinstance(ts, str) or not TS.fullmatch(ts) for ts in known):
            raise SlackError("invalid_threads")
        label = self.rooms[cid]
        base = "https://" + self.identity["host"] + "/archives/" + cid + "/p"

        def reference(ts):
            if not isinstance(ts, str) or not TS.fullmatch(ts):
                raise SlackError("invalid_message_timestamp")
            return base + ts.replace(".", "")

        messages, thread_ids = {}, dict.fromkeys(known)
        for m in pages(self.api, "conversations.history", "messages",
                       channel=cid, oldest=start, latest=end, inclusive="true"):
            stamp = m["ts"]
            if start <= int(stamp.split(".")[0]) < end:
                messages[stamp] = m
                if m.get("reply_count"):
                    thread_ids[stamp] = None
        for parent in thread_ids:
            for m in pages(self.api, "conversations.replies", "messages",
                           channel=cid, ts=parent, oldest=start, latest=end, inclusive="true"):
                stamp = m["ts"]
                if start <= int(stamp.split(".")[0]) < end:
                    messages[stamp] = m

        registered, rows = {}, []
        for m in sorted(messages.values(), key=lambda m: m["ts"]):
            row = message_row(m, label, reference, self.names)
            for file in m.get("files", []):
                fid = file.get("id", "")
                if not FILE_ID.fullmatch(fid):
                    continue
                name = (file.get("name") or file.get("title") or fid).strip() or fid
                source = "" if file.get("is_external") or file.get("mode") == "external" else (
                    permitted_file_url(file.get("url_private_download")) or permitted_file_url(file.get("url_private")))
                # Canonical links identify the same Slack original without storing signed queries.
                parts = urlsplit(source)
                if source:
                    path = parts.path.replace("/download/", "/", 1)
                    link = urlunsplit(("https", parts.netloc, path, "", ""))
                else:
                    link = ""
                row["files"].append({"name": name, "url": link, "id": fid})
                registered[fid] = (source, file.get("size"), file.get("mode") == "external" or file.get("is_external"))
            rows.append(row)
        self.files = registered
        return rows

    def download(self, fid):
        if fid not in self.files:
            raise SlackError("unknown_file")
        source, size, external = self.files[fid]
        if external:
            raise SlackError("external_file")
        if not source:
            file = self.api("files.info", file=fid)["file"]
            if file.get("is_external") or file.get("mode") == "external":
                raise SlackError("external_file")
            source = permitted_file_url(file.get("url_private_download")) or permitted_file_url(file.get("url_private"))
            size = file.get("size")
        if not source:
            raise SlackError("file_unavailable")
        if isinstance(size, int) and size > FILE_CAP:
            raise SlackError("file_too_large")
        body, mime = request(source, token=self.bearer(), file_redirects=3)
        if isinstance(size, int) and size != len(body):
            raise SlackError("invalid_file_size")
        return body, mime


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # Paths may contain one-time OAuth codes.

    def reply(self, status, body=b"", mime="application/json; charset=utf-8", **headers):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        self.wfile.write(body)

    def json_reply(self, value, status=200):
        self.reply(status, json.dumps(value, ensure_ascii=False).encode("utf-8"))

    def allowed_host(self):
        return self.headers.get("Host") == f"localhost:{PORT}"

    def authenticated(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("simcLocal")
            return cookie is not None and secrets.compare_digest(cookie.value, self.server.cookie)
        except (CookieError, TypeError):
            return False

    def api_request(self):
        return self.authenticated() and self.headers.get("X-SIMC-Request") == "local"

    def do_GET(self):
        if not self.allowed_host():
            return self.reply(403)
        url = urlsplit(self.path)
        q = parse_qs(url.query)
        launch = q.get("launch", [""])[0]
        if url.path == "/" and self.server.launch and launch.isascii() and secrets.compare_digest(launch, self.server.launch):
            self.server.launch = None
            return self.reply(303, Location="/",
                              Set_Cookie=f"simcLocal={self.server.cookie}; HttpOnly; SameSite=Lax; Path=/")
        if url.path == "/slack/callback":
            try:
                self.server.session.finish(q)
            except SlackError as error:
                self.server.session.error = str(error)
            return self.reply(303, Location="/")
        if url.path == "/" and self.authenticated():
            html = HTML.read_text(encoding="utf-8").replace(
                "<script>", "<script>globalThis.simcSlackLocal=true;\n", 1)
            return self.reply(200, html.encode("utf-8"), "text/html; charset=utf-8")
        if not self.api_request():
            return self.reply(403)
        session = self.server.session
        try:
            if url.path == "/slack/status":
                return self.json_reply({"connected": bool(session.token.get("access")),
                                        "error": session.error,
                                        "persistent": bool(session.credentials and not session.storage_warning)})
            if url.path.startswith("/slack/file/"):
                body, mime = session.download(url.path.removeprefix("/slack/file/"))
                return self.reply(200, body, mime, Content_Disposition="attachment")
        except SlackError as error:
            return self.json_reply({"error": str(error)}, 400)
        self.reply(404)

    def do_POST(self):
        if not self.allowed_host() or not self.api_request() or self.headers.get("Origin") != ORIGIN:
            return self.reply(403)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 8192:
                return self.reply(400)
            fields = json.loads(self.rfile.read(length))
            if not isinstance(fields, dict):
                return self.reply(400)
        except (ValueError, TypeError):
            return self.reply(400)
        session = self.server.session
        try:
            if self.path == "/slack/authorize":
                return self.json_reply({"url": session.authorize()})
            if self.path == "/slack/disconnect":
                session.disconnect()
                return self.json_reply({})
            if self.path == "/slack/catalog":
                return self.json_reply(session.catalog())
            if self.path == "/slack/sync":
                return self.json_reply({"messages": session.sync(fields)})
        except SlackError as error:
            return self.json_reply({"error": str(error)}, 400)
        self.reply(404)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-id", default=os.environ.get("SLACKINMYCOM_CLIENT_ID"))
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not args.client_id or not re.fullmatch(r"\d+\.\d+", args.client_id):
        parser.error("Set SLACKINMYCOM_CLIENT_ID or pass --client-id with the Slack app Client ID.")
    with HTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.cookie = secrets.token_urlsafe(32)
        server.launch = secrets.token_urlsafe(32)
        server.session = Session(args.client_id, credential_store())
        launch = f"{ORIGIN}/?launch={server.launch}"
        if args.no_browser or not webbrowser.open(launch):
            print(launch, flush=True)
        print(f"SlackInMyCom: {ORIGIN} (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
