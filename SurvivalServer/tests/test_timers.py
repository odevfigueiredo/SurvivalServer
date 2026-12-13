"""Exercise timer policies and the authenticated API without touching the host."""
import contextlib
import secrets
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from test_management import ApiClient
import server
from survival import ruby_timers as timers


UNIT = "survival-ruby4-ops.timer"
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "deployment/production/rootfs/etc/systemd/system"
CONFIG = {"kind":"calendar", "time":"04:15", "day":"Mon", "accuracy":15, "jitter":0, "persistent":True}
CHANGE = {"unit":UNIT, "confirm":True, "revision":"a"*64, "name":"Rotina do servidor", "schedule":CONFIG}


class TimerTests(unittest.TestCase):
    def test_roundtrip_all_shipped_timer_files(self):
        for unit in timers.LIMITS:
            location = ROOT / "deployment/discovery" if unit == "survival-discovery.timer" else SOURCE
            text = (location / unit).read_text(encoding="utf-8")
            schedule = timers.parse_schedule(text)
            settings = timers.render(unit, "Agenda", schedule)
            self.assertEqual(timers.parse_schedule(text + "\n" + settings), schedule, unit)
        self.assertIn("OnCalendar=Mon *-*-* 04:15:00", timers.validate("save", CHANGE))
        with self.assertRaises(ValueError):
            timers.parse_schedule("[Timer]\nOnCalendar=daily\nOnCalendar=hourly")

    def test_reject_untrusted_input(self):
        for edit in ({"unit":"unrelated.timer"}, {"unit":"../" + UNIT}, {"confirm":1},
                     {"name":"x\n[Timer]\nUnit=x.service"}, {"name":"%n"}, {"name":"\\x0a"},
                     {"revision":"old"}, {"command":"start"}, {"schedule":[]},
                     *({"schedule": {**CONFIG, **change}} for change in
                       [{"day":"Fri\nUnit=x"},{"time":"24:00"},{"jitter":False},{"accuracy":0},{"Unit":"x"}])):
            with self.assertRaises(ValueError):
                timers.validate("save", {**CHANGE, **edit})
        with self.assertRaises(ValueError):
            timers.validate("restart", CHANGE)

    def test_rollback_and_concurrent_edit(self):
        row = dict(CHANGE, editable=True, state="active")
        with tempfile.TemporaryDirectory() as tmp, patch.object(timers, "UNITS", Path(tmp)), \
                patch.object(timers, "_rows", return_value=[row]), \
                patch.object(timers, "_ctl", side_effect=[None, timers.Unavailable("restart"), None, None]) as ctl:
            path = timers._overlay(UNIT)
            path.parent.mkdir()
            old = timers.render(UNIT, "Rotina anterior", CONFIG)
            path.write_text(old, encoding="utf-8")
            with self.assertRaises(timers.Conflict):
                timers.apply("save", {**CHANGE, "revision":"0"*64})
            ctl.assert_not_called()
            with self.assertRaises(timers.Unavailable):
                timers.apply("save", CHANGE)
            self.assertEqual(path.read_text(encoding="utf-8"), old)
            path.write_text("[Timer]\nOnCalendar=hourly",encoding="utf-8")
            with self.assertRaises(timers.Conflict):
                timers.apply("save", CHANGE)

    def test_admin_csrf_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as cleanup:
            data = Path(tmp) / "data"
            server.ensure_db(data)
            password = secrets.token_urlsafe(22)
            server.add_user(data,"operador",password,"admin")
            server.add_user(data,"visitante",password,"leitor")
            service = server.SurvivalHTTPServer(("127.0.0.1",0),data)
            cleanup.callback(service.server_close)
            worker = threading.Thread(target=service.serve_forever,args=(.02,),daemon=True)
            worker.start()
            cleanup.callback(service.shutdown)
            client = ApiClient("http://127.0.0.1:" + str(service.server_port))
            url = "/api/v1/timers"
            self.assertEqual(client.request(url)[0],401)
            self.assertEqual(client.login("visitante",password),200)
            self.assertEqual(client.request(url)[0],403)
            self.assertEqual(client.request(url + "/save","POST",CHANGE)[0],403)
            self.assertEqual(client.login("operador",password),200)
            self.assertEqual(client.request(url + "/save","POST",CHANGE,csrf=False)[0],403)
            with patch.object(timers,"snapshot",return_value={"items":[],"writable":False}):
                self.assertEqual(client.request(url)[1]["items"],[])
            with patch.object(timers,"request_change") as change:
                self.assertEqual(client.request(url + "/save","POST",CHANGE)[0],200)
                change.assert_called_once_with("save",CHANGE)
                change.side_effect = timers.Conflict("atualize")
                self.assertEqual(client.request(url + "/save","POST",CHANGE)[0],409)
            self.assertIn("timer_save",[r["action"] for r in server.audit_recent(data)])
