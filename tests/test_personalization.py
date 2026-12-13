"""Authenticated per-account launcher settings and scheduled host inventory."""
import secrets
import base64
import contextlib
import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from survival import ruby_discovery as discovery
from survival import ruby_media
import server
from test_management import ApiClient

MEDIA = "/api/v1/media"
APPS = "/api/v1/apps"
PASSWORD = secrets.token_urlsafe(20)
ROOT = Path(__file__).resolve().parents[1]


def example_image():
    return base64.b64encode((ROOT / "static/ruby-icons/globe.webp").read_bytes()).decode()


class PersonalizationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        server.ensure_db(self.data)
        server.add_user(self.data, "operador", PASSWORD, "admin")
        server.add_user(self.data, "familia", PASSWORD)
        self.http = server.SurvivalHTTPServer(("127.0.0.1", 0), self.data)
        self.addCleanup(self.http.server_close)
        thread = threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.http.shutdown)
        self.origin = f"http://127.0.0.1:{self.http.server_port}"
        self.admin, self.reader = ApiClient(self.origin), ApiClient(self.origin)
        self.assertEqual(self.admin.login("operador", PASSWORD), 200)
        self.assertEqual(self.reader.login("familia", PASSWORD), 200)
        result = self.admin.request(APPS + "/save", "POST", {"name": "Mídia", "icon": "terminal",
                                                        "url": "http://midia.example.invalid/"})[1]
        self.app = result["id"]
        self.choice = {"id": self.app, "name": "Cine", "icon": "globe"}

    def test_alias_catalog_and_scopes(self):
        post = MEDIA + "/shortcut"
        self.assertEqual(ApiClient(self.origin).request(MEDIA)[0], 401)
        self.assertEqual(self.reader.request(post, "POST", self.choice, csrf=False)[0], 403)
        for wrong in ({"icon": "../files"}, {"name": "x" * 81}, {"name": "a\nb"}, {"id": None}, {"url": "x"}):
            self.assertEqual(self.reader.request(post, "POST", self.choice | wrong)[0], 400)
        for denied in ("legacy-9090", "legacy-8453", "0" * 32):
            self.assertEqual(self.reader.request(post, "POST", self.choice | {"id": denied})[0], 404)
        with patch.object(ruby_media, "_pillow", return_value=None):
            for key in (self.app, "legacy-8445", "core-library"):
                status, snapshot = self.reader.request(post, "POST", self.choice | {"id": key})
                self.assertEqual(status, 200)
                self.assertFalse(snapshot["available"])
                self.assertEqual(snapshot["presets"][key], "globe")
                self.assertEqual(snapshot["names"][key], "Cine")
        self.assertEqual(self.admin.request(MEDIA)[1]["names"], {})
        self.assertEqual(self.admin.request(APPS)[1]["apps"][0]["name"], "Mídia")
        self.reader.request(post, "POST", self.choice | {"name": "", "icon": ""})
        self.assertNotIn(self.app, self.reader.request(MEDIA)[1]["names"])
        with contextlib.closing(server.connect(self.data)) as con, con:
            con.execute("DELETE FROM users WHERE username='familia'")
            self.assertEqual(con.execute("SELECT COUNT(*) FROM ruby_user_alias").fetchone()[0], 0)

    @unittest.skipUnless(ruby_media._pillow(), "Install survival/requirements-visual.txt for image tests")
    def test_image_privacy_revocation_and_removal(self):
        post = MEDIA + "/shortcut"
        status, snapshot = self.reader.request(post, "POST", self.choice | {"icon": "upload", "bundle": example_image()})
        self.assertEqual(status, 200)
        url = MEDIA + "/image/" + self.app + "/" + snapshot["icons"][self.app]
        self.assertEqual(ApiClient(self.origin).request(url)[0], 401)
        self.assertEqual(self.admin.request(url)[0], 404)
        with self.reader.opener.open(self.origin + url, timeout=3) as response:
            self.assertEqual(response.headers.get("Cache-Control"), "no-store")
            self.assertEqual(response.headers.get_content_type(), "image/webp")
            self.assertEqual(response.read(4), b"RIFF")
        self.reader.request(post, "POST", self.choice | {"icon": "keep", "name": "Cinema"})
        self.assertEqual(self.reader.request(MEDIA)[1]["icons"], snapshot["icons"])
        self.admin.request(APPS + "/save", "POST", {"id": self.app, "users": [], "restricted": True})
        self.assertEqual(self.reader.request(url)[0], 404)
        self.assertEqual(self.reader.request(MEDIA)[1]["names"], {})
        self.assertEqual(self.reader.request(post, "POST", self.choice)[0], 404)
        self.assertEqual(self.admin.request(APPS + "/remove", "POST", {"id": self.app})[0], 200)
        with contextlib.closing(server.connect(self.data)) as con:
            for table in ("ruby_user_art", "ruby_user_alias"):
                self.assertEqual(con.execute("SELECT count(*) FROM " + table).fetchone()[0], 0)

    @unittest.skipUnless(ruby_media._pillow(), "Install survival/requirements-visual.txt for image tests")
    def test_wallpaper_is_private_and_removed_atomically(self):
        path = "/api/v1/appearance"
        prefs = self.reader.request(path)[1]
        self.assertEqual(self.reader.request(path + "/save", "POST", prefs | {"wallpaper": "personal"})[0], 400)
        for key in ("pine", "nocturne", "dunes"):
            self.assertEqual(self.reader.request(path + "/save", "POST", prefs | {"wallpaper": key})[0], 200)
        too_large = {"bundle": "A" * ruby_media.MAX_JSON}
        self.assertEqual(self.reader.request(MEDIA + "/wallpaper_set", "POST", too_large)[0], 413)
        for bad in ("!", "", base64.b64encode(b"<svg/>").decode(), "A" * 2800000):
            self.assertEqual(self.reader.request(MEDIA + "/wallpaper_set", "POST", {"bundle": bad})[0], 400)
        status, snap = self.reader.request(MEDIA + "/wallpaper_set", "POST", {"bundle": example_image()})
        self.assertEqual(status, 200)
        image = MEDIA + "/image/wallpaper/" + snap["wallpaper"]
        self.assertEqual(self.reader.request(path)[1]["wallpaper"], "personal")
        self.assertEqual(self.admin.request(image)[0], 404)
        self.assertIsNone(self.admin.request(MEDIA)[1]["wallpaper"])
        self.assertEqual(self.reader.request(MEDIA + "/wallpaper_clear", "POST", {})[0], 200)
        self.assertEqual(self.reader.request(image)[0], 404)
        self.assertEqual(self.reader.request(path)[1]["wallpaper"], "plain")

    def test_schedule_runs_only_when_due_and_preserves_approved_shortcuts(self):
        def route(port):
            config = "server { listen " + str(port) + "; server_name media.example.invalid; location / { root /srv; } }"
            return discovery.parse_nginx(config, "survival-media.conf"), []

        with contextlib.closing(server.connect(self.data)) as con, con, \
                patch.object(discovery, "collect", side_effect=[route(8100), route(8200), OSError()]) as collect, \
                patch.object(discovery, "interface_addresses", return_value=["192.0.2.9"]):
            # Drive the worker without a sleep or network operation.
            discovery.handle(self.data, con, "operador", True, "policy", {"enabled": True, "interval_seconds": 300})
            self.assertEqual(self.http.discovery.tick(con), 300)
            first = discovery.handle(self.data, con, "operador", True, "snapshot", {})["proposals"][0]
            saved = discovery.handle(self.data, con, "operador", True, "save",
                                     {"service_id": first["service_id"], "name": "Meu cinema"})
            self.assertGreater(self.http.discovery.tick(con), 0)
            collect.assert_called_once()
            con.execute("UPDATE ruby_discovery_policy SET last_attempt=0")
            self.assertEqual(self.http.discovery.tick(con), 300)
            changed = discovery.handle(self.data, con, "operador", True, "snapshot", {})
            self.assertEqual(changed["proposals"][0]["url"], "http://media.example.invalid:8200/")
            original = next(app for app in changed["apps"] if app["id"] == saved["id"])
            self.assertEqual(original["name"], "Meu cinema")
            self.assertEqual(original["url"], "http://media.example.invalid:8100/")
            con.commit()
            con.execute("UPDATE ruby_discovery_policy SET last_attempt=0")
            self.http.discovery.tick(con)
            self.assertTrue(discovery.policy(con)["failed"])
            self.assertEqual(discovery.handle(self.data, con, "operador", True, "snapshot", {})["inventory"],
                             changed["inventory"])

    def test_schedule_permissions_pause_resume_and_no_client_target(self):
        route = APPS + "/policy"
        settings = {"enabled": True, "interval_seconds": 120}
        self.assertFalse(self.admin.request(APPS)[1]["policy"]["enabled"])
        self.assertEqual(self.reader.request(route, "POST", settings)[0], 403)
        self.assertEqual(self.admin.request(route, "POST", settings, csrf=False)[0], 403)
        for bad in ({"interval_seconds": 1}, {"enabled": "true"}, {"host": "ignored.example.invalid"}):
            self.assertEqual(self.admin.request(route, "POST", settings | bad)[0], 400)
        apply = {"profile": "standby", "revision": 0, "confirm": True}
        self.assertEqual(self.admin.request("/api/v1/profiles/apply", "POST", apply)[0], 200)
        listener = discovery.parse_sockets("tcp LISTEN 0 4 0.0.0.0:7555 *:*")
        with patch.object(discovery, "collect", return_value=(listener, [])) as collect, \
                patch.object(discovery, "interface_addresses", return_value=["192.0.2.10"]):
            result = self.admin.request(route, "POST", settings)[1]
            self.assertTrue(result["policy"]["paused"])
            collect.assert_not_called()
            self.admin.request("/api/v1/profiles/undo", "POST", {"revision": 1, "confirm": True})
            for _ in range(60):
                time.sleep(0.05)
                with contextlib.closing(server.connect(self.data)) as con:
                    if discovery.policy(con)["next_due"]:
                        break
            collect.assert_called_once_with("127.0.0.1")
            snap = self.admin.request(APPS)[1]
            self.assertEqual(snap["addresses"], ["192.0.2.10"])
            self.assertEqual(snap["inventory"][0]["endpoints"][0]["port"], 7555)
            self.assertEqual(snap["proposals"][0]["url"], "")
            self.assertGreater(snap["policy"]["next_due"], time.time())
            reader = self.reader.request(APPS)[1]
            self.assertNotIn("addresses", reader)
            self.assertNotIn("policy", reader)
            self.assertEqual(reader["inventory"], [])
            self.admin.request(route, "POST", settings | {"enabled": False})
            with contextlib.closing(server.connect(self.data)) as con:
                self.assertIsNone(self.http.discovery.tick(con))
            self.assertEqual(collect.call_count, 1)


class ImageAndInventoryTests(unittest.TestCase):
    @unittest.skipUnless(ruby_media._pillow(), "Install survival/requirements-visual.txt for image tests")
    def test_normalization_metadata_animation_and_limits(self):
        from PIL import Image, PngImagePlugin
        test = Image.new("RGB", (30, 20), "teal")
        png = io.BytesIO()
        tags = PngImagePlugin.PngInfo()
        tags.add_text("Comment", "private-test")
        test.save(png, format="PNG", pnginfo=tags)
        cleaned = ruby_media.prepare_image(base64.b64encode(png.getvalue()).decode(), "icon")
        self.assertNotIn(b"private-test", cleaned)
        with Image.open(io.BytesIO(cleaned)) as normalized:
            self.assertEqual(normalized.size, (224, 224))
        portrait = io.BytesIO()
        Image.new("RGB", (500, 2000)).save(portrait, "JPEG")
        wallpaper = ruby_media.prepare_image(base64.b64encode(portrait.getvalue()).decode(), "wallpaper")
        with Image.open(io.BytesIO(wallpaper)) as normalized:
            self.assertEqual(normalized.size, (400, 1600))
        for size in ((6001, 1), (30, 20)):
            raw = io.BytesIO()
            image = Image.new("RGB", size)
            image.save(raw, "PNG", save_all=size == (30, 20), append_images=[test])
            with self.assertRaises(ValueError):
                ruby_media.prepare_image(base64.b64encode(raw.getvalue()).decode(), "icon")

    def test_container_addresses_are_informational_and_published_atomically(self):
        payload = {"Names": ["/video"], "State": "running", "NetworkSettings": {"Networks": {
            "privada": {"IPAddress": "192.0.2.18", "GlobalIPv6Address": "2001:db8::9",
                        "MacAddress": "private-mac"},
            "invalid": {"IPAddress": "malformed"},
        }}}
        row = discovery.parse_engine([payload])[0]
        self.assertEqual(row["container_ips"], ["192.0.2.18", "2001:db8::9"])
        self.assertEqual(row["url"], "")
        self.assertNotIn("private-mac", json.dumps(row))
        self.assertEqual(discovery.parse_engine([payload | {"State": "exited"}])[0]["container_ips"], [])
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "discovery.json"
            with patch.object(discovery, "SCHEDULED_FILE", str(dest)):
                discovery.publish_snapshot({"inventory": [row]})
                self.assertEqual(json.loads(dest.read_text("utf-8"))["inventory"], [row])
                discovery.publish_snapshot({"inventory": []})
                self.assertEqual(json.loads(dest.read_text("utf-8"))["inventory"], [])
                self.assertEqual(list(dest.parent.iterdir()), [dest])

    def test_windows_local_listeners_and_fallback(self):
        listeners = 'tcp LISTEN 0 0 [0.0.0.0]:8080 *:* users:(("media"))\nudp UNCONN 0 0 [::1]:8070 *:*'
        with patch.object(discovery.sys, "platform", "win32"), \
                patch.object(discovery, "_windows_listeners", return_value=listeners):
            apps, sources = discovery.collect("localhost")
            self.assertEqual(sources[-1]["status"], "available")
            self.assertEqual(apps[0]["name"], "media")
            self.assertEqual(apps[1]["endpoints"][0]["scope"], "loopback")
            self.assertFalse(any(app["url"] for app in apps))
            self.assertEqual(discovery.interface_addresses(
                lambda: ["127.0.0.1", "0.0.0.0", "192.0.2.5", "192.0.2.5", "invalid"]), ["192.0.2.5"])

    def test_linux_local_addresses(self):
        raw = '[{"addr_info":[{"local":"192.0.2.4","scope":"global"},{"local":"127.0.0.1","scope":"host"}]}]'
        with patch.object(discovery.sys, "platform", "linux"), patch.object(discovery, "_command", return_value=raw):
            self.assertEqual(discovery.interface_addresses(lambda: []), ["192.0.2.4"])
