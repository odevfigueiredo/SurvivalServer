import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from survival import ruby_family

ROOT = Path(__file__).resolve().parents[1]
PRODUCTION = ROOT / "deployment/production"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = load_module("production_render", PRODUCTION / "render.py")
alerts = load_module("production_alerts", PRODUCTION / "rootfs/opt/survival-nas/ntfy/alertas.py")


class DeploymentTests(unittest.TestCase):
    def test_render_ignores_python_bytecode(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            templates = base / "templates"
            cache = templates / "ntfy" / "__pycache__"
            cache.mkdir(parents=True)
            source = templates / "ntfy" / "alertas.py"
            source.write_text("TOPIC = 'survival-admin'\n", encoding="utf-8", newline="\n")
            (cache / "alertas.cpython-312.pyc").write_bytes(b"\xcb")
            (source.parent / "alertas.pyc").write_bytes(b"\xcb")
            (source.parent / "alertas.pyo").write_bytes(b"\xcb")

            output = base / "stage"
            with patch.object(render, "TEMPLATES", templates):
                render.render(PRODUCTION / "config.example.json", output)

            rendered = output / "ntfy"
            self.assertEqual(list(rendered.iterdir()), [rendered / source.name])
            self.assertEqual((rendered / source.name).read_bytes(), source.read_bytes())

    def test_relocation_and_aligned_proxy_hosts(self):
        example = json.loads((PRODUCTION / "config.example.json").read_text(encoding="utf-8"))
        values = {
            **example, "INSTALL_ROOT": "/opt/survival-local", "NAS_ROOT": "/srv/large-hd",
            "SERVER_DATA": "/srv/large-hd/My catalog/data", "HTTPS_HOSTS": ["demo.example"],
        }
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            config = base / "config.json"
            config.write_text(json.dumps(values), encoding="utf-8")
            output = base / "stage"
            self.assertGreater(render.render(config, output), 100)
            app = output / "opt/survival-local/apps/survival-server"
            self.assertEqual((app / "static/ruby.js").read_bytes(), (ROOT / "static/ruby.js").read_bytes())
            for relative in ("survival/ruby_timers.py", "static/ruby-timers.js", "static/ruby-icons/cabin.svg",
                             "survival/ruby_media.py", "survival/requirements-visual.txt", "static/ruby-icons/globe.webp",
                             "static/images/ruby-wallpaper-pine.webp"):
                self.assertEqual((app / relative).read_bytes(), (ROOT / relative).read_bytes())
            self.assertEqual((output / "usr/local/lib/survival/timers.py").read_bytes(),
                             (ROOT / "survival/ruby_timers.py").read_bytes())
            self.assertEqual(
                {p.name for p in (ROOT / "survival").glob("*.py")},
                {p.name for p in (app / "survival").glob("*.py")},
            )
            for path in (ROOT / "survival/exemplos").glob("*.md"):
                self.assertEqual((app / "survival/exemplos" / path.name).read_bytes(), path.read_bytes())
            for script in ("ruby_backup.py", "ruby_discovery.py", "ruby-collector.py"):
                self.assertTrue((app / script).is_file())
            socket_file = output / "etc/systemd/system/survival-timers.socket"
            self.assertIn("SocketUser=" + values["SERVICE_USER"], socket_file.read_text(encoding="utf-8"))
            proxy = (output / "etc/nginx/conf.d/survival-server.conf").read_text(encoding="utf-8")
            self.assertIn('"demo.example:8446" 1;', proxy)
            self.assertIn("deny all;", proxy)
            service = (output / "etc/systemd/system/survival-server.service").read_text(encoding="utf-8")
            self.assertIn(r"srv-large\x2dhd.mount", service)
            self.assertIn('"/srv/large-hd/My catalog/data"', service)
            dropin = output / "etc/systemd/system/survival-server.service.d/50-external-library.conf"
            self.assertIn("--public-url https://demo.example:8446", dropin.read_text(encoding="utf-8"))
            with self.assertRaisesRegex(ValueError, "diretório novo"):
                render.render(config, output)
            values["HTTPS_HOSTS"] = ["demo.example; invalid"]
            config.write_text(json.dumps(values), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Host HTTPS"):
                render.render(config, base / "unsafe")
            self.assertFalse((base / "unsafe").exists())


class AlertTests(unittest.TestCase):
    def test_familia_notification_contains_no_chat_contents(self):
        events = alerts.changes({"chat": [1, 12]}, {"chat": [2, 25]})
        self.assertEqual(len(events), 1)
        field, topic, title, body, priority = events[0]
        self.assertEqual((field, topic, priority), ("chat", "survival-familia", 3))
        self.assertIn("Abra o portal", body)
        self.assertEqual(alerts.changes({"chat": [2, 25]}, {"chat": [2, 25]}), [])

    def test_delivery_failure_retains_previous_state_for_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state.json"
            state.write_text('{"hot": false, "chat": [1, 12]}', encoding="utf-8")
            def publish(topic, title, body, priority):
                if topic == "survival-admin":
                    raise OSError("indisponível")
            with patch.object(alerts, "STATE", state), patch.object(alerts, "snapshot", return_value={
                "hot": True, "chat": [2, 25],
            }), patch.object(alerts, "publish", side_effect=publish):
                with self.assertRaises(SystemExit) as error:
                    alerts.main()
            self.assertEqual(error.exception.code, 1)
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"hot": False, "chat": [2, 25]})


class BookmarkTests(unittest.TestCase):
    def test_legacy_bookmarks_preserved_and_cleaned_up_for_original_owner(self):
        with tempfile.TemporaryDirectory() as folder:
            old = {"username": "conta-demo", "role": "leitor"}
            original = {**old, "pin_owner": "conta-demo:1", "pin_legacy_owner": "conta-demo"}
            replacement = {**old, "pin_owner": "conta-demo:4", "pin_legacy_owner": None}
            ruby_family.apply(folder, old, {"action": "pin_backup", "payload": {"pontos": [1]}})
            self.assertEqual(ruby_family.apply(folder, original)["pin"], {"pontos": [1]})
            self.assertIsNone(ruby_family.apply(folder, replacement)["pin"])
            ruby_family.apply(folder, original, {"action": "pin_delete"})
            self.assertIsNone(ruby_family.apply(folder, old)["pin"])


if __name__ == "__main__":
    unittest.main()
