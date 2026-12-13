"""Ruby 5 application registry and read-only service inventory.

The HTTP process never opens a container engine socket. A separate local
operator may publish a filtered snapshot of container metadata.
"""
import argparse
import hashlib
import http.client
import ipaddress
import json
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

MAX_APPS = 150
MAX_DISCOVERED = 300
MAX_SNAPSHOT = 1024 * 1024
MAX_ENGINE = 4 * 1024 * 1024
MAX_ENDPOINTS = 16
AGENT_FILE = "/run/survival-ruby/discovery.json"
SCHEDULED_FILE = "/run/survival-ruby-discovery/discovery.json"
SHORTCUT_ID = re.compile(r"[a-f0-9]{32}")
SERVICE_ID = re.compile(r"(docker|podman|systemd|socket|nginx)\.[a-f0-9]{24}")
NAME = re.compile(r"[A-Za-z0-9_.@-]{1,180}")
SLUG = re.compile(r"[A-Za-z0-9_-]{1,40}")
DNS = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.I)
PORT_RE = re.compile(r"(\d{1,5})/(tcp|udp|sctp)", re.I)
STATUSES = {"running", "stopped", "failed", "listening", "configured", "unknown"}
ICONS = {"backup", "books", "containers", "files", "home", "knowledge", "maps",
         "monitor", "music", "network", "photos", "security", "settings", "share",
         "sync", "video", "app", "puzzle", "terminal", "cloud", "camera", "bell",
         "router", "shield", "drive", "heart", "globe"}
APP_ICONS = {
    "jellyfin": "Jellyfin",
    "navidrome": "Navidrome",
    "kiwix": "Kiwix",
    "syncthing": "Syncthing",
    "ntfy": "ntfy",
    "filebrowser-quantum": "File Browser Quantum",
    "filebrowser": "File Browser",
    "pigallery2": "PiGallery2",
    "kavita": "Kavita",
    "cockpit": "Cockpit",
    "netdata": "Netdata",
    "portainer": "Portainer",
    "swingmusic": "Swing Music",
    "immich": "Immich",
    "plex": "Plex",
    "emby": "Emby",
    "audiobookshelf": "Audiobookshelf",
    "calibre-web": "Calibre Web",
    "nextcloud": "Nextcloud",
    "paperless-ngx": "Paperless-ngx",
    "samba-server": "Samba",
    "restic": "Restic",
    "vaultwarden": "Vaultwarden",
    "beszel": "Beszel",
    "docker": "Docker",
    "podman": "Podman",
    "nginx": "Nginx",
    "home-assistant": "Home Assistant",
    "pi-hole": "Pi-hole",
    "adguard-home": "AdGuard Home",
    "tailscale": "Tailscale",
    "wireguard": "WireGuard",
    "uptime-kuma": "Uptime Kuma",
    "grafana": "Grafana",
    "gitea": "Gitea",
    "open-webui": "Open WebUI",
    "ollama": "Ollama",
    "wikipedia": "Wikipédia",
    "qbittorrent": "qBittorrent",
    "transmission": "Transmission",
}
REFERENCE_ICONS = {"original-" + key: label for key, label in APP_ICONS.items()}
APP_ICONS.update({
    "raspberry-pi": "Raspberry Pi OS", "windows": "Windows", "linux": "Linux", "ubuntu": "Ubuntu",
    "debian": "Debian", "android": "Android", "macos": "macOS", "proxmox": "Proxmox",
    "truenas": "TrueNAS", "openmediavault": "OpenMediaVault", "casaos": "CasaOS", "umbrel": "umbrelOS",
})
ICONS.update(APP_ICONS)
ICONS.update(REFERENCE_ICONS)
SCAN_LOCK = threading.Lock()

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS ruby_apps (
        id TEXT PRIMARY KEY, service_id TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL, description TEXT NOT NULL, url TEXT NOT NULL,
        alternate_url TEXT NOT NULL, category TEXT NOT NULL, icon TEXT NOT NULL,
        open_mode TEXT NOT NULL, position INTEGER NOT NULL,
        restricted INTEGER NOT NULL DEFAULT 0, approved_url TEXT NOT NULL DEFAULT '')""",
    "CREATE UNIQUE INDEX IF NOT EXISTS ruby_app_service ON ruby_apps(service_id) WHERE service_id <> ''",
    """CREATE TABLE IF NOT EXISTS ruby_app_acl (
        app_id TEXT NOT NULL, username TEXT NOT NULL, PRIMARY KEY (app_id, username))""",
    """CREATE TABLE IF NOT EXISTS ruby_app_prefs (
        app_id TEXT NOT NULL, username TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
        hidden INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (app_id, username))""",
    "CREATE TABLE IF NOT EXISTS ruby_discovery_ignore (service_id TEXT PRIMARY KEY)",
    """CREATE TABLE IF NOT EXISTS ruby_discovery_policy (
        singleton INTEGER PRIMARY KEY CHECK (singleton=1), enabled INTEGER NOT NULL,
        interval_seconds INTEGER NOT NULL, last_attempt INTEGER NOT NULL, failed INTEGER NOT NULL)""",
    "INSERT OR IGNORE INTO ruby_discovery_policy VALUES(1,0,300,0,0)",
    """CREATE TABLE IF NOT EXISTS ruby_discovery_state (
        singleton INTEGER PRIMARY KEY CHECK (singleton=1), scanned_at INTEGER NOT NULL,
        payload TEXT NOT NULL)""",
    """CREATE TRIGGER IF NOT EXISTS ruby_app_user_removed AFTER DELETE ON users BEGIN
        DELETE FROM ruby_app_acl WHERE username=OLD.username;
        DELETE FROM ruby_app_prefs WHERE username=OLD.username;
    END""",
)


def init_db(con):
    for statement in SCHEMA:
        con.execute(statement)


def forget_user(con, username):
    con.execute("DELETE FROM ruby_app_acl WHERE username=?", (username,))
    con.execute("DELETE FROM ruby_app_prefs WHERE username=?", (username,))


def clean_text(value, limit, fallback=""):
    if not isinstance(value, str) or len(value) > limit or (value and not value.isprintable()):
        return fallback
    return value.strip() or fallback


def host_name(value):
    if not isinstance(value, str) or not value or len(value) > 253 or "%" in value:
        return ""
    value = value.removeprefix("[").removesuffix("]").lower()
    try:
        return ipaddress.ip_address(value).compressed
    except ValueError:
        pass
    name = value.rstrip(".")
    if any(part == "" or not DNS.fullmatch(part) for part in name.split(".")):
        return ""
    # Browsers may interpret non-canonical numeric hostnames as IPv4.
    if re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]+)", name.split(".")[-1], re.I):
        return ""
    return name


def normalized_url(value):
    """Allow links for the browser only. Discovery never requests these URLs."""
    if not isinstance(value, str) or not 1 <= len(value) <= 1200 or any(
        c.isspace() or not c.isprintable() or c in '\\<>"' for c in value
    ):
        return ""
    try:
        parsed = urlsplit(value)
        host = host_name(parsed.hostname)
        port = parsed.port
        if (parsed.scheme not in ("http", "https") or not host or parsed.username is not None
                or parsed.password is not None or port == 0 or parsed.query or "?" in value):
            return ""
        authority = f"[{host}]" if ":" in host else host
        if port is not None and port != (443 if parsed.scheme == "https" else 80):
            authority += f":{port}"
        return urlunsplit((parsed.scheme, authority, parsed.path or "/", "", parsed.fragment))
    except ValueError:
        return ""


def _is_loopback(host):
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost" or host.endswith(".localhost")


def _is_wildcard(host):
    return host in ("", "0.0.0.0", "::", "[::]", "*")


def _port(value):
    if type(value) is str and value.isascii() and value.isdecimal() and len(value) <= 5:
        value = int(value)
    return value if type(value) is int and 1 <= value <= 65535 else None


def _url_for(scheme, host, port, path="/"):
    if not host or scheme not in ("http", "https"):
        return ""
    return normalized_url(f"{scheme}://{'[' + host + ']' if ':' in host else host}:{port}{path}")


def _id(origin, *parts):
    return origin + "." + hashlib.sha256("\0".join(parts).encode("utf-8")).hexdigest()[:24]


def _endpoint(bind="", port=None, internal_port=None, protocol="tcp", url="", scheme=""):
    host = host_name(bind)
    return {
        "host": host, "port": _port(port), "internal_port": _port(internal_port),
        "protocol": protocol if protocol in ("tcp", "udp", "sctp") else "tcp",
        "url": normalized_url(url), "scheme": scheme if scheme in ("http", "https") else "",
        "scope": "internal" if port is None else "loopback" if _is_loopback(host)
        else "all-interfaces" if _is_wildcard(host) else "address",
    }


_ICON_RULES = [
    (key, re.compile(r"(?<![a-z0-9])" + r"[ ._-]*".join(map(re.escape, re.split(r"[ ._-]+", alias))) +
                     r"(?![a-z0-9])", re.I))
    for key, label in sorted(APP_ICONS.items(), key=lambda item: -len(item[1]))
    for alias in dict.fromkeys((label, key))
]


def service_icon(name):
    """Match a product token, allowing common container separators and versions."""
    return next((key for key, rule in _ICON_RULES if rule.search(name)), "")


def _classify(name):
    rules = (
        (r"jellyfin|emby|plex", "Multimídia", "video"),
        (r"music|navidrome|musonic", "Multimídia", "music"),
        (r"photo|immich|gallery", "Multimídia", "photos"),
        (r"kiwix|zim|wiki", "Conhecimento", "knowledge"),
        (r"kavita|book|calibre", "Conhecimento", "books"),
        (r"map|tile", "Conhecimento", "maps"),
        (r"backup|restic", "Administração", "backup"),
        (r"portainer|docker|podman", "Administração", "containers"),
        (r"beszel|netdata|cockpit|monitor", "Administração", "monitor"),
        (r"ntfy|samba|smb|tailscale", "Rede", "network"),
        (r"file|syncthing", "Arquivos", "files"),
        (r"vaultwarden|pass", "Segurança", "security"),
    )
    category, fallback = next(((category, icon) for pattern, category, icon in rules
                               if re.search(pattern, name, re.I)), ("Serviços", "app"))
    return category, service_icon(name) or fallback


def _candidate(origin, identity, name, endpoints=(), *, url="", confidence="low",
               status="unknown", label_category="", description="", evidence=()):
    category, icon = _classify(name)
    return {
        "service_id": _id(origin, *identity),
        "name": name,
        "origin": origin,
        "category": clean_text(label_category, 48, category),
        "description": clean_text(description, 200),
        "icon": icon,
        "status": status if status in STATUSES else "unknown",
        "url": normalized_url(url),
        "endpoints": list(endpoints)[:MAX_ENDPOINTS],
        "confidence": confidence if confidence in ("high", "medium", "low") else "low",
        "evidence": list(evidence),
    }


def _container_addresses(item):
    networks = (item.get("NetworkSettings") or {}).get("Networks") or {}
    addresses = []
    for network in networks.values():
        if not isinstance(network, dict):
            continue
        for key in ("IPAddress", "GlobalIPv6Address"):
            value = network.get(key)
            if not isinstance(value, str) or not value or "%" in value:
                continue
            try:
                ip = ipaddress.ip_address(value)
            except ValueError:
                continue
            if not (ip.is_loopback or ip.is_unspecified or ip.is_multicast) and str(ip) not in addresses:
                addresses.append(str(ip))
    return addresses[:MAX_ENDPOINTS]


def parse_engine(containers, origin="docker"):
    """Project engine data onto allowlisted fields. No environment, logs or mounts."""
    result = {}
    for item in containers[:MAX_DISCOVERED]:
        if not isinstance(item, dict):
            continue
        names = item.get("Names")
        name = names[0].lstrip("/") if isinstance(names, list) and names and isinstance(names[0], str) else ""
        if not NAME.fullmatch(name):
            continue
        labels = item.get("Labels")
        labels = labels if isinstance(labels, dict) else {}
        project = clean_text(labels.get("com.docker.compose.project"), 100)
        service = clean_text(labels.get("com.docker.compose.service"), 100)
        compose = NAME.fullmatch(project) and NAME.fullmatch(service)
        identity = ("compose", project, service) if compose else ("container", name)
        title = clean_text(labels.get("survival.name") or labels.get("homepage.name"), 80,
                           service if compose else name)
        declared = normalized_url(labels.get("survival.url") or labels.get("homepage.href"))
        scheme = labels.get("survival.scheme")
        web_port = _port(labels.get("survival.internal-port"))
        endpoints = []
        for value in (item.get("Ports") or [])[:MAX_ENDPOINTS * 2]:
            if not isinstance(value, dict):
                continue
            internal = _port(value.get("PrivatePort"))
            if not internal:
                continue
            proto = value.get("Type", "tcp")
            port = _port(value.get("PublicPort"))
            ip = value.get("IP", "")
            endpoints.append(_endpoint(ip, port, internal, proto,
                                       scheme=scheme if scheme and web_port == internal and proto == "tcp" else ""))
        state = str(item.get("State") or "").lower()
        status = {"running": "running", "exited": "stopped", "stopped": "stopped", "created": "stopped",
                  "dead": "failed"}.get(state, "unknown")
        evidence = [origin.upper(), "Compose" if compose else "Container"]
        if declared or any(ep["scheme"] for ep in endpoints):
            evidence.append("Metadados web declarados")
        candidate = _candidate(origin, identity, title, endpoints, url=declared,
                               confidence="medium" if declared else "low", status=status,
                               label_category=labels.get("survival.category") or labels.get("homepage.group"),
                               evidence=evidence)
        candidate["container_ips"] = _container_addresses(item) if status == "running" else []
        key = candidate["service_id"]
        if key in result:
            previous = result[key]
            previous["container_ips"] = list(dict.fromkeys(
                previous["container_ips"] + candidate["container_ips"]))[:MAX_ENDPOINTS]
            for endpoint in candidate["endpoints"]:
                if endpoint not in previous["endpoints"] and len(previous["endpoints"]) < MAX_ENDPOINTS:
                    previous["endpoints"].append(endpoint)
            if status == "running":
                previous["status"] = status
        else:
            result[key] = candidate
    return list(result.values())


class LocalEngine(http.client.HTTPConnection):
    """Only the trusted collector constructs this object. There is no TCP fallback."""
    def __init__(self, path, timeout):
        super().__init__("localhost", timeout=timeout)
        self.path = path

    def connect(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect(self.path)
        except OSError:
            sock.close()
            raise
        self.sock = sock


def _engine_get(path, route, timeout):
    client = LocalEngine(path, timeout)
    try:
        client.request("GET", route, headers={"Connection": "close"})
        response = client.getresponse()
        if response.status != 200:
            raise ValueError("Engine não retornou um inventário")
        raw = response.read(MAX_ENGINE + 1)
        if len(raw) > MAX_ENGINE:
            raise ValueError("Inventário do engine excede o limite")
        return json.loads(raw)
    finally:
        client.close()


def _configured_ports(inspect):
    port_bindings = (inspect.get("HostConfig") or {}).get("PortBindings") or {}
    exposed = (inspect.get("Config") or {}).get("ExposedPorts") or {}
    endpoints = []
    for key in dict.fromkeys([*port_bindings, *exposed]):
        match = PORT_RE.fullmatch(key)
        if not match:
            continue
        port, proto = match.groups()
        for binder in port_bindings.get(key) or [{}]:
            host_binding = _port(binder.get("HostPort"))
            endpoints.append({"PrivatePort": int(port), "PublicPort": host_binding,
                              "Type": proto.lower(), "IP": binder.get("HostIp") or ""})
    return endpoints


def read_engine(path, origin):
    try:
        if not stat.S_ISSOCK(Path(path).stat().st_mode):
            return [], "unavailable"
    except OSError:
        return [], "unavailable"
    try:
        containers = _engine_get(path, "/containers/json?all=1", 2)
        if not isinstance(containers, list):
            return [], "unavailable"
        partial = len(containers) > MAX_DISCOVERED
        deadline = time.monotonic() + 3
        for item in containers[:MAX_DISCOVERED]:
            if not isinstance(item, dict) or item.get("State") == "running":
                continue
            identifier = item.get("Id")
            if not isinstance(identifier, str) or not re.fullmatch("[a-fA-F0-9]{12,64}", identifier):
                continue
            remaining = deadline - time.monotonic()
            if remaining < 0.15:
                partial = True
                break
            try:
                extra = _engine_get(path, f"/containers/{identifier}/json", min(remaining, 0.5))
                if isinstance(extra, dict):
                    item["Ports"] = _configured_ports(extra) or item.get("Ports")
            except (OSError, ValueError, http.client.HTTPException, TypeError, AttributeError):
                partial = True
        return parse_engine(containers, origin), "partial" if partial else "available"
    except (OSError, ValueError, http.client.HTTPException, TypeError, AttributeError):
        return [], "unavailable"


NGINX_TOKENS = re.compile(r'''#[^\n]*|"(?:[^"\\\n]|\\[^\n])*"|'(?:[^'\\\n]|\\[^\n])*'|[{};]|[^\s{};#'"]+''')


def _nginx_routes(text):
    """Read simple HTTP server/location blocks. Never evaluate includes or variables."""
    stack = []
    directive = []
    for token in NGINX_TOKENS.findall(text):
        if token.startswith("#"):
            continue
        if token == "{":
            if len(stack) >= 32:
                return
            stack.append((directive, [], []))
            directive = []
        elif token == ";":
            if stack:
                stack[-1][1].append(directive)
            directive = []
        elif token == "}":
            if not stack:
                return
            node = stack.pop()
            if stack:
                stack[-1][2].append(node)
            header = node[0]
            if header == ["server"] and not any(frame[0] == ["stream"] for frame in stack):
                yield node
            directive = []
        else:
            directive.append(token.strip("\"'"))
            if len(directive) > 128:
                return


def _listen(value):
    if _port(value):
        return "", _port(value)
    host, split, port = value.rpartition(":")
    if split and _port(port) and (_is_wildcard(host) or host_name(host)):
        return host, _port(port)
    return value, 80 if host_name(value) and not value.isdigit() else None


def parse_nginx(text, config_name):
    result = []
    for header, directives, children in _nginx_routes(text):
        values = {name[0] for name in directives if name}
        listeners = [row[1:] for row in directives if len(row) >= 2 and row[0] == "listen"]
        hostnames = [host_name(h) for row in directives if len(row) >= 2 and row[0] == "server_name"
                     for h in row[1:] if host_name(h)]
        name = config_name.removeprefix("survival-").removesuffix(".conf")
        if hostnames:
            name = hostnames[0]
        for loc_header, loc_directives, _children in children:
            if not loc_header or loc_header[0] != "location":
                continue
            terms = loc_header[1:]
            loc = terms[0] if len(terms) == 1 else terms[1] if len(terms) == 2 and terms[0] == "^~" else ""
            if not re.fullmatch(r"/[A-Za-z0-9._/~%-]*", loc):
                continue
            proxies = [row[1] for row in loc_directives if len(row) == 2 and row[0] == "proxy_pass"]
            # A front page with try_files or root is explicitly HTTP even without a proxy.
            if not proxies and not (
                loc == "/" and ("root" in values or any(row and row[0] == "root" for row in loc_directives))
                and not any(row and row[0] == "return" for row in loc_directives)
            ):
                continue
            upstream = normalized_url(proxies[0]) if proxies and "$" not in proxies[0] else ""
            parsed = urlsplit(upstream)
            upstream_host = parsed.hostname
            upstream_port = (parsed.port or (443 if parsed.scheme == "https" else 80)) if upstream else None
            endpoints = []
            for listener in listeners:
                bind, port = _listen(listener[0])
                if "quic" in listener or "udp" in listener or not port:
                    continue
                scheme = "https" if "ssl" in listener or ["ssl", "on"] in directives else "http"
                host_options = hostnames or [bind if not _is_wildcard(bind) else ""]
                for host in host_options:
                    endpoint = _endpoint(bind, port, url=_url_for(scheme, host_name(host), port, loc), scheme=scheme)
                    endpoint["path"] = loc
                    endpoints.append(endpoint)
            if not endpoints:
                continue
            # Proxy filename and path are stable even when a port changes. Distinct upstreams
            # in the same file use their virtual host or ordinal to stay separate.
            identity = (config_name, (hostnames or [""])[0], loc, str(len(result)))
            row = _candidate("nginx", identity, name + (loc if loc != "/" else ""), endpoints,
                             url=next((ep["url"] for ep in endpoints if ep["url"]), ""),
                             confidence="high", status="configured", evidence=["Rota HTTP do Nginx"])
            if upstream_host and _is_loopback(upstream_host):
                row["upstream_port"] = upstream_port
            result.append(row)
    return result



def _command(program, *args):
    for path in (Path("/usr/bin") / program, Path("/usr/sbin") / program, Path("/bin") / program, Path("/sbin") / program):
        if path.is_file():
            break
    else:
        return None
    try:
        result = subprocess.run([str(path), *args], check=True, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=2,
                                env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"})
        if len(result.stdout) <= MAX_SNAPSHOT:
            return result.stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def parse_systemd(text):
    results = []
    for line in text.splitlines():
        terms = line.replace("●", "", 1).split(maxsplit=4)
        if len(terms) < 4 or not NAME.fullmatch(terms[0]) or not terms[0].endswith((".service", ".socket")):
            continue
        unit, load, active, sub = terms[:4]
        if load != "loaded" and active != "failed":
            continue
        status = ("failed" if active == "failed" else
                  "listening" if active == "active" and sub == "listening" else
                  "running" if active == "active" else "stopped" if active == "inactive" else "unknown")
        # Descriptions can contain local paths. Only retain the unit identifier.
        name = unit.rsplit(".", 1)[0]
        results.append(_candidate("systemd", (unit,), name, status=status,
                                  evidence=["Unidade .socket" if unit.endswith(".socket") else "Unidade .service"]))
    return results[:MAX_DISCOVERED]


def parse_sockets(text):
    results = {}
    for line in text.splitlines():
        words = line.split(maxsplit=6)
        if len(words) < 6 or words[0] not in ("tcp", "udp"):
            continue
        proto, state, _, _, local = words[:5]
        if (proto == "tcp" and state != "LISTEN") or (proto == "udp" and state != "UNCONN"):
            continue
        bind, sep, port = local.rpartition(":")
        port = _port(port)
        if not sep or not port:
            continue
        # Ignore transient interface suffixes of scoped IPv6 and link-local multicast.
        bind = bind.partition("%")[0]
        matched = re.search(r'users:\(\("([A-Za-z0-9_.@-]{1,80})"', words[6]) if len(words) > 6 else None
        process = matched.group(1) if matched else ""
        identity = (process, proto) if process else (bind, str(port), proto)
        name = process or f"{proto.upper()} {port}"
        endpoint = _endpoint(bind, port, protocol=proto)
        row = _candidate("socket", identity, name, [endpoint], status="listening",
                         evidence=["Socket local", "Processo associado"] if process else ["Socket local"])
        key = row["service_id"]
        if key in results:
            if len(results[key]["endpoints"]) < MAX_ENDPOINTS:
                results[key]["endpoints"].append(endpoint)
        elif len(results) < MAX_DISCOVERED:
            results[key] = row
    return list(results.values())


def _read_nginx():
    root = Path("/etc/nginx")
    paths = [root / "nginx.conf"]
    for folder in ("conf.d", "sites-enabled"):
        try:
            paths.extend(sorted((root / folder).glob("*.conf" if folder == "conf.d" else "*"))[:96])
        except OSError:
            pass
    visited, rows = set(), []
    config_count = 0
    for path in paths:
        try:
            resolved = path.resolve(strict=True)
            if (not resolved.is_relative_to(root) or resolved in visited or not resolved.is_file()
                    or resolved.stat().st_size > 128 * 1024):
                continue
            visited.add(resolved)
            with resolved.open("rb") as source:
                contents = source.read(128 * 1024 + 1)
            if len(contents) > 128 * 1024:
                continue
            config_count += 1
            rows.extend(parse_nginx(contents.decode("utf-8", errors="replace"), path.name))
        except (OSError, RuntimeError, ValueError):
            continue
        if len(rows) >= MAX_DISCOVERED:
            return rows[:MAX_DISCOVERED], "partial"
    return rows, "available" if config_count else "unavailable"


def make_agent_snapshot(docker_path, podman_path):
    rows, sources = [], []
    for origin, path in (("docker", docker_path), ("podman", podman_path)):
        if path:
            discovered, status = read_engine(path, origin)
            rows.extend(discovered)
        else:
            status = "disabled"
        sources.append({"name": origin, "status": status})
    payload = {"schema": 1, "timestamp": int(time.time()), "inventory": rows[:MAX_DISCOVERED],
               "sources": sources}
    # Do not exceed the bound accepted by the web process.
    while len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > MAX_SNAPSHOT - 4096:
        payload["inventory"].pop()
        payload["sources"] = [{"name": src["name"], "status": "partial" if src["status"] == "available"
                              else src["status"]} for src in sources]
    return payload


def _agent_permissions(info):
    return info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022


def _read_agent(path):
    """Only consume local snapshots protected from writes by other principals."""
    path = Path(path)
    try:
        if not path.is_absolute():
            raise ValueError
        # An untrusted writable parent can replace a trusted regular file.
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or not _agent_permissions(info):
                raise ValueError
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or not _agent_permissions(info) or info.st_size > MAX_SNAPSHOT:
                raise ValueError
            raw = stream.read(MAX_SNAPSHOT + 1)
        if len(raw) > MAX_SNAPSHOT:
            raise ValueError
        data = json.loads(raw)
        timestamp = data.get("timestamp")
        if data.get("schema") != 1 or type(timestamp) is not int or timestamp > time.time() + 60:
            raise ValueError
        stale = timestamp < time.time() - 900
        if stale:
            return [], [{"name": name, "status": "stale", "checked_at": timestamp}
                        for name in ("docker", "podman")]
        origins = {"docker", "podman"}
        sources = {row["name"]: row["status"] for row in data["sources"]
                   if row["name"] in origins and row["status"] in ("available", "unavailable", "partial", "disabled")}
        rows = [row for row in data["inventory"][:MAX_DISCOVERED] if row["origin"] in sources
                and row["origin"] in origins and SERVICE_ID.fullmatch(row["service_id"])
                and row["service_id"].startswith(row["origin"] + ".")
                and isinstance(row["endpoints"], list)]
        return rows, [{"name": name, "status": sources.get(name, "unavailable"), "checked_at": timestamp}
                      for name in ("docker", "podman")]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return [], [{"name": name, "status": "unavailable"} for name in ("docker", "podman")]


def _matches_listener(left, right):
    if left["port"] != right["port"] or left["protocol"] != right["protocol"]:
        return False
    # A wildcard and a specific bind may overlap. IPv4 and IPv6 dual-stack
    # depends on OS options. The result is a possible conflict, never a proof.
    return left["host"] == right["host"] or _is_wildcard(left["host"]) or _is_wildcard(right["host"])


def reconcile_inventory(services, host):
    """Join a simple loopback proxy to a matching published port, never the container port."""
    by_port = {}
    for row in services:
        if row["origin"] not in ("docker", "podman") or row["status"] != "running":
            continue
        for ep in row["endpoints"]:
            if ep["port"] and ep["protocol"] == "tcp" and (_is_loopback(ep["host"]) or _is_wildcard(ep["host"])):
                by_port.setdefault(ep["port"], {})[row["service_id"]] = row
    merged = set()
    for row in services:
        for ep in row["endpoints"]:
            if not ep["url"] and ep["port"] and ep.get("scheme") and not _is_loopback(ep["host"]):
                ep["url"] = _url_for(ep["scheme"], host if _is_wildcard(ep["host"]) else ep["host"],
                                     ep["port"], ep.get("path", "/"))
            if ep["url"] and _is_loopback(urlsplit(ep["url"]).hostname or "") and not _is_loopback(host):
                ep["url"] = ""
        url = row["url"]
        if url and _is_loopback(urlsplit(url).hostname or "") and not _is_loopback(host):
            url = ""
        row["url"] = url or next((ep["url"] for ep in row["endpoints"] if ep["url"]), "")
        if row["url"] and row["confidence"] == "low":
            row["confidence"] = "medium"
        if row["origin"] == "nginx" and row.get("upstream_port"):
            options = by_port.get(row["upstream_port"], {})
            if len(options) == 1:
                container = next(iter(options.values()))
                for ep in row["endpoints"]:
                    if ep not in container["endpoints"] and len(container["endpoints"]) < MAX_ENDPOINTS:
                        container["endpoints"].append(ep)
                if row["url"]:
                    container["url"] = row["url"]
                    container["confidence"] = "high"
                if "Proxy Nginx associado pela porta publicada" not in container["evidence"]:
                    container["evidence"].append("Proxy Nginx associado pela porta publicada")
                merged.add(row["service_id"])
    # An observed socket can corroborate an engine/Nginx binding. It is
    # not a competing service. Conflicts are only noted across inventories
    # of separate containers with overlapping published bindings.
    active_bindings = {}
    for row in services:
        row.pop("upstream_port", None)
        if row["origin"] not in ("docker", "podman") or row["status"] == "stopped":
            continue
        for ep in row["endpoints"]:
            if ep["port"] and "path" not in ep:
                active_bindings.setdefault((ep["protocol"], ep["port"]), []).append((row, ep))
    for members in active_bindings.values():
        for i, (row, ep) in enumerate(members):
            for other, other_ep in members[i + 1:]:
                if row["service_id"] != other["service_id"] and _matches_listener(ep, other_ep):
                    for item in (row, other):
                        item["conflict"] = True
    return [row for row in services if row["service_id"] not in merged]


def _windows_listeners():
    # Fixed, local-only queries. Exclude connections, remote peers and command lines.
    system = os.environ.get("SystemRoot")
    if not system:
        return None
    powershell = Path(system) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = """
    $ErrorActionPreference='Stop'
    $names=@{}
    Get-Process | ForEach-Object { $names[$_.Id]=$_.ProcessName }
    function Write-LocalListener($kind, $entry) {
        $name=$names[[int]$entry.OwningProcess]
        if ($name -notmatch '^[A-Za-z0-9_.@-]{1,80}$') { $name='' }
        $local=$entry.LocalAddress.Split('%')[0]
        $port=$entry.LocalPort
        Write-Output "$kind 0 0 [$local]:$port *:* users:((`"$name`"))"
    }
    Get-NetTCPConnection -State Listen | ForEach-Object { Write-LocalListener 'tcp LISTEN' $_ }
    Get-NetUDPEndpoint | ForEach-Object { Write-LocalListener 'udp UNCONN' $_ }
    """
    try:
        result = subprocess.run([str(powershell), "-NonInteractive", "-NoProfile", "-Command", script],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=8, check=True)
        if len(result.stdout) <= MAX_SNAPSHOT:
            return result.stdout.decode("ascii", errors="replace")
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def interface_addresses(fallback):
    """Active IPv4 addresses on this host, without contacting discovered services."""
    values = []
    if sys.platform.startswith("linux"):
        raw = _command("ip", "-j", "-4", "address", "show", "up")
        try:
            values = [entry["local"] for nic in json.loads(raw or "[]")
                      for entry in nic["addr_info"] if entry.get("scope") == "global"]
        except (KeyError, ValueError, AttributeError, TypeError):
            pass
    result = []
    for value in values or fallback():
        try:
            ip = ipaddress.IPv4Address(value)
        except ValueError:
            continue
        if not (ip.is_loopback or ip.is_multicast or ip.is_link_local or ip.is_unspecified) and str(ip) not in result:
            result.append(str(ip))
    return result[:16]


def collect(host):
    if not sys.platform.startswith("linux"):
        sources = [{"name": name, "status": "unsupported"} for name in ("docker", "podman", "systemd", "nginx")]
        if sys.platform == "win32":
            listeners = _windows_listeners()
            sources.append({"name": "socket", "status": "available" if listeners is not None else "unavailable"})
            return parse_sockets(listeners or ""), sources
        return [], sources + [{"name": "socket", "status": "unsupported"}]
    path = os.environ.get("SURVIVAL_DISCOVERY_FILE")
    if path is None:
        path = SCHEDULED_FILE if Path(SCHEDULED_FILE).is_file() else AGENT_FILE
    rows, sources = _read_agent(path)
    units = _command("systemctl", "list-units", "--type=service,socket", "--all", "--plain",
                     "--no-legend", "--no-pager")
    sockets = _command("ss", "-H", "-lntup")
    nginx, nginx_status = _read_nginx()
    # Keep routes and listeners ahead of inactive units on hosts with many services.
    rows.extend(nginx)
    rows.extend(parse_sockets(sockets) if sockets is not None else [])
    rows.extend(parse_systemd(units) if units is not None else [])
    sources.extend(({"name": "systemd", "status": "available" if units is not None else "unavailable"},
                    {"name": "socket", "status": "available" if sockets is not None else "unavailable"},
                    {"name": "nginx", "status": nginx_status}))
    return reconcile_inventory(rows, host)[:MAX_DISCOVERED], sources


def _audit(con, username, action, detail=""):
    con.execute("INSERT INTO audit(ts,username,action,detail) VALUES (?,?,?,?)",
                (int(time.time()), username, action, detail[:120]))


def _inventory(con):
    row = con.execute("SELECT scanned_at,payload FROM ruby_discovery_state WHERE singleton=1").fetchone()
    if row is None:
        return 0, [], [], []
    inventory = json.loads(row["payload"])
    return row["scanned_at"], inventory["inventory"], inventory["sources"], inventory.get("addresses", [])


def _apps(con, user, is_admin, checked_at, inventory):
    services = {item["service_id"]: item for item in inventory}
    acl = {}
    for row in con.execute("SELECT app_id,username FROM ruby_app_acl ORDER BY username"):
        acl.setdefault(row["app_id"], []).append(row["username"])
    results = []
    for row in con.execute("""SELECT a.*, COALESCE(p.favorite,0) AS favorite,
                                     COALESCE(p.hidden,0) AS hidden FROM ruby_apps a
        LEFT JOIN ruby_app_prefs p ON p.app_id=a.id AND p.username=?
        ORDER BY a.position, a.name COLLATE NOCASE, a.id""", (user,)):
        users = acl.get(row["id"], [])
        if row["restricted"] and user not in users and not is_admin:
            continue
        candidate = services.get(row["service_id"], {})
        results.append({**{name: row[name] for name in ("id", "name", "url", "description",
                        "icon", "category", "alternate_url", "service_id", "open_mode")},
                        "order": row["position"], "hidden": bool(row["hidden"]),
                        "favorite": bool(row["favorite"]), "users": users if is_admin else [],
                        "restricted": bool(row["restricted"]),
                        "origin": row["service_id"].split(".")[0] if row["service_id"] else "manual",
                        "status": candidate.get("status", "unknown"),
                        "checked_at": checked_at if candidate else 0,
                        "endpoints": candidate.get("endpoints", []) if is_admin else []})
    return results


def _snapshot(con, user, is_admin):
    checked_at, inventory, sources, addresses = _inventory(con)
    apps = _apps(con, user, is_admin, checked_at, inventory)
    stale = bool(checked_at and time.time() - checked_at > 900)
    if not is_admin:
        return {"apps": apps, "proposals": [], "inventory": [], "sources": [], "scanned_at": checked_at, "stale": stale}
    ignored = {row[0] for row in con.execute("SELECT service_id FROM ruby_discovery_ignore")}
    linked = {row["service_id"]: row for row in con.execute(
        "SELECT id,service_id,url,approved_url FROM ruby_apps WHERE service_id <> ''")}
    manual_urls = set()
    for app in apps:
        manual_urls.update((app["url"], app["alternate_url"]))
    for item in inventory:
        identifier = item["service_id"]
        app = linked.get(identifier)
        item["ignored"] = identifier in ignored
        item["app_id"] = app["id"] if app else None
    proposals = []
    seen_urls = set()
    for item in inventory:
        identifier, url = item["service_id"], item["url"]
        if identifier in ignored:
            continue
        app = linked.get(identifier)
        if app and url and url not in (app["url"], app["approved_url"]):
            proposals.append({**item, "id": app["id"], "reason": "Novo endereço detectado. O atalho atual foi preservado."})
        elif not app and (not url or url not in manual_urls | seen_urls):
            proposals.append({**item, "reason": "Endereço declarado. Confirme antes de adicionar." if url
                              else "Sem endereço web confirmado. Informe um endereço manualmente se houver interface."})
            if url:
                seen_urls.add(url)
    # Web suggestions first. Other evidence remains visible in the inventory.
    proposals.sort(key=lambda row: (not bool(row["url"]), row["name"].casefold()))
    return {"apps": apps, "proposals": proposals, "inventory": inventory,
            "sources": sources, "scanned_at": checked_at, "stale": stale,
            "addresses": addresses, "policy": policy(con)}


def _lookup_app(con, identifier):
    if not isinstance(identifier, str) or not SHORTCUT_ID.fullmatch(identifier):
        raise ValueError("Atalho inválido")
    row = con.execute("SELECT * FROM ruby_apps WHERE id=?", (identifier,)).fetchone()
    if not row:
        raise ValueError("Atalho inexistente")
    return row


def _strict_text(value, maximum):
    if type(value) is not str or len(value) > maximum or (value and not value.isprintable()):
        raise ValueError("Texto inválido para o atalho")
    return value.strip()


def _bool(body, key):
    value = body.get(key)
    if type(value) is not bool:
        raise ValueError("Preferência inválida")
    return value


def _prefs(con, identifier, user, key, value):
    # Only fixed identifiers can reach SQL below.
    if key == "favorite":
        sql = """INSERT INTO ruby_app_prefs(app_id,username,favorite) VALUES (?,?,?)
            ON CONFLICT(app_id,username) DO UPDATE SET favorite=excluded.favorite"""
    else:
        sql = """INSERT INTO ruby_app_prefs(app_id,username,hidden) VALUES (?,?,?)
            ON CONFLICT(app_id,username) DO UPDATE SET hidden=excluded.hidden"""
    con.execute(sql, (identifier, user, int(value)))
    con.execute("DELETE FROM ruby_app_prefs WHERE app_id=? AND username=? AND favorite=0 AND hidden=0",
                (identifier, user))


def _save(con, user, body, duplicate=False):
    existing = _lookup_app(con, body["id"]) if "id" in body and body["id"] is not None else None
    if duplicate and existing is None:
        raise ValueError("Escolha o atalho a duplicar")
    previous = dict(existing) if existing is not None else {}
    service = body.get("service_id", previous.get("service_id", "")) if not duplicate else ""
    candidate = None
    if not isinstance(service, str) or (service and not SERVICE_ID.fullmatch(service)):
        raise ValueError("Serviço inválido")
    if service:
        candidate = next((entry for entry in _inventory(con)[1] if entry["service_id"] == service), None)
        if not candidate and service != previous.get("service_id"):
            raise ValueError("O serviço precisa constar no inventário")
        already = con.execute("SELECT id FROM ruby_apps WHERE service_id=?", (service,)).fetchone()
        if already and already["id"] != previous.get("id"):
            raise ValueError("Este serviço já tem um atalho")
    defaults = {"name": "", "description": "", "category": "Serviços", "icon": "app",
                "url": "", "alternate_url": "", "open_mode": "new"}
    values = defaults | (candidate or {}) | previous | body
    name = _strict_text(values["name"], 80)
    url = normalized_url(values["url"])
    if not name or not url:
        raise ValueError("Informe um nome e um endereço HTTP ou HTTPS. Não use credenciais ou parâmetros.")
    alternate = normalized_url(values["alternate_url"]) if values["alternate_url"] else ""
    if values["alternate_url"] and not alternate:
        raise ValueError("Endereço alternativo inválido")
    description = _strict_text(values["description"], 300)
    category = _strict_text(values["category"], 48) or "Serviços"
    icon = values["icon"]
    if not existing and not candidate and "icon" not in body:
        icon = service_icon(name) or icon
    mode = values["open_mode"]
    if not isinstance(icon, str) or not SLUG.fullmatch(icon) or mode not in ("new", "same"):
        raise ValueError("Ícone ou abertura inválidos")
    if icon not in ICONS:
        raise ValueError("Selecione um ícone do catálogo local")

    members = None
    restricted = previous.get("restricted", 0)
    if "users" in body:
        members = body["users"]
        if not isinstance(members, list) or len(members) > 100 or any(
            not isinstance(member, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", member)
            or con.execute("SELECT 1 FROM users WHERE username=?", (member,)).fetchone() is None
            for member in members
        ) or len(set(members)) != len(members):
            raise ValueError("Selecione contas existentes para restringir a visibilidade")
        restricted = int(bool(members) or bool(restricted))
    if "restricted" in body and _bool(body, "restricted"):
        restricted = 1
    elif "restricted" in body and not members and restricted:
        members, restricted = [], 0
    # Preserve grants when duplicating a restricted shortcut, including a revoked last grant.
    if duplicate and members is None:
        members = [row[0] for row in con.execute("SELECT username FROM ruby_app_acl WHERE app_id=?", (existing["id"],))]

    if existing is not None and not duplicate:
        identifier = existing["id"]
        position = existing["position"]
    else:
        count, position = con.execute("SELECT COUNT(*), COALESCE(MAX(position), -1) + 1 FROM ruby_apps").fetchone()
        if count >= MAX_APPS:
            raise ValueError("Limite de atalhos atingido")
        identifier = uuid.uuid4().hex
    approved = previous.get("approved_url", "") if service == previous.get("service_id") else ""
    if candidate and ("service_id" in body or url == candidate["url"]):
        # A custom URL approved while reviewing a detection should not prompt
        # again on every scan. A subsequent change to discovered data will.
        approved = candidate["url"]
    con.execute("""INSERT INTO ruby_apps (
        id,service_id,name,description,url,alternate_url,category,icon,open_mode,position,restricted,approved_url)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
        service_id=excluded.service_id,name=excluded.name,description=excluded.description,url=excluded.url,
        alternate_url=excluded.alternate_url,category=excluded.category,icon=excluded.icon,
        open_mode=excluded.open_mode,restricted=excluded.restricted,approved_url=excluded.approved_url""",
        (identifier, service, name, description, url, alternate, category, icon, mode, position, restricted, approved))
    if members is not None:
        con.execute("DELETE FROM ruby_app_acl WHERE app_id=?", (identifier,))
        con.executemany("INSERT INTO ruby_app_acl(app_id,username) VALUES (?,?)",
                        [(identifier, member) for member in members])
    if service:
        con.execute("DELETE FROM ruby_discovery_ignore WHERE service_id=?", (service,))
    if previous.get("service_id") and previous["service_id"] != service and not duplicate:
        con.execute("INSERT OR IGNORE INTO ruby_discovery_ignore VALUES (?)", (previous["service_id"],))
    for key in ("favorite", "hidden"):
        if key in body:
            _prefs(con, identifier, user, key, _bool(body, key))
    _audit(con, user, "app_duplicate" if duplicate else "app_update" if existing else "app_create", identifier)
    return identifier


def _mutate(con, user, is_admin, action, body):
    if action in ("favorite", "hide"):
        row = _lookup_app(con, body.get("id"))
        if row["restricted"] and not is_admin and not con.execute(
            "SELECT 1 FROM ruby_app_acl WHERE app_id=? AND username=?", (row["id"], user)
        ).fetchone():
            raise ValueError("Atalho inexistente")
        key = "favorite" if action == "favorite" else "hidden"
        _prefs(con, row["id"], user, key, _bool(body, key))
        return
    if action in ("save", "duplicate"):
        return _save(con, user, body, action == "duplicate")
    if action == "remove":
        row = _lookup_app(con, body.get("id"))
        identifier, service = row["id"], row["service_id"]
        if service:
            con.execute("INSERT OR IGNORE INTO ruby_discovery_ignore VALUES (?)", (service,))
        con.execute("DELETE FROM ruby_app_prefs WHERE app_id=?", (identifier,))
        con.execute("DELETE FROM ruby_app_acl WHERE app_id=?", (identifier,))
        con.execute("DELETE FROM ruby_apps WHERE id=?", (identifier,))
        _audit(con, user, "app_remove", identifier)
        return
    if action in ("ignore", "unignore"):
        service = body.get("service_id")
        if not isinstance(service, str) or not SERVICE_ID.fullmatch(service):
            raise ValueError("Serviço inválido")
        if action == "ignore":
            known = con.execute("SELECT 1 FROM ruby_apps WHERE service_id=?", (service,)).fetchone()
            if not known and not any(row["service_id"] == service for row in _inventory(con)[1]):
                raise ValueError("Serviço inexistente no inventário")
            con.execute("INSERT OR IGNORE INTO ruby_discovery_ignore VALUES (?)", (service,))
        else:
            con.execute("DELETE FROM ruby_discovery_ignore WHERE service_id=?", (service,))
        _audit(con, user, "app_" + action, service)
        return
    if action == "reorder":
        ids = body.get("ids")
        if not isinstance(ids, list) or len(ids) > MAX_APPS or any(
            not isinstance(identifier, str) or not SHORTCUT_ID.fullmatch(identifier) for identifier in ids
        ) or len(set(ids)) != len(ids):
            raise ValueError("Ordem de atalhos inválida")
        current = [row[0] for row in con.execute("SELECT id FROM ruby_apps ORDER BY position, id")]
        selected = set(ids)
        if selected.difference(current):
            raise ValueError("A lista de atalhos mudou. Atualize e tente novamente.")
        sequence = iter(ids)
        con.executemany("UPDATE ruby_apps SET position=? WHERE id=?",
                        [(index, next(sequence) if identifier in selected else identifier)
                         for index, identifier in enumerate(current)])
        _audit(con, user, "app_reorder", str(len(ids)))
        return
    raise ValueError("Operação de aplicativos desconhecida")


INTERVALS = (120, 300, 900, 1800, 3600)


def policy(con):
    row = con.execute("SELECT * FROM ruby_discovery_policy WHERE singleton=1").fetchone()
    return {"enabled": bool(row["enabled"]), "interval_seconds": row["interval_seconds"],
            "next_due": row["last_attempt"] + row["interval_seconds"] if row["enabled"] and row["last_attempt"] else 0,
            "failed": bool(row["failed"])}


def refresh(con, host, addresses, user=None, allowed=None):
    if not SCAN_LOCK.acquire(blocking=False):
        raise ValueError("Já há uma descoberta de serviços em andamento")
    try:
        inventory, sources = collect(host)
        payload = json.dumps({"inventory": inventory, "sources": sources, "addresses": addresses}, ensure_ascii=False)
        checked_at = int(time.time())
        if not con.in_transaction:
            con.execute("BEGIN IMMEDIATE")
        if allowed is not None and not allowed():
            return
        con.execute("""INSERT INTO ruby_discovery_state(singleton,scanned_at,payload) VALUES(1,?,?)
                    ON CONFLICT(singleton) DO UPDATE SET scanned_at=excluded.scanned_at,payload=excluded.payload""",
                    (checked_at, payload))
        con.execute("UPDATE ruby_discovery_policy SET last_attempt=?,failed=0", (checked_at,))
        if user:
            _audit(con, user, "app_scan", str(len(inventory)))
    finally:
        SCAN_LOCK.release()


def handle(data, con, user, is_admin, action, body):
    """Caller provides an authenticated session, checks CSRF and commits on success."""
    if action == "snapshot":
        return _snapshot(con, user, is_admin)
    if not is_admin and action not in ("favorite", "hide"):
        raise PermissionError("Somente administradores")
    if not isinstance(body, dict):
        raise ValueError("Envie parâmetros de aplicativos em JSON")
    if action == "scan":
        host = body.get("host", "")
        host = host_name(host) if host else ""
        if body.get("host") and not host:
            raise ValueError("Endereço do portal inválido para a descoberta")
        refresh(con, host, body.get("addresses", []), user)
        return _snapshot(con, user, is_admin)
    if not con.in_transaction:
        con.execute("BEGIN IMMEDIATE")
    if action == "policy":
        interval = body.get("interval_seconds")
        if (set(body) != {"enabled", "interval_seconds"} or type(body["enabled"]) is not bool
                or type(interval) is not int or interval not in INTERVALS):
            raise ValueError("Escolha um intervalo válido para a descoberta.")
        con.execute("""UPDATE ruby_discovery_policy SET enabled=?,interval_seconds=?,
            last_attempt=CASE WHEN enabled=0 THEN 0 ELSE last_attempt END,failed=0""", (body["enabled"], interval))
        _audit(con, user, "app_policy", str(interval) if body["enabled"] else "off")
        return _snapshot(con, user, is_admin)
    identifier = _mutate(con, user, is_admin, action, body)
    return _snapshot(con, user, is_admin) | ({"id": identifier} if identifier else {})


def publish_snapshot(snapshot):
    """Atomic publication inside the private directory prepared by systemd."""
    target = Path(SCHEDULED_FILE)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
        temporary.chmod(0o640)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Publica inventário mínimo dos containers locais em JSON")
    parser.add_argument("--docker-socket", default="/run/docker.sock")
    parser.add_argument("--podman-socket", default="")
    parser.add_argument("--publish", action="store_true", help="Publica no diretório reservado do timer systemd")
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        parser.error("O coletor de sockets locais requer Linux")
    snapshot = make_agent_snapshot(args.docker_socket, args.podman_socket)
    if args.publish:
        publish_snapshot(snapshot)
        return
    json.dump(snapshot, sys.stdout, ensure_ascii=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
