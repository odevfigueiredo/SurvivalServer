import base64
from contextlib import closing
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock

from survival import ruby_hub
from sdk import plugin
import server


class HubHttpTests(unittest.TestCase):
    passwd = "Survival!example45"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "data"
        server.ensure_db(self.data)
        for account, role in (("admin", "admin"), ("ops", "admin"), ("reader", "leitor")):
            server.add_user(self.data, account, self.passwd, role)
        httpd = server.SurvivalHTTPServer(("127.0.0.1", 0), self.data, 4)
        self.addCleanup(httpd.server_close)
        self.host, self.port = httpd.server_address
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(httpd.shutdown)
        example = Path(__file__).resolve().parents[1] / "sdk" / "example"
        _, self.bundle = plugin.build(example)
        self.content = {"bundle": base64.b64encode(self.bundle).decode("ascii")}

    def req(self, method, path, wanted, data=None, credentials=None, extra=None):
        headers = {"Content-Type": "application/json"}
        if credentials:
            cookie, csrf = credentials
            headers |= {"Cookie": cookie, "X-CSRF-Token": csrf}
        headers |= extra or {}
        with closing(http.client.HTTPConnection(self.host, self.port, timeout=4)) as con:
            con.request(method, path, None if data is None else json.dumps(data), headers)
            response = con.getresponse()
            obj = json.loads(response.read())
            self.assertEqual(response.status, wanted, obj)
            return obj, response.getheader("Set-Cookie", "").split(";", 1)[0]

    def login(self, username):
        _, cookie = self.req("POST", "/api/login", 200, {"username": username, "password": self.passwd})
        me, _ = self.req("GET", "/api/me", 200, credentials=(cookie, ""))
        return (cookie, me["session"]["csrf"])

    def hub(self, action, code=200, data=None, session=None, extra=None):
        return self.req("GET" if action in ("snapshot", "pages") else "POST",
                        f"/api/v1/hub/{action}", code, data, session, extra)[0]

    def confirmation(self, reviewed):
        return {"ticket": reviewed["ticket"], "sha256": reviewed["plugin"]["sha256"],
                "permissions": reviewed["plugin"]["permissions"], "confirm": True}

    def test_session_revocation_during_validation_blocks_install(self):
        admin = self.login("admin")
        review = self.hub("review", 200, self.content, admin)
        real_unpack = ruby_hub.unpack

        def revoked(bundle):
            result = real_unpack(bundle)
            with closing(server.connect(self.data)) as con, con:
                con.execute("DELETE FROM sessions WHERE username='admin'")
            return result

        with mock.patch.object(ruby_hub, "unpack", side_effect=revoked):
            self.hub("install", 401, self.confirmation(review), admin)
        self.assertEqual(self.hub("snapshot", session=self.login("admin"))["plugins"], [])

    def test_offline_http_workflow_and_permission_boundaries(self):
        self.hub("pages", 401)
        reader = self.login("reader")
        admin = self.login("admin")
        ops = self.login("ops")
        self.hub("snapshot", 403, session=reader)
        self.hub("review", 403, self.content, reader)
        self.hub("review", 403, self.content, (admin[0], "incorrect"))
        self.hub("review", 403, self.content, admin, {"Origin": "https://example.invalid"})
        settings, _ = self.req("GET", "/api/v1/profiles/snapshot", 200, credentials=admin)
        self.req("POST", "/api/v1/profiles/apply", 200,
                 {"profile": "offline", "revision": settings["revision"], "confirm": True}, admin)
        with mock.patch.object(ruby_hub, "_fetch", side_effect=AssertionError("no outbound requests")):
            self.hub("review", 409, {"url": "https://github.com/test/content"}, admin)
            abandoned = self.hub("review", 200, self.content, ops)
            review = self.hub("review", 200, self.content, admin)
            confirm = self.confirmation(review)
            self.hub("install", 403, confirm, reader)
            self.hub("install", 400, confirm, ops)
            result = self.hub("install", 200, confirm, admin)
            identity = result["plugins"][0]["id"]
            self.assertTrue(self.hub("pages", session=reader)["plugins"])
            self.hub("audience", 200, {"id": identity, "confirm": True, "audience": ["reader"]}, admin)
            self.req("DELETE", "/api/users/reader", 200, credentials=admin)
            self.hub("pages", 401, session=reader)
            self.req("POST", "/api/users", 201, {"username": "reader", "role": "leitor", "password": self.passwd}, admin)
            self.assertEqual(self.hub("pages", session=self.login("reader"))["plugins"], [])
            self.req("DELETE", "/api/users/ops", 200, credentials=admin)
            self.req("POST", "/api/users", 201, {"username": "ops", "role": "admin", "password": self.passwd}, admin)
            lost = self.hub("install", 400, self.confirmation(abandoned), self.login("ops"))
            self.assertIn("expirada", lost["error"])
            self.assertEqual(base64.b64decode(self.hub("export", 200, {"id": identity}, admin)["bundle"]), self.bundle)
            self.hub("disable", 200, {"id": identity, "confirm": True}, admin)
            self.assertFalse(self.hub("pages", session=admin)["plugins"])
            self.hub("enable", 200, {"id": identity, "confirm": True}, admin)
            self.assertTrue(self.hub("pages", session=admin)["plugins"])
        backup = self.root / "core.zip"
        server.backup_data(self.data, backup)
        restored = self.root / "restored"
        server.restore_data(restored, backup)
        with closing(server.connect(restored)) as con:
            self.assertEqual(ruby_hub.handle(restored, con, "admin", "snapshot", {})["plugins"][0]["id"], identity)
            self.assertEqual(ruby_hub.handle(restored, con, "reader", "pages", {})["plugins"], [])
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
