import base64
import copy
from contextlib import closing
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import unittest
from unittest import mock
import zipfile

from survival import ruby_hub as hub
from sdk import plugin


class HubTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.data = Path(self.temp.name)
        self.con = sqlite3.connect(self.data / "test.sqlite3")
        self.addCleanup(self.con.close)
        self.con.row_factory = sqlite3.Row
        self.con.execute("CREATE TABLE users(username TEXT PRIMARY KEY, role TEXT, salt TEXT)")
        self.con.executemany("INSERT INTO users(username,role,salt) VALUES(?,?,hex(randomblob(16)))",
                             [("admin", "admin"), ("operator", "admin"), ("reader", "leitor"), ("family", "leitor")])
        hub.init_db(self.con)
        self.con.commit()
        self.example = Path(__file__).resolve().parents[1] / "sdk" / "example"
        self.files, self.bundle = plugin.build(self.example)
        self.m = json.loads(self.files[hub.MANIFEST])

    def action(self, action, body=None, user="admin"):
        with self.con:
            return hub.handle(self.data, self.con, user, action, body or {})

    def review(self, raw=None, user="admin"):
        return self.action("review", {"bundle": base64.b64encode(raw or self.bundle).decode("ascii")}, user)

    def confirm(self, review, user="admin", **updates):
        body = {"ticket": review["ticket"], "sha256": review["plugin"]["sha256"],
                "permissions": review["plugin"]["permissions"], "confirm": True}
        return self.action("install", body | updates, user)

    def changed(self, **updates):
        files = copy.copy(self.files)
        files[hub.MANIFEST] = json.dumps(self.m | updates).encode()
        return hub.pack(files)

    def test_install_export_disable_enable_remove_without_network(self):
        with mock.patch.object(hub.http.client, "HTTPSConnection", side_effect=AssertionError("network")):
            review = self.review()
            self.assertTrue(review["compatible"], review["issues"])
            result = self.confirm(review)
            self.assertEqual(review["plugin"]["id"], result["plugins"][0]["id"])
            ID = review["plugin"]["id"]
            self.assertIn("Checklist", self.action("pages", user="reader")["plugins"][0]["page"]["title"])
            self.assertEqual(base64.b64decode(self.action("export", {"id": ID})["bundle"]), self.bundle)
            self.action("disable", {"id": ID, "confirm": True})
            self.assertFalse(self.action("pages", user="reader")["plugins"])
            self.action("enable", {"id": ID, "confirm": True})
            self.assertEqual(len(self.action("pages", user="reader")["plugins"]), 1)
            self.assertEqual(self.action("remove", {"id": ID, "confirm": True})["plugins"], [])
            self.assertEqual([e["action"] for e in self.action("snapshot")["events"]],
                             ["remove", "enable", "disable", "install"])

    def test_acl(self):
        with self.assertRaisesRegex(ValueError, "administradores"):
            self.review(user="reader")
        review = self.review()
        with self.assertRaisesRegex(ValueError, "expirada|autorizada"):
            self.confirm(review, user="operator")
        with self.assertRaisesRegex(ValueError, "diverge"):
            self.confirm(review, permissions=["host.read"])
        self.confirm(review)
        with self.assertRaisesRegex(ValueError, "expirada"):
            self.confirm(review)
        body = {"id": self.m["id"], "confirm": True}
        self.action("audience", body | {"audience": "admin"})
        self.assertFalse(self.action("pages", user="reader")["plugins"])
        self.assertTrue(self.action("pages")["plugins"])
        self.action("audience", body | {"audience": ["reader"]})
        self.assertFalse(self.action("pages", user="family")["plugins"])
        self.assertTrue(self.action("pages", user="reader")["plugins"])

    def test_reused_account_cannot_reuse_review_or_member_grant(self):
        old_review = self.review(user="operator")
        self.confirm(self.review())
        self.action("audience", {"id": self.m["id"], "confirm": True, "audience": ["reader"]})
        self.assertTrue(self.action("pages", user="reader")["plugins"])
        with self.con:
            for username, role in (("reader", "leitor"), ("operator", "admin")):
                self.con.execute("DELETE FROM users WHERE username=?", (username,))
                self.con.execute("INSERT INTO users VALUES(?,?,hex(randomblob(16)))", (username, role))
        self.assertFalse(self.action("pages", user="reader")["plugins"])
        self.assertEqual(self.action("snapshot")["plugins"][0]["audience"], [])
        with self.assertRaisesRegex(ValueError, "expirada"):
            self.confirm(old_review, user="operator")

    def test_update_rollback_and_stale_review(self):
        stale = self.review()
        self.confirm(self.review())
        with self.assertRaisesRegex(ValueError, "alterado"):
            self.confirm(stale)
        self.assertFalse(self.review(self.changed(author="Otro autor"))["compatible"])
        self.assertTrue(self.confirm(self.review(self.changed(version="2.0.0")))["plugins"][0]["rollback"])
        before = self.action("snapshot")
        with mock.patch.object(hub, "_signer", side_effect=ValueError("failure")):
            with self.assertRaisesRegex(ValueError, "failure"):
                self.action("rollback", {"id": self.m["id"], "confirm": True})
        self.assertEqual(self.action("snapshot"), before)
        result = self.action("rollback", {"id": self.m["id"], "confirm": True})
        self.assertEqual(result["plugins"][0]["version"], "1.0.0")
        self.assertFalse(result["plugins"][0]["rollback"])

    def test_cross_connection_rejects_one_stale_install(self):
        reviews = [self.review(), self.review()]
        with closing(sqlite3.connect(self.data / "test.sqlite3")) as other, other:
            other.row_factory = sqlite3.Row
            with self.assertRaisesRegex(ValueError, "alterado"):
                self.confirm(reviews[0])
                reviewed = reviews[1]
                hub.handle(self.data, other, "admin", "install", {
                    "ticket": reviewed["ticket"], "sha256": reviewed["plugin"]["sha256"],
                    "permissions": reviewed["plugin"]["permissions"], "confirm": True,
                })
        self.assertEqual(len(self.action("snapshot")["plugins"]), 1)

    def test_incompatible(self):
        answer = self.review(self.changed(min_core_version="99.0.0"))
        self.assertFalse(answer["compatible"])
        self.assertIsNone(answer["ticket"])
        for patch in ({"schema_version": True}, {"permissions": ["docker.socket"]},
                      {"type": "container"}, {"script": "run.sh"}, {"architectures": [{}]},
                      {"entrypoint": "<script>"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.review(self.changed(**patch))

    def test_zip_declared_files_and_paths(self):
        for bad in ("../page.json", "C:/page.json", "folder/page.json", "task.py", "page.html"):
            with io.BytesIO() as buffer:
                with zipfile.ZipFile(buffer, "w") as archive:
                    for name, data in self.files.items():
                        archive.writestr(name, data)
                    archive.writestr(bad, "untrusted extra")
                with self.subTest(path=bad), self.assertRaises(ValueError):
                    self.review(buffer.getvalue())
        with io.BytesIO() as buffer:
            with zipfile.ZipFile(buffer, "w") as archive:
                archive.writestr(hub.MANIFEST, self.files[hub.MANIFEST])
                entry = zipfile.ZipInfo("page.json")
                entry.create_system = 3
                entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(entry, "server.sqlite3")
            with self.assertRaises(ValueError):
                self.review(buffer.getvalue())
        with io.BytesIO() as buffer:
            with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(hub.MANIFEST, self.files[hub.MANIFEST])
                archive.writestr("page.json", "A" * 50_000)
            with self.assertRaises(ValueError):
                self.review(buffer.getvalue())

    def test_zip_malformed_and_content_hash(self):
        with self.assertRaisesRegex(ValueError, "integridade"):
            self.review(hub.pack(self.files | {"page.json": b"{}"}))
        for raw in (b"not a zip", self.bundle[:-8], b"A" * (hub.MAX_BUNDLE + 1)):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                self.review(raw)

    def test_json_and_declarative_page_validation(self):
        raw = self.files[hub.MANIFEST].rstrip().removesuffix(b"}") + b', "schema_version": 1}'
        with self.assertRaises(ValueError):
            self.review(hub.pack(self.files | {hub.MANIFEST: raw}))
        page = json.dumps({"title": "x", "sections": [{"heading": "y", "text": "z", "html": "<b>"}]}).encode()
        manifest = self.m | {"artifacts": {"page.json": hashlib.sha256(page).hexdigest()}}
        with self.assertRaisesRegex(ValueError, "Seção inválida"):
            self.review(hub.pack({"page.json": page, hub.MANIFEST: json.dumps(manifest).encode()}))

    def test_github_release_pinned_before_fetch_and_install(self):
        version = "a" * 40
        tag = "b" * 40
        ref = b'{"tag_name":"v1.0.0"}'
        obj = lambda t, sha: json.dumps({"object": {"type": t, "sha": sha}}).encode()
        calls = []

        def fetch(host, path, limit, **kwargs):
            calls.append((host, path))
            if host == "api.github.com":
                return {"/repos/test/content/releases/latest": ref,
                        "/repos/test/content/git/ref/tags/v1.0.0": obj("tag", tag),
                        f"/repos/test/content/git/tags/{tag}": obj("commit", version)}[path]
            self.assertEqual(host, "raw.githubusercontent.com")
            self.assertTrue(path.startswith(f"/test/content/{version}/"))
            return self.files[path.split("/")[-1]]

        with mock.patch.object(hub, "_fetch", side_effect=fetch):
            review = self.action("review", {"url": "https://github.com/test/content"})
        self.assertEqual(len(calls), 5)
        self.assertTrue(review["compatible"])
        self.assertTrue(review["plugin"]["source"].endswith(version))
        with mock.patch.object(hub, "_fetch", side_effect=AssertionError("redownload")):
            self.confirm(review)

    def test_remote_host_limit_and_no_redirect(self):
        with mock.patch.object(hub, "_fetch", side_effect=AssertionError("network")):
            for url in ("http://github.com/t/x", "https://github.com.evil.test/t/x",
                        "https://github.com@localhost/t/x", "https://github.com:443/t/x",
                        "file://localhost/C:/foo", "https://github.com/t/a/../x",
                        "https://github.com/t/x/tree/main", "https://github.com/t/x?path=../"):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    self.action("review", {"url": url})
        redirect = mock.Mock(status=302)
        with mock.patch.object(hub.http.client, "HTTPSConnection") as connection:
            connection.return_value.getresponse.return_value = redirect
            with self.assertRaisesRegex(ValueError, "302"):
                hub._fetch("api.github.com", "/repos/test/plugin/commits/HEAD", 42)
            connection.assert_called_once_with("api.github.com", timeout=5)
            connection.return_value.request.assert_called_once()

    @unittest.skipUnless(shutil.which("openssl"), "OpenSSL não está no PATH")
    def test_ed25519_signed_bundle_and_local_trust(self):
        folder = self.data / "trust"
        folder.mkdir()
        key = self.data / "private.pem"
        openssl = shutil.which("openssl")
        subprocess.run([openssl, "genpkey", "-algorithm", "ED25519", "-out", key], check=True)
        subprocess.run([openssl, "pkey", "-in", key, "-pubout", "-out", folder / "developer.pem"], check=True)
        files, bundle = plugin.build(self.example, "developer", key)
        with mock.patch.dict(os.environ, {"SURVIVAL_HUB_TRUST_DIR": str(folder)}):
            review = self.review(bundle)
            self.assertTrue(review["verified"])
            self.assertTrue(self.confirm(review)["plugins"][0]["verified"])
            sig = files["signature.ed25519"]
            with self.assertRaisesRegex(ValueError, "Assinatura"):
                self.review(hub.pack(files | {"signature.ed25519": bytes([sig[0] ^ 0x80]) + sig[1:]}))
            (folder / "developer.pem").unlink()
            with self.assertRaisesRegex(ValueError, "ausente"):
                self.review(bundle)


if __name__ == "__main__":
    unittest.main()
