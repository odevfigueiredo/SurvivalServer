import secrets
import contextlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from survival import ruby_discovery as discovery


def engine_fixture(port=8088, **kwargs):
    return {
        "Id": "ab" * 32, "Names": ["/library-1"], "State": "running",
        "Labels": {
            "com.docker.compose.project": "reading", "com.docker.compose.service": "kavita",
            "survival.name": "Kavita", "homepage.widget.key": "não publicar",
        },
        "Ports": [
            {"IP": "127.0.0.1", "PrivatePort": 5000, "PublicPort": port, "Type": "tcp"},
            {"PrivatePort": 8080, "Type": "udp"},
        ],
        **kwargs,
    }


class DiscoveryParsingTests(unittest.TestCase):
    def test_app_icons_match_products_without_matching_partial_names(self):
        for key, label in discovery.APP_ICONS.items():
            self.assertEqual(discovery.service_icon(label), key)
            self.assertTrue((Path(__file__).resolve().parents[1] / "static/ruby-icons/services" / (key + ".svg")).is_file())
        for name, icon in (("jellyfin.service", "jellyfin"), ("nas_file_browser_quantum_1", "filebrowser-quantum"),
                           ("Kiwix-serve", "kiwix"), ("HomeAssistant", "home-assistant"),
                           ("complex", ""), ("nextcloudish", "")):
            self.assertEqual(discovery.service_icon(name), icon)

    def test_engine_proxy_distinguishes_bind_and_container_ports(self):
        nginx = """
        map $http_upgrade $example { default upgrade; }
        server {
            listen 0.0.0.0:8448 ssl;
            server_name portal.local;
            location /library { proxy_pass http://127.0.0.1:8088; }
        }"""
        engines = discovery.parse_engine([engine_fixture()])
        self.assertEqual(engines[0]["url"], "")
        tcp, udp = engines[0]["endpoints"]
        self.assertEqual((tcp["host"], tcp["port"], tcp["internal_port"], tcp["scope"]),
                         ("127.0.0.1", 8088, 5000, "loopback"))
        self.assertEqual((udp["port"], udp["protocol"], udp["scope"]), (None, "udp", "internal"))
        nginx_rows = discovery.parse_nginx(nginx, "survival-kavita.conf")
        rows = discovery.reconcile_inventory(engines + nginx_rows, "servidor.local")
        self.assertEqual(len(rows), 1)
        app = rows[0]
        self.assertEqual((app["url"], app["confidence"], app["icon"]),
                         ("https://portal.local:8448/library", "high", "kavita"))
        self.assertNotIn("não publicar", json.dumps(app))
        self.assertEqual(len(app["endpoints"]), 3)
        self.assertEqual(app["service_id"], discovery.parse_engine(
            [engine_fixture(9088, Id="cd"*32, Names=["/library-new1"])]
        )[0]["service_id"])

    def test_duplicate_ports_and_web_scheme_are_independent(self):
        a = engine_fixture(12345, Names=["/alpha"], Labels={"survival.internal-port": "5000",
                                                           "survival.scheme": "https"})
        a["Ports"][0]["IP"] = "0.0.0.0"
        b = engine_fixture(12345, Names=["/beta"], Labels={})
        c = engine_fixture(12345, Names=["/gamma"], Labels={})
        c["Ports"][0]["Type"] = "udp"
        proxy = discovery.parse_nginx(
            "server { listen 9443 ssl; location / { proxy_pass http://127.0.0.1:12345; } }",
            "proxy.conf",
        )
        rows = discovery.reconcile_inventory(discovery.parse_engine([a, b, c]) + proxy, "servidor.local")
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["url"], "https://servidor.local:12345/")
        self.assertEqual(rows[1]["url"], "")
        self.assertEqual(rows[2]["url"], "")
        self.assertTrue(rows[0]["conflict"])
        self.assertTrue(rows[1]["conflict"])
        self.assertNotIn("conflict", rows[2])
        self.assertEqual(rows[3]["url"], "https://servidor.local:9443/")

    def test_nginx_ignore_regex_and_keep_static_site(self):
        data = """
        stream { server { listen 9876; proxy_pass backend; } }
        server {
            listen [::]:8080;
            root "/var/local/site";
            location ~ "^/private/(.+)\\.(csv)$" { proxy_pass http://127.0.0.1:7777; }
            location / { try_files $uri $uri/ =404; }
        }"""
        rows = discovery.reconcile_inventory(discovery.parse_nginx(data, "docs.conf"), "fd00::1")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], "http://[fd00::1]:8080/")

    def test_unit_and_socket_metadata_do_not_assume_http(self):
        units = "nginx.service loaded active running Identificador\n● app.service loaded failed failed Falhou\n" \
                "report.socket loaded active listening Socket\n"
        rows = discovery.parse_systemd(units)
        self.assertEqual([(row["name"], row["status"]) for row in rows],
                         [("nginx", "running"), ("app", "failed"), ("report", "listening")])
        sockets = 'tcp LISTEN 0 32 127.0.0.1:443 0.0.0.0:* users:(("python3",pid=42,fd=3))\n' \
                  'udp UNCONN 0 0 [::]:514 [::]:*\n'
        rows = discovery.parse_sockets(sockets)
        self.assertEqual([row["url"] for row in rows], ["", ""])
        self.assertEqual((rows[0]["name"], rows[0]["endpoints"][0]["scope"]), ("python3", "loopback"))
        self.assertEqual(rows[1]["endpoints"][0]["protocol"], "udp")

    def test_explicit_url_contract(self):
        for invalid in ("", "file:///home", "//host/", "http://user:password@box/",
                        "https://servidor.local/?secret=example", "https://box:0/", "https://box:99999/",
                        "http://127.000.0.1/", "http://0x7f000001/", "http://host\\path",
                        "https://box/\n", "https://bad%2elocal/"):
            with self.subTest(invalid=invalid):
                self.assertEqual(discovery.normalized_url(invalid), "")
        self.assertEqual(discovery.normalized_url("HTTPS://[FD00::A]:443/path"), "https://[fd00::a]/path")

    def test_read_engine_uses_reviewed_get_routes_and_retains_stopped_bindings(self):
        initial = engine_fixture(State="exited", Ports=[])
        inspect = {"HostConfig": {"PortBindings": {"5000/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8088"}]}},
                   "Config": {"ExposedPorts": {"5000/tcp": {}, "80/tcp": {}},
                              "Env": ["PASSWORD=SECRET"]}}
        # Fake engine responses. No Docker socket or service is opened by this test.
        with mock.patch.object(discovery.Path, "stat", return_value=mock.Mock(st_mode=0o140600)), \
                mock.patch.object(discovery, "_engine_get", side_effect=[[initial], inspect]) as get:
            rows, status = discovery.read_engine("/run/docker.sock", "docker")
        self.assertEqual(status, "available")
        self.assertEqual([call.args[1] for call in get.call_args_list],
                         ["/containers/json?all=1", "/containers/" + initial["Id"] + "/json"])
        self.assertEqual(rows[0]["status"], "stopped")
        self.assertEqual(rows[0]["endpoints"][0]["port"], 8088)
        self.assertEqual(rows[0]["endpoints"][1]["port"], None)
        self.assertNotIn("SECRET", json.dumps(rows))

    def test_unsupported_platform_does_not_open_host_resources(self):
        with mock.patch.object(discovery.sys, "platform", "darwin"), \
                mock.patch.object(discovery, "_command") as command:
            services, sources = discovery.collect("localhost")
        self.assertEqual(services, [])
        self.assertTrue(all(s["status"] == "unsupported" for s in sources))
        command.assert_not_called()


class AppRegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.con = sqlite3.connect(self.data / "test.sqlite3")
        self.addCleanup(self.con.close)
        self.con.row_factory = sqlite3.Row
        self.con.executescript("""
            CREATE TABLE users(username TEXT PRIMARY KEY);
            INSERT INTO users VALUES('admin'),('familia'),('apoio');
            CREATE TABLE audit(ts INTEGER,username TEXT,action TEXT,detail TEXT);
        """)
        discovery.init_db(self.con)
        self.con.commit()

    def call(self, action, body=None, user="admin"):
        with self.con:
            return discovery.handle(self.data, self.con, user, user == "admin", action, body or {})

    def scan(self, url="http://servidor.local:8080/"):
        rows = discovery.parse_engine([engine_fixture(Labels={"survival.url": url})])
        with mock.patch.object(discovery, "collect", return_value=(rows, [{"name": "docker", "status": "available"}])):
            return self.call("scan", {"host": "servidor.local"})

    def test_register_clear_and_duplicate(self):
        a = self.call("save", {"name": "As minhas notas", "url": "http://host.local/notas",
                               "category": "Documentos", "favorite": True, "users": ["familia"]})
        identifier = a["id"]
        self.assertTrue(a["apps"][0]["favorite"])
        self.assertEqual(self.call("snapshot", user="apoio")["apps"], [])
        reader = self.call("favorite", {"id": identifier, "favorite": True}, "familia")
        self.assertTrue(reader["apps"][0]["favorite"])
        self.assertEqual(reader["apps"][0]["users"], [])
        self.assertEqual(reader["apps"][0]["endpoints"], [])
        duplicate = self.call("duplicate", {"id": identifier, "name": "Cópia"})
        self.assertNotEqual(duplicate["id"], identifier)
        self.call("hide", {"id": identifier, "hidden": True}, "familia")
        self.assertTrue(self.call("snapshot", user="familia")["apps"][0]["hidden"])
        self.assertFalse(self.call("snapshot")["apps"][0]["hidden"])
        order = self.call("reorder", {"ids": [duplicate["id"], identifier]})
        self.assertEqual([row["name"] for row in order["apps"]], ["Cópia", "As minhas notas"])
        with self.con:
            self.con.execute("DELETE FROM users WHERE username='familia'")
            self.con.execute("INSERT INTO users VALUES('familia')")
        self.assertEqual(self.call("snapshot", user="familia")["apps"], [])
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM ruby_app_prefs WHERE username='familia'").fetchone()[0], 0)
        self.assertEqual(self.call("remove", {"id": identifier})["apps"][0]["name"], "Cópia")
        self.assertEqual(set(row[0] for row in self.con.execute("SELECT action FROM audit")),
                         {"app_create", "app_duplicate", "app_reorder", "app_remove"})

    def test_manual_url_survives_port_change_and_removal_is_remembered(self):
        entity = self.scan()["proposals"][0]
        service = entity["service_id"]
        approved = self.call("save", {"service_id": service, "name": "Livros da família",
                                      "url": "https://livros.servidor.local/"})
        identifier = approved["id"]
        self.assertEqual(self.scan()["proposals"], [])
        moved = self.scan("http://servidor.local:8081/")
        self.assertEqual(moved["apps"][0]["url"], "https://livros.servidor.local/")
        self.assertEqual(moved["apps"][0]["name"], "Livros da família")
        self.assertEqual(moved["proposals"][0]["id"], identifier)
        self.assertEqual(moved["proposals"][0]["url"], "http://servidor.local:8081/")
        self.assertEqual(self.call("remove", {"id": identifier})["apps"], [])
        self.assertEqual(self.scan("http://servidor.local:8082/")["proposals"], [])
        self.assertTrue(self.call("snapshot")["inventory"][0]["ignored"])
        self.assertEqual(len(self.call("unignore", {"service_id": service})["proposals"]), 1)

    def test_confirmation_and_reader_acl(self):
        row = self.scan()["proposals"][0]
        service = row["service_id"]
        with self.assertRaises(PermissionError):
            self.call("save", {"service_id": service}, "familia")
        with self.assertRaises(PermissionError):
            self.call("scan", user="familia")
        with self.assertRaises(ValueError):
            self.call("save", {"service_id": service, "favorite": "sim"})
        self.assertEqual(self.call("snapshot")["apps"], [])
        self.assertEqual(self.call("snapshot", user="familia")["proposals"], [])
        self.assertEqual(self.call("ignore", {"service_id": service})["proposals"], [])
        self.assertEqual(self.call("unignore", {"service_id": service})["proposals"][0]["service_id"], service)

    def test_manual_url_duplication_is_suggested_only_once(self):
        self.call("save", {"name": "Intranet", "url": "http://servidor.local:8080/"})
        self.assertEqual(self.scan()["proposals"], [])
        self.assertEqual(len(self.call("snapshot")["inventory"]), 1)

    def test_schema_is_additive_and_supports_sqlite_backup(self):
        self.call("save", {"name": "Offline", "url": "https://local/"})
        discovery.init_db(self.con)
        self.assertEqual(self.call("snapshot")["apps"][0]["name"], "Offline")
        with contextlib.closing(sqlite3.connect(":memory:")) as restored:
            self.con.backup(restored)
            restored.row_factory = sqlite3.Row
            replay = discovery.handle(self.data, restored, "admin", True, "snapshot", {})
        self.assertEqual(replay["apps"][0]["url"], "https://local/")


class DiscoveryApiTests(unittest.TestCase):
    def test_authenticated_posts_csrf_visibility_and_scanner_host(self):
        from threading import Thread

        import server
        from test_management import ApiClient

        password = secrets.token_urlsafe(20)
        with tempfile.TemporaryDirectory() as name:
            data = Path(name) / "dados"
            server.ensure_db(data)
            server.add_user(data, "admin", password, "admin")
            server.add_user(data, "familia", password)
            with server.SurvivalHTTPServer(("127.0.0.1", 0), data) as http:
                runner = Thread(target=http.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
                runner.start()
                try:
                    base = f"http://127.0.0.1:{http.server_address[1]}"
                    path = "/api/v1/apps"
                    admin = ApiClient(base)
                    reader = ApiClient(base)
                    self.assertEqual(admin.request(path)[0], 401)
                    self.assertEqual(admin.login("admin", password), 200)
                    self.assertEqual(reader.login("familia", password), 200)
                    self.assertEqual(reader.request(path + "/scan", "POST", {})[0], 403)
                    self.assertEqual(admin.request(path + "/scan", "POST", {}, csrf=False)[0], 403)
                    test_rows = discovery.parse_engine([engine_fixture(Labels={"survival.url": "https://library.local/"})])
                    with mock.patch.object(discovery, "collect", return_value=(test_rows, [])) as collect:
                        code, result = admin.request(path + "/scan", "POST", {"host": "ignored.local"})
                        self.assertEqual(code, 200)
                        collect.assert_called_once_with("127.0.0.1")
                    service = result["proposals"][0]["service_id"]
                    self.assertEqual(reader.request(path)[1]["proposals"], [])
                    status, saved = admin.request(path + "/save", "POST", {
                        "service_id": service, "restricted": True, "users": [],
                    })
                    self.assertEqual(status, 200)
                    identifier = saved["id"]
                    self.assertEqual(reader.request(path)[1]["apps"], [])
                    self.assertEqual(reader.request(path + "/favorite", "POST", {"id": identifier, "favorite": True})[0], 400)
                    self.assertEqual(admin.request(path + "/save", "POST", {
                        "id": identifier, "users": ["familia"], "restricted": True,
                    })[0], 200)
                    approved = reader.request(path)[1]["apps"][0]
                    self.assertEqual(approved["url"], "https://library.local/")
                    self.assertEqual(approved["users"], [])
                    self.assertEqual(approved["endpoints"], [])
                finally:
                    http.shutdown()
                    runner.join(5)


if __name__ == "__main__":
    unittest.main()
