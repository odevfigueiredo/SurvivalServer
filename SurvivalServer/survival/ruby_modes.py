"""Ruby 5 server policies. Decisions apply only to operations owned by the Core."""
import json
import os
import platform
import re
import stat
import sys
import threading
import time
from pathlib import Path

MODE_FIELDS = {
    "monitor_seconds": (0, 300),
    "allow_plugin_downloads": bool,
    "allow_heavy_tasks": bool,
}
PRESETS = {
    "balanced": ("Equilibrado", 15, True, True),
    "standby": ("Standby", 0, True, False),
    "economy": ("Ultraeconômico", 0, False, False),
    "performance": ("Desempenho", 15, True, True),
    "media": ("Multimídia", 60, True, False),
    "offline": ("Sobrevivência offline", 120, False, True),
    "emergency": ("Emergência", 0, False, False),
    "maintenance": ("Manutenção", 15, True, True),
    "privacy": ("Privacidade", 120, False, True),
    "custom": ("Personalizado", 60, False, False),
}


def defaults(key):
    name, seconds, downloads, heavy = PRESETS[key]
    return {"name": name, "monitor_seconds": seconds, "allow_plugin_downloads": downloads,
            "allow_heavy_tasks": heavy}


def init_db(con):
    con.execute("""CREATE TABLE IF NOT EXISTS ruby_profile (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), active TEXT NOT NULL,
        previous TEXT NOT NULL, custom_json TEXT NOT NULL, revision INTEGER NOT NULL,
        changed INTEGER NOT NULL, previous_custom TEXT NOT NULL
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS ruby_preferences (
        username TEXT PRIMARY KEY, value TEXT NOT NULL
    )""")
    con.execute("""CREATE TRIGGER IF NOT EXISTS ruby_preferences_delete AFTER DELETE ON users
        BEGIN DELETE FROM ruby_preferences WHERE username=OLD.username; END""")
    raw = json.dumps(defaults("custom"))
    con.execute("INSERT OR IGNORE INTO ruby_profile VALUES (1, 'balanced', 'balanced', ?, 0, 0, ?)",
                (raw, raw))


def current(con):
    row = con.execute("SELECT * FROM ruby_profile WHERE singleton=1").fetchone()
    if row is None:
        return defaults("balanced")
    return json.loads(row["custom_json"]) if row["active"] == "custom" else defaults(row["active"])


def check_backup_allowed(con):
    # An independently scheduled adapter can open a database from before migration.
    if con.execute("SELECT 1 FROM sqlite_master WHERE name='ruby_profile' AND type='table'").fetchone():
        if not current(con)["allow_heavy_tasks"]:
            raise ValueError("A operação está pausada pelo modo ativo. Troque de modo para continuar.")


def _settings(con):
    row = con.execute("SELECT * FROM ruby_profile WHERE singleton=1").fetchone()
    choices = {key: defaults(key) for key in PRESETS}
    choices["custom"] = json.loads(row["custom_json"])
    return {"active": row["active"], "previous": row["previous"], "revision": row["revision"],
            "changed": row["changed"], "profiles": choices}


def _validate_custom(body):
    custom = body.get("rules")
    if not isinstance(custom, dict) or set(custom) != set(MODE_FIELDS):
        raise ValueError("Informe as três regras do modo personalizado.")
    seconds = custom["monitor_seconds"]
    if type(seconds) is not int or (seconds != 0 and not 15 <= seconds <= 300):
        raise ValueError("Use 0 para atualização manual ou um intervalo de 15 a 300 segundos.")
    if any(type(custom[key]) is not bool for key in ("allow_plugin_downloads", "allow_heavy_tasks")):
        raise ValueError("Regras inválidas.")
    return json.dumps({"name": PRESETS["custom"][0], **custom}, sort_keys=True)


def profiles(con, username, action, body):
    if action == "snapshot":
        return _settings(con)
    if action not in ("apply", "undo"):
        raise ValueError("Ação de perfil desconhecida.")
    if body.get("confirm") is not True or type(body.get("revision")) is not int:
        raise ValueError("Confirme a prévia antes de aplicar.")
    row = con.execute("SELECT * FROM ruby_profile WHERE singleton=1").fetchone()
    if body["revision"] != row["revision"]:
        raise ValueError("O perfil foi alterado em outro dispositivo. Recarregue a página.")
    key = row["previous"] if action == "undo" else body.get("profile")
    if not isinstance(key, str) or key not in PRESETS:
        raise ValueError("Perfil desconhecido.")
    raw = row["custom_json"]
    if action == "undo":
        raw = row["previous_custom"]
    elif key == "custom":
        raw = _validate_custom(body)
    if key == row["active"] and json.loads(raw) == json.loads(row["custom_json"]):
        return _settings(con)
    stamp = int(time.time())
    updated = con.execute("""UPDATE ruby_profile SET active=?, previous=?, custom_json=?,
        previous_custom=?, revision=revision+1, changed=? WHERE singleton=1 AND revision=?""",
        (key, row["active"], raw, row["custom_json"], stamp, body["revision"]))
    if updated.rowcount != 1:
        raise ValueError("O perfil foi alterado em outro dispositivo. Recarregue a página.")
    con.execute("INSERT INTO audit(ts,username,action,detail) VALUES (?,?,?,?)",
                (stamp, username, "ruby_profile_" + action, row["active"] + " → " + key))
    return _settings(con)


THEMES = ("ruby", "amoled", "graphite", "light", "forest", "midnight", "custom")
WIDGETS = ("memory", "temperature", "uptime", "storage", "backup", "cpu", "swap", "disk_io")
PERSONAL_DEFAULTS = {
    "theme": "ruby", "density": "normal", "icons": "medium", "font": "system",
    "animation": True, "layout": "grid", "sidebar": "collapsed", "wallpaper": "plain",
    "mobile_apps": "summary", "accent": "ruby", "widget_size": "normal", "widgets": ["memory", "storage", "backup"],
}


def preferences(con, username, action, body):
    if action == "snapshot":
        row = con.execute("SELECT value FROM ruby_preferences WHERE username=?", (username,)).fetchone()
        return {**PERSONAL_DEFAULTS, **json.loads(row["value"])} if row else PERSONAL_DEFAULTS.copy()
    if action != "save":
        raise ValueError("Ação de aparência desconhecida.")
    if "mobile_apps" not in body:
        body = {**body, "mobile_apps": preferences(con, username, "snapshot", {})["mobile_apps"]}
    options = {"mobile_apps": ("minimal", "summary", "expanded"), "theme": THEMES, "density": ("normal", "compact"), "icons": ("small", "medium", "large"),
               "font": ("system", "serif", "mono"), "layout": ("grid", "list"),
               "sidebar": ("expanded", "collapsed"), "wallpaper": ("plain", "contours", "pine", "nocturne", "dunes", "personal"),
               "accent": ("ruby", "mint", "blue", "amber"), "widget_size": ("normal", "wide")}
    if set(body) != set(PERSONAL_DEFAULTS):
        raise ValueError("Preferências incompletas.")
    widgets = body["widgets"]
    if (any(body[key] not in values for key, values in options.items()) or type(body["animation"]) is not bool
        or not isinstance(widgets, list) or len(widgets) > len(WIDGETS)
        or any(widget not in WIDGETS for widget in widgets) or len(set(widgets)) != len(widgets)):
        raise ValueError("Preferências inválidas.")
    con.execute("""INSERT INTO ruby_preferences(username,value) VALUES (?,?)
        ON CONFLICT(username) DO UPDATE SET value=excluded.value""", (username, json.dumps(body)))
    return body


def _cached(path):
    try:
        with Path(path).open("rb") as source:
            raw = source.read(512 * 1024 + 1)
        if len(raw) > 512 * 1024:
            return {}
        obj = json.loads(raw)
        if not isinstance(obj, dict) or type(obj.get("timestamp")) not in (int, float):
            return {}
        return obj
    except (OSError, ValueError):
        return {}


class KernelTelemetry:
    """Samples kernel counters only. No device opens, SMART, mount or volume reads."""
    def __init__(self):
        self._lock = threading.Lock()
        self._clock = 0.0
        self._cpu = None
        self._disk = None
        self._last_io = None
        self._current = {}

    def sample(self):
        if not sys.platform.startswith("linux"):
            return {}
        with self._lock:
            now = time.monotonic()
            if now - self._clock < 10 and self._current:
                return self._current.copy()
            result = {"timestamp": int(time.time())}
            try:
                with open("/proc/stat", encoding="ascii") as source:
                    cpu = [int(field) for field in source.readline().split()[1:9]]
                if len(cpu) == 8:
                    counters = sum(cpu), cpu[3] + cpu[4]
                    if self._cpu:
                        elapsed = counters[0] - self._cpu[0]
                        idle = counters[1] - self._cpu[1]
                        if elapsed > 0 and 0 <= idle <= elapsed:
                            result["cpu_percent"] = round(100 * (1 - idle / elapsed))
                    self._cpu = counters
            except (OSError, ValueError):
                pass
            try:
                mem = {}
                with open("/proc/meminfo", encoding="ascii") as source:
                    for line in source:
                        name, _, value = line.partition(":")
                        if name in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                            mem[name] = int(value.split()[0]) * 1024
                result["ram"] = {"total": mem["MemTotal"], "available": mem["MemAvailable"]}
                result["swap"] = {"total": mem["SwapTotal"], "used": mem["SwapTotal"] - mem["SwapFree"]}
            except (OSError, ValueError, KeyError, IndexError):
                pass
            try:
                result["uptime"] = int(float(Path("/proc/uptime").read_text().split()[0]))
            except (OSError, ValueError, IndexError):
                pass
            try:
                sensor = Path("/sys/class/thermal/thermal_zone0/temp")
                value = int(sensor.read_text()) / 1000
                if -20 <= value <= 130:
                    result["temperature"] = value
            except (OSError, ValueError):
                pass
            result["disk_io"] = self._disk_sample(now)
            self._clock, self._current = now, result
            return result.copy()

    def _disk_sample(self, now):
        # The optional stable identifier is provisioned by the host administrator.
        stable = os.environ.get("SURVIVAL_RUBY_DISK_ID", "")
        if not re.fullmatch(r"/dev/disk/by-id/[a-zA-Z0-9_.:+-]{1,240}", stable):
            return None
        try:
            device = Path(stable).resolve(strict=True)
            if device.parent != Path("/dev") or not stat.S_ISBLK(device.stat().st_mode):
                return None
            syspath = Path("/sys/class/block") / device.name
            if (syspath / "partition").exists():
                return None
            fields = [int(item) for item in (syspath / "stat").read_text().split()]
            counters = (stable, fields[0] + fields[4], fields[8])
        except (OSError, IndexError, ValueError):
            return None
        before = self._disk
        if before is None or before[0] != stable or before[1] > counters[1]:
            self._last_io = None
        elif counters[1] > before[1] or counters[2]:
            self._last_io = now
        self._disk = counters
        return {"in_flight": counters[2], "idle_observed_seconds": (
            int(now - self._last_io) if self._last_io is not None else None),
            "power_state": "unknown"}

def dashboard(con, admin, telemetry=None):
    profile = _settings(con)
    result = {"profile": profile["profiles"][profile["active"]], "profile_id": profile["active"],
              "platform": platform.system(), "metrics": {}}
    if not admin:
        return result
    status = _cached(os.environ.get("SURVIVAL_RUBY_STATUS", "/run/survival-ruby/status.json"))
    ops = _cached(os.environ.get("SURVIVAL_RUBY_OPS", "/run/survival-ruby4/ops.json"))
    def select(snapshot, keys):
        if not snapshot:
            return {}
        stamp = snapshot["timestamp"]
        return {"timestamp": stamp, **{k: snapshot[k] for k in keys if k in snapshot}}
    result["metrics"] = select(status, ("ram", "memory", "temperature", "disk", "energy", "uptime"))
    result["operations"] = select(ops, ("disk_ok", "energy"))
    backup = ops.get("backup")
    if isinstance(backup, dict):
        state = backup.get("state", backup.get("status"))
        result["operations"]["backup"] = {
            "state": state if state in ("ok", "failed", "error", "running") else "unknown",
            "timestamp": backup.get("timestamp") if type(backup.get("timestamp")) is int else None,
        }
    result["kernel"] = telemetry.sample() if telemetry else {}
    return result;
