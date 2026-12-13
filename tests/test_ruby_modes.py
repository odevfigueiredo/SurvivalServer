import secrets
import contextlib
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from survival import ruby_modes
import server
from test_management import ApiClient as Client

PASSWORD = secrets.token_urlsafe(20)


class RubyModesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.data = Path(temporary.name) / "data"
        server.ensure_db(self.data)
        server.add_user(self.data, "operador", PASSWORD, "admin")
        server.add_user(self.data, "familia", PASSWORD)
        self.http = server.SurvivalHTTPServer(("127.0.0.1", 0), self.data)
        thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        thread.start()

        def stop():
            self.http.shutdown()
            thread.join()
            self.http.server_close()
        self.addCleanup(stop)
        self.origin = "http://127.0.0.1:" + str(self.http.server_port)
        self.admin = Client(self.origin)
        self.reader = Client(self.origin)
        self.assertEqual(self.admin.login("operador", PASSWORD), 200)
        self.assertEqual(self.reader.login("familia", PASSWORD), 200)

    def test_roles_and_mode_enforcement_on_normal_routes(self):
        self.assertEqual(Client(self.origin).request("/api/v1/dashboard")[0], 401)
        request = {"profile": "standby", "revision": 0, "confirm": True}
        self.assertEqual(self.reader.request("/api/v1/profiles/apply", "POST", request)[0], 403)
        self.assertEqual(self.admin.request("/api/v1/profiles/apply", "POST", request, csrf=False)[0], 403)
        code, state = self.admin.request("/api/v1/profiles/apply", "POST", request)
        self.assertEqual(code, 200)
        self.assertEqual(state["active"], "standby")
        self.assertEqual(self.admin.request("/api/verify", "POST", {})[0], 409)
        self.assertEqual(self.admin.request("/api/v1/apps/scan", "POST", {})[0], 409)
        self.assertEqual(self.admin.request("/api/v1/backup/create", "POST", {})[0], 400)
        self.assertEqual(self.reader.request("/api/v1/dashboard")[1]["metrics"], {})
        self.assertEqual(self.admin.request("/api/v1/profiles/undo", "POST", {"revision":1,"confirm":True})[1]["active"], "balanced")
        self.assertEqual(self.admin.request("/api/verify", "POST", {})[0], 200)
        audit = self.admin.request("/api/v1/activity")[1]["events"]
        self.assertIn("ruby_profile_undo", {row["action"] for row in audit})
        self.assertEqual(self.reader.request("/api/v1/diagnostics")[0], 403)
        status, diagnostic = self.admin.request("/api/v1/diagnostics")
        self.assertEqual(status, 200)
        self.assertTrue(diagnostic["integrity"])
        self.assertNotIn("operador", json.dumps(diagnostic))
        self.assertNotIn(str(self.data), json.dumps(diagnostic))
        self.assertIn("attachment", self.admin.last_headers["Content-Disposition"])

    def test_revision_prevents_lost_updates_from_two_admins(self):
        other = Client(self.origin)
        other.login("operador", PASSWORD)
        barrier = threading.Barrier(2)
        results = []

        def request(client, mode):
            barrier.wait(timeout=5)
            results.append(client.request("/api/v1/profiles/apply", "POST",
                                          {"profile":mode,"revision":0,"confirm":True})[0])
        workers = [threading.Thread(target=request,args=(client,mode)) for client,mode in
                   ((self.admin,"standby"),(other,"privacy"))]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(10)
        self.assertEqual(sorted(results), [200,400])
        self.assertEqual(self.admin.request("/api/v1/profiles")[1]["revision"], 1)

    def test_preferences_are_per_account_and_deleted_on_reuse(self):
        prefs = self.reader.request("/api/v1/appearance")[1]
        prefs["theme"] = "forest"
        self.assertEqual(self.reader.request("/api/v1/appearance/save", "POST", prefs)[0], 200)
        self.assertEqual(self.admin.request("/api/v1/appearance")[1]["theme"], "ruby")
        invalid = {**prefs,"widgets":["disk_io","disk_io"]}
        self.assertEqual(self.reader.request("/api/v1/appearance/save", "POST", invalid)[0], 400)
        self.assertEqual(self.reader.request("/api/v1/appearance")[1]["theme"], "forest")
        self.assertEqual(self.admin.request("/api/users/familia","DELETE")[0], 200)
        server.add_user(self.data, "familia", PASSWORD)
        self.reader.login("familia", PASSWORD)
        self.assertEqual(self.reader.request("/api/v1/appearance")[1]["theme"], "ruby")

    def test_cache_and_host_metrics_are_admin_only(self):
        path = self.data.parent / "fixture.json"
        path.write_text(json.dumps({"timestamp":int(time.time()),"temperature":42,
            "disk":{"free":1000},"network":{"ip":"192.0.2.42"},"download_names":["private.zip"]}),
            encoding="utf-8")
        with patch.dict("os.environ", {"SURVIVAL_RUBY_STATUS": str(path)}):
            result = self.admin.request("/api/v1/dashboard")[1]
            self.assertEqual(result["metrics"]["temperature"], 42)
            self.assertNotIn("network", result["metrics"])
            self.assertNotIn("download_names", result["metrics"])
            self.assertEqual(self.reader.request("/api/v1/dashboard")[1]["metrics"], {})
        path.write_bytes(b"x" * (512 * 1024 + 1))
        self.assertEqual(ruby_modes._cached(path), {})

    def test_migration_preserves_existing_database(self):
        old = self.data.parent / "legacy"
        old.mkdir()
        with contextlib.closing(sqlite3.connect(old / "server.sqlite3")) as con, con:
            con.executescript(server.SCHEMA)
            con.execute("INSERT INTO portal_settings VALUES (1, 5, ?)", (
                json.dumps({"name":"Preservado","upload_limit_mb":64}),))
        server.ensure_db(old)
        server.ensure_db(old)
        with contextlib.closing(server.connect(old)) as con:
            self.assertEqual(server.portal_settings(con, 512)[0]["name"], "Preservado")
            self.assertEqual(ruby_modes.current(con)["name"], "Equilibrado")


if __name__ == "__main__":
    unittest.main()
