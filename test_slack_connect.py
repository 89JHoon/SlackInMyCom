from contextlib import closing
import hashlib
from http.client import HTTPConnection
from threading import Thread
import unittest
from base64 import urlsafe_b64encode
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import slack_connect as app


class SlackSyncTests(unittest.TestCase):
    def test_user_oauth_and_refresh_do_not_use_a_client_secret(self):
        session = app.Session("123.456", None)
        query = parse_qs(urlsplit(session.authorize()).query)
        state, verifier, _ = session.auth_state
        challenge = urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        self.assertEqual(query["redirect_uri"], [app.CALLBACK])
        self.assertEqual(query["code_challenge"], [challenge])
        self.assertNotIn("scope", query)
        with patch.object(app, "slack_api") as api:
            with self.assertRaisesRegex(app.SlackError, "invalid_state"):
                session.finish({"state": ["wrong"], "code": ["fake"]})
            api.assert_not_called()
            api.return_value = {"authed_user": {"access_token": "fake", "refresh_token": "refresh", "expires_in": 1}}
            session.finish({"state": [state], "code": ["fake"]})
            self.assertEqual(api.call_args.kwargs["form"]["code_verifier"], verifier)
            self.assertNotIn("client_secret", api.call_args.kwargs["form"])
            with self.assertRaisesRegex(app.SlackError, "invalid_state"):
                session.finish({"state": [state], "code": ["fake"]})
            api.return_value = {"access_token": "new", "refresh_token": "rotated", "expires_in": 3600}
            self.assertEqual(session.bearer(), "new")
            self.assertEqual(api.call_args.kwargs["form"]["grant_type"], "refresh_token")
            self.assertNotIn("client_secret", api.call_args.kwargs["form"])
            self.assertEqual(session.token["refresh"], "rotated")

    def test_catalog_labels_channels_personal_dms_and_group_dms(self):
        session = app.Session("123.456", None)
        responses = {
            "auth.test": {"url": "https://workspace.slack.com/", "team": "Example", "user_id": "U1"},
            "users.conversations": {"channels": [
                {"id": "C1", "name": "개발"},
                {"id": "D1", "user": "U2", "is_im": True},
                {"id": "G1", "name": "mpdm-u1--u2--u3-1", "is_mpim": True},
            ]},
            "users.list": {"members": [
                {"id": "U2", "profile": {"display_name": "가상 동료"}},
                {"id": "U3", "profile": {"display_name": "가상 운영자"}},
            ]},
            "conversations.members": {"members": ["U1", "U2", "U3"], "response_metadata": {"next_cursor": ""}},
        }
        with patch.object(session, "api", side_effect=lambda method, **_: responses[method]):
            result = session.catalog()
        self.assertEqual([r["label"] for r in result["rooms"]],
                         ["개발", "DM · 가상 동료", "단체 DM · 가상 동료, 가상 운영자"])

    def test_paginated_history_threads_and_downloads_stay_in_the_selected_conversation(self):
        session = app.Session("123.456", None)
        session.identity = {"host": "workspace.slack.com"}
        session.rooms = {"C1": "개발"}
        session.names = {"U1": "가상 작성자"}
        start, end = app.bounds("2026-12-24", "2026-12-24")
        parent = f"{start}.000001"
        reply = f"{start+1}.000000"
        old_parent = f"{start-86400}.000000"
        def respond(method, **p):
            self.assertEqual(p["channel"], "C1")
            self.assertEqual((p["oldest"], p["latest"]), (start, end))
            if method == "conversations.history":
                if p.get("cursor") == "next":
                    return {"messages": [{"ts": f"{end}.000000", "text": "다음날"}]}
                return {"messages": [{"ts": parent, "reply_count": 1, "text": "가상 메시지", "user": "U1"}],
                        "response_metadata": {"next_cursor": "next"}}
            if p["ts"] == old_parent:
                return {"messages": [{"ts": f"{start+2}.000000", "thread_ts": old_parent, "text": "이전 스레드 답글"}]}
            return {"messages": [{"ts": reply, "thread_ts": parent, "text": "", "files": [
                {"id": "F1", "name": "가상.png", "size": 3,
                 "url_private_download": "https://files.slack.com/files-pri/T1-F1/download/test.png"},
                {"id": "F2", "name": "외부.txt", "mode": "external",
                 "url_private": "https://example.org/file"},
            ]}]}

        with patch.object(session, "api", side_effect=respond):
            with self.assertRaisesRegex(app.SlackError, "select_conversation"):
                session.sync({"channel": "C2", "from": "2026-12-24", "to": "2026-12-24"})
            rows = session.sync({"channel": "C1", "from": "2026-12-24", "to": "2026-12-24",
                                 "threads": [old_parent]})
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]["parentUrl"], rows[0]["url"])
        self.assertEqual(rows[0]["author"], "가상 작성자")
        self.assertEqual(rows[1]["files"][0]["url"], "https://files.slack.com/files-pri/T1-F1/test.png")
        self.assertEqual(rows[1]["files"][1]["url"], "")
        self.assertTrue(rows[2]["parentUrl"].endswith(old_parent.replace(".", "")))
        session.token = {"access": "mock"}
        with patch.object(app, "request", return_value=(b"abc", "image/png")) as request:
            self.assertEqual(session.download("F1"), (b"abc", "image/png"))
            self.assertEqual(request.call_args.kwargs, {"token": "mock", "file_redirects": 3})
            with self.assertRaisesRegex(app.SlackError, "external_file"):
                session.download("F2")
            with self.assertRaisesRegex(app.SlackError, "unknown_file"):
                session.download("F3")
            self.assertEqual(request.call_count, 1)

    def test_loopback_rejects_cross_origin_and_consumes_launch_token(self):
        with app.HTTPServer(("127.0.0.1", 0), app.Handler) as server:
            origin = f"http://localhost:{server.server_port}"
            server.launch = "one-use-demo"
            server.cookie = "local-test-session"
            server.session = app.Session("123.456", None)

            def request(method, path, headers=None, body=None):
                with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=3)) as conn:
                    request_headers = {"Host": f"localhost:{server.server_port}", **(headers or {})}
                    conn.request(method, path, body, request_headers)
                    response = conn.getresponse()
                    return response.status, dict(response.getheaders()), response.read()

            with patch.multiple(app, PORT=server.server_port, ORIGIN=origin,
                                CALLBACK=origin + "/slack/callback"):
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    self.assertEqual(request("GET", "/")[0], 403)
                    status, headers, _ = request("GET", "/?launch=one-use-demo")
                    self.assertEqual(status, 303)
                    self.assertIn("HttpOnly", headers["Set-Cookie"])
                    browser = {"Cookie": headers["Set-Cookie"].split(";")[0],
                               "X-SIMC-Request": "local", "Origin": origin}
                    self.assertIn(b"globalThis.simcSlackLocal=true", request("GET", "/", browser)[2])
                    self.assertEqual(request("GET", "/?launch=one-use-demo")[0], 403)
                    cross_site = {**browser, "Origin": "https://example.org"}
                    self.assertEqual(request("POST", "/slack/authorize", cross_site, "{}")[0], 403)
                    self.assertIn(b"code_challenge", request("POST", "/slack/authorize", browser, "{}")[2])
                finally:
                    server.shutdown()
                    thread.join()

    def test_rejects_unsafe_urls_and_incomplete_pagination(self):
        for value in ("https://files.slack.com.example.org/files-pri/a", "https://user@files.slack.com/files-pri/a",
                      "http://files.slack.com/files-pri/a", "https://files.slack.com:443/files-pri/a",
                      "https://files.slack.com/redirect"):
            self.assertEqual(app.permitted_file_url(value), "")
        with self.assertRaisesRegex(app.SlackError, "incomplete_pagination"):
            list(app.pages(lambda *a, **k: {"messages": [], "has_more": True}, "history", "messages"))
        with self.assertRaisesRegex(app.SlackError, "invalid_dates"):
            app.bounds("2026-12-25", "2026-12-24")


if __name__ == "__main__":
    unittest.main()
