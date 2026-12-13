import contextlib
import importlib.util
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from survival import ruby_family
import server

SYSTEM = Path(__file__).resolve().parents[1] / "deployment/ruby/04-operations/system"
spec = importlib.util.spec_from_file_location("ruby_ops", SYSTEM / "ops.py")
ops = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ops)


class FamilyTests(unittest.TestCase):

    def test_permissions_and_private_bookmarks(self):
        with tempfile.TemporaryDirectory() as folder:
            admin = {"username": "admin-demo", "role": "admin"}
            reader = {"username": "familia-demo", "role": "leitor", "pin_owner": "familia-demo:1"}
            replacement = {**reader, "pin_owner": "familia-demo:2"}
            self.assertEqual(len(ruby_family.apply(folder, reader)["checks"]), 8)
            ruby_family.apply(folder, reader, {"action": "message", "text": "Estou em segurança."})
            with self.assertRaises(ValueError):
                ruby_family.apply(folder, reader, {"action": "message", "text": "Repetida"})
            with self.assertRaises(PermissionError):
                ruby_family.apply(folder, reader, {"action": "supply_add", "name": "Água", "quantity": "3 L"})
            with self.assertRaises(ValueError):
                ruby_family.apply(folder, admin, {
                    "action": "supply_add", "name": "Água", "quantity": "3 L", "expires": "2026-02-31",
                })
            ruby_family.apply(folder, admin, {"action": "supply_add", "name": "Água", "quantity": "3 L"})
            ruby_family.apply(folder, admin, {"action": "check", "id": 0, "done": True})
            private = {"pins": ["exemplo"]}
            ruby_family.apply(folder, reader, {"action": "pin_backup", "payload": private})
            result = ruby_family.apply(folder, reader)
            self.assertEqual(result["pin"], private)
            self.assertEqual(result["messages"][0]["body"], "Estou em segurança.")
            self.assertEqual(result["supplies"][0]["quantity"], "3 L")
            self.assertTrue(result["checks"][0]["done"])
            self.assertIsNone(ruby_family.apply(folder, admin)["pin"])
            self.assertIsNone(ruby_family.apply(folder, replacement)["pin"])


class OperationsTests(unittest.TestCase):

    def test_smart_via_mock(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            payload = {"smart_status": {"passed": True}, "temperature": {"current": 35}}
            with patch.object(ops, "STATE", state), patch.object(ops, "mounted", return_value=True):
                with patch.object(ops, "cmd", side_effect=[
                    (0, "/dev/sda1"), (0, "sda"), (0, json.dumps(payload)),
                ]) as command:
                    ops.smart()
            self.assertIn("-n", command.call_args.args)
            self.assertIn("standby", command.call_args.args)
            snapshot = json.loads((state / "smart.json").read_text(encoding="utf-8"))
            self.assertTrue(snapshot["passed"])
            self.assertEqual(snapshot["temperature"], 35)

    def test_invalid_mount_stops_smart_and_inventory(self):
        with patch.object(ops, "mounted", return_value=False), patch.object(ops, "cmd") as command:
            with self.assertRaises(SystemExit):
                ops.smart()
            with self.assertRaises(SystemExit):
                ops.inventory()
        command.assert_not_called()

    def test_backup_sqlite_and_restore_validation_with_fake_restic(self):
        shell = (SYSTEM / "backup.sh").read_text(encoding="utf-8")
        restore, _, export = re.findall(r"<<'PY'\n(.*?)\nPY", shell, re.S)
        with tempfile.TemporaryDirectory() as folder:
            host = Path(folder)
            data, snapshot, recovered = host / "data", host / "stage.fixture", host / "restore"
            server.ensure_db(data)
            ruby_family.apply(data, {"username": "leitor-demo", "role": "leitor"})
            snapshot.mkdir()
            recovered.mkdir()
            with patch.object(sys, "argv", ["-", str(snapshot), str(data.resolve())]):
                exec(compile(export, "backup.sh:export", "exec"), {})
            files = list(snapshot.glob("*.sqlite3"))
            self.assertEqual(len(files), 2)
            entries = [{"type": "file", "path": path.as_posix()} for path in files]
            (recovered / "list.jsonl").write_text("\n".join(map(json.dumps, entries)), encoding="utf-8")

            def dump(cmd, *, check, stdout):
                self.assertTrue(check)
                self.assertEqual(cmd[:2], ["restic", "dump"])
                with Path(cmd[-1]).open("rb") as contents:
                    shutil.copyfileobj(contents, stdout)

            with patch("subprocess.run", side_effect=dump) as restic:
                with patch.object(sys, "argv", ["-", str(recovered)]):
                    exec(compile(restore, "backup.sh:restore", "exec"), {})
            self.assertEqual(restic.call_count, 2)
            with contextlib.closing(sqlite3.connect(recovered / "ruby-family.sqlite3")) as restored:
                self.assertEqual(restored.execute("PRAGMA quick_check").fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()

