from __future__ import annotations

import secrets
import base64
import contextlib
import datetime as dt
import hashlib
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from survival import ruby_backup as backup
import server


class TestBackupRuby5(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        temp = self.stack.enter_context(tempfile.TemporaryDirectory(prefix="ruby5-backup-test-"))
        self.base = Path(temp).resolve()
        self.data = self.base / "server"
        self.vault = self.base / "cofre autorizado"
        self.vault.mkdir(mode=0o700)
        server.ensure_db(self.data)
        server.add_user(self.data, "admin", secrets.token_urlsafe(20), "admin")
        server.add_user(self.data, "outro-admin", secrets.token_urlsafe(20), "admin")
        server.add_user(self.data, "leitor", secrets.token_urlsafe(20), "leitor")
        self.con = self.stack.enter_context(contextlib.closing(server.connect(self.data)))
        env = {name: value for name, value in os.environ.items() if not name.startswith("SURVIVAL_GUARDIAN_")}
        env.pop("SURVIVAL_RUBY_RESTIC_STATUS", None)
        env.pop("SURVIVAL_CORE_BACKUP_VAULT", None)
        self.stack.enter_context(patch.dict(os.environ, env, clear=True))

    def call(self, action, data=None, user="admin"):
        return backup.handle(self.data, self.con, user, action, data or {})

    def test_inactive_read_only_snapshot_and_acl(self):
        snapshot = self.call("snapshot")
        self.assertFalse(snapshot["configured"])
        self.assertFalse(snapshot["policy"]["enabled"])
        self.assertFalse((self.data / "ruby-backups.sqlite3").exists())
        with self.assertRaisesRegex(ValueError, "administra"):
            self.call("snapshot", user="leitor")

    def test_policy_requires_host_opt_in_and_owner(self):
        policy = {"encrypted": False, "enabled": True, "hour": 3, "confirm": True}
        with self.assertRaisesRegex(ValueError, "host"):
            self.call("policy", policy)
        self.assertEqual(self.call("snapshot")["history"][0]["status"], "fail")
        with patch.dict(os.environ, {name: "configurado" for name in backup._CONFIG}):
            self.assertTrue(self.call("policy", policy)["enabled"])
        self.assertEqual(self.call("snapshot")["policy"], {"enabled": True, "hour": 3, "encrypted": False})
        self.assertIsNone(backup.run_due(self.data, self.con, dt.datetime(2026, 12, 11, 4, tzinfo=dt.timezone.utc)))
        with self.con:
            self.con.execute("UPDATE users SET role='leitor' WHERE username='admin'")
        with self.assertRaisesRegex(ValueError, "administra"):
            backup.run_due(self.data, self.con, dt.datetime(2026, 12, 11, 3, tzinfo=dt.timezone.utc))

    def test_cli_rejects_wrong_digest_before_execution(self):
        script = self.base / "golden.py"
        script.write_text("raise AssertionError('NO')", encoding="utf-8")
        with patch.dict(os.environ, {backup._CONFIG[0]: str(script), backup._CONFIG[1]: "0" * 64}):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                backup._script(self.data, self.vault)

    def test_operations_are_exclusive(self):
        self.call("policy", {"enabled": False, "hour": 3, "encrypted": True})
        with contextlib.closing(backup._state(self.data, write=True)):
            with self.assertRaisesRegex(ValueError, "operação de backup está em andamento"):
                self.call("policy", {"enabled": False, "hour": 2, "encrypted": True})

    def test_restic_status_cached_and_sanitized(self):
        path = self.base / "backup.json"
        path.write_text('{"state":"ok","timestamp":123,"secret":"not exposed"}', encoding="utf-8")
        with patch.dict(os.environ, {"SURVIVAL_RUBY_RESTIC_STATUS": str(path)}):
            self.assertEqual(self.call("snapshot")["restic"], {"state": "ok", "timestamp": 123})

    @unittest.skipIf(getattr(os, "geteuid", lambda: 1)() == 0, "Vault intentionally rejects root")
    def test_arca_versioning_acl_and_corruption(self):
        content = b"ARCAOF01" + (600_000).to_bytes(4, "big") + b"x" * 80
        if os.environ.get("SURVIVAL_TEST_ARCA_FILE"):
            content = Path(os.environ["SURVIVAL_TEST_ARCA_FILE"]).read_bytes()
        packet = {"bundle": base64.b64encode(content).decode("ascii")}
        with patch.dict(os.environ, {"SURVIVAL_GUARDIAN_VAULT": str(self.vault)}):
            with self.assertRaisesRegex(ValueError, "Cabeçalho"):
                self.call("arca_import", {"bundle": "aGVsbG8="})
            result = self.call("arca_import", packet)
            self.assertEqual(self.call("arca_import", packet)["id"], result["id"])
            self.assertEqual(self.call("arca_export", {"id": result["id"]})["bundle"], packet["bundle"])
            self.assertEqual(self.call("snapshot", user="outro-admin")["arca"], [])
            with self.assertRaisesRegex(ValueError, "indisponível"):
                self.call("arca_export", {"id": result["id"]}, user="outro-admin")
            key = backup._identity(self.con, "admin")
            (self.vault / "arca" / key / (result["id"] + ".arca")).write_bytes(content[:-1] + b"!")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                self.call("arca_export", {"id": result["id"]})
            with self.con:
                self.con.execute("DELETE FROM users WHERE username='admin'")
            server.add_user(self.data, "admin", secrets.token_urlsafe(20), "admin")
            self.assertEqual(self.call("snapshot")["arca"], [])
            with self.assertRaisesRegex(ValueError, "indisponível"):
                self.call("arca_export", {"id": result["id"]})

    @unittest.skipIf(getattr(os, "geteuid", lambda: 1)() == 0, "Vault intentionally rejects root")
    def test_core_export_without_guardian(self):
        doc = self.base / "arquivo.txt"
        doc.write_text("documento que será restaurado", encoding="utf-8")
        server.import_file(self.data, doc)
        with patch.dict(os.environ, {"SURVIVAL_CORE_BACKUP_VAULT": str(self.vault)}):
            self.assertFalse(self.call("snapshot")["configured"])
            self.assertTrue(self.call("snapshot")["core_configured"])
            with self.assertRaisesRegex(ValueError, "Confirme"):
                self.call("core")
            item = self.call("core", {"confirm": True})
            self.assertEqual(item["kind"], "core")
            self.assertTrue(self.call("verify", {"id": item["id"]})["verified"])
            recovered = self.call("restore", {"id": item["id"], "confirm": True})["recovery"]
            self.assertEqual(server.verify_data(self.vault / recovered), (1, []))
            self.assertEqual(server.verify_data(self.data), (1, []))
            self.assertTrue((self.vault / "core" / (item["id"] + ".zip")).is_file())


    def guardian_config(self):
        cli = os.environ.get("SURVIVAL_TEST_GUARDIAN_CLI")
        if not cli:
            self.skipTest("Define SURVIVAL_TEST_GUARDIAN_CLI to test the real external CLI")
        if getattr(os, "geteuid", lambda: 1)() == 0:
            self.skipTest("The integration intentionally rejects root")
        path = Path(cli).resolve()
        self.stack.enter_context(patch.dict(os.environ, dict(zip(backup._CONFIG, (
            str(path), hashlib.sha256(path.read_bytes()).hexdigest(), str(self.vault),
        )))))
        original = self.base / "teste.txt"
        original.write_text("documento de validação", encoding="utf-8")
        server.import_file(self.data, original)

    def test_guardian_real_create_verify_restore_and_tamper(self):
        self.guardian_config()
        with self.assertRaisesRegex(ValueError, "Confirme"):
            self.call("create", {"encrypted": False})
        item = self.call("create", {"encrypted": False, "confirm": True})["id"]
        self.assertTrue(self.call("verify", {"id": item})["verified"])
        report = self.call("restore", {"id": item, "confirm": True})
        self.assertEqual(server.verify_data(self.vault / report["recovery"]), (1, []))
        self.assertEqual(server.verify_data(self.data), (1, []))
        path = self.vault / "snapshots" / item / "arquivos" / "survival-core.zip"
        path.write_bytes(b"alterado")
        with self.assertRaisesRegex(ValueError, "verificação"):
            self.call("verify", {"id": item})
        self.assertEqual(self.call("snapshot")["history"][0]["status"], "fail")

    def test_guardian_real_encryption_verify_restore_and_wrong_key(self):
        self.guardian_config()
        if importlib.util.find_spec("cryptography") is None:
            self.skipTest("Install Backup Guardian's crypto dependency for the test")
        key = self.base / "key.txt"
        key.write_text("ChaveFicticia123!\n", encoding="utf-8")
        key.chmod(0o600)
        with patch.dict(os.environ, {"SURVIVAL_GUARDIAN_KEY_FILE": str(key)}):
            item = self.call("create", {"encrypted": True, "confirm": True})["id"]
            self.assertEqual((self.vault / "sealed" / f"{item}.bgc").read_bytes()[:8], b"BGUARD1\n")
            self.assertFalse((self.vault / "snapshots").exists())
            self.assertTrue(self.call("verify", {"id": item})["verified"])
            result = self.call("restore", {"id": item, "confirm": True})
            self.assertEqual(server.verify_data(self.vault / result["recovery"]), (1, []))
            key.write_text("ChaveFicticiaErrada!\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                self.call("verify", {"id": item})
            self.assertNotIn("ChaveFicticia", str(self.call("snapshot")))

    def test_guardian_real_schedule_only_once(self):
        self.guardian_config()
        policy = {"encrypted": False, "enabled": True, "hour": 3, "confirm": True}
        self.call("policy", policy)
        modes = types.SimpleNamespace(check_backup_allowed=lambda con: None)
        now = dt.datetime(2026, 12, 11, 3, tzinfo=dt.timezone.utc)
        with patch.dict(sys.modules, {"ruby_modes": modes}):
            self.assertIsNotNone(backup.run_due(self.data, self.con, now))
            self.assertIsNone(backup.run_due(self.data, self.con, now))
        self.assertEqual(len(self.call("snapshot")["snapshots"]), 1)


if __name__ == "__main__":
    unittest.main()
