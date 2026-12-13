"""Read local Survival timers. Mutations run only in the socket-activated helper."""
import contextlib
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
from zoneinfo import ZoneInfo


SOCKET = "/run/survival-timers.sock"
UNITS = Path("/etc/systemd/system")
DROPIN = "99-survival-portal.conf"
MARK = "# Survival Server - timers v1\n"
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
# Fixed unit names and shortest permitted intervals, in seconds.
LIMITS = {
    "survival-backup.timer": 3600, "survival-kiwix-refresh.timer": 60,
    "survival-ntfy-alerts.timer": 30, "survival-ruby-status.timer": 15,
    "survival-ruby4-backup.timer": 3600, "survival-ruby4-check.timer": 3600,
    "survival-ruby4-inventory.timer": 300, "survival-ruby4-ops.timer": 30,
    "survival-ruby4-smart.timer": 300, "survival-discovery.timer": 60,
}
ACTIONS = {"start", "stop", "enable", "disable", "save", "reset"}


class Conflict(ValueError):
    pass


class Unavailable(RuntimeError):
    pass


def _ctl(*args):
    result = subprocess.run(
        ["/usr/bin/systemctl", "--no-pager", "--no-ask-password", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=8,
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "SYSTEMD_COLORS": "0"},
    )
    if result.returncode:
        raise Unavailable("O systemd não concluiu a operação. Confira o serviço no servidor.")
    return result.stdout


def _seconds(value):
    m = re.fullmatch(r"(\d+)(s|sec|min|m|h|d)?", value)
    if not m:
        raise ValueError("Tempo não suportado")
    return int(m[1]) * {"s": 1, "sec": 1, "min": 60, "m": 60, "h": 3600, "d": 86400, None: 1}[m[2]]


def parse_schedule(text):
    """Interpret the simple schedules used by the server, including systemd list resets."""
    triggers = []
    options = {}
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("["):
            section = line
        if section != "[Timer]" or not line or line.startswith(("#", ";")) or "=" not in line:
            continue
        key, val = map(str.strip, line.split("=", 1))
        if key.startswith("On"):
            if not val:
                triggers.clear()
            else:
                triggers.append((key, val))
        else:
            options[key] = val
    common = {"jitter": _seconds(options.get("RandomizedDelaySec") or "0"),
              "accuracy": _seconds(options.get("AccuracySec") or "60"),
              "persistent": options.get("Persistent", "").lower() in ("true", "1", "yes", "on")}
    if len(triggers) == 1 and triggers[0][0] == "OnCalendar":
        match = re.fullmatch(r"(?:(Mon|Tue|Wed|Thu|Fri|Sat|Sun) )?\*-\*-\* (\d\d:\d\d)(?::00)?", triggers[0][1])
        if match:
            return dict(common, kind="calendar", day=match[1] or "", **{"time": match[2]})
    fields = dict(triggers)
    for key in ("OnUnitActiveSec", "OnUnitInactiveSec"):
        if len(triggers) == len(fields) and set(fields) == {key, "OnBootSec"}:
            return dict(common, kind="interval", boot=_seconds(fields["OnBootSec"]),
                        interval=_seconds(fields[key]), after_end=key == "OnUnitInactiveSec")
    raise ValueError("Agenda personalizada")


def _number(data, key, minimum, maximum):
    n = data.get(key)
    if type(n) is not int or not minimum <= n <= maximum:
        raise ValueError(f"Tempo inválido. Use de {minimum} a {maximum} segundos.")
    return n


def render(unit, name, data):
    if not isinstance(name, str) or not re.fullmatch(r"[\w .,:+()/-]{1,80}", name) or not name.strip():
        raise ValueError("Use até 80 caracteres no nome, sem quebras de linha ou símbolos especiais.")
    if not isinstance(data, dict) or type(data.get("persistent")) is not bool:
        raise ValueError("Agenda inválida.")
    keys = {"kind", "jitter", "accuracy", "persistent"}
    lines = [MARK.rstrip(), "[Unit]", "Description=" + name.strip(), "", "[Timer]", "OnCalendar="]
    if data.get("kind") == "calendar":
        keys.update(("day", "time"))
        day, clock = data.get("day"), data.get("time")
        if day not in ("", *DAYS) or not isinstance(clock, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", clock, re.ASCII):
            raise ValueError("Confira o dia e o horário.")
        lines.append("OnCalendar=" + (day + " " if day else "") + "*-*-* " + clock + ":00")
    elif data.get("kind") == "interval" and type(data.get("after_end")) is bool:
        keys.update(("interval", "boot", "after_end"))
        interval = _number(data, "interval", LIMITS[unit], 2592000)
        boot = _number(data, "boot", 1, 2592000)
        event = "OnUnitInactiveSec" if data["after_end"] else "OnUnitActiveSec"
        lines.extend([f"OnBootSec={boot}s", f"{event}={interval}s"])
    else:
        raise ValueError("Periodicidade inválida.")
    if set(data) != keys:
        raise ValueError("Campos de agenda inválidos.")
    lines.extend(["Persistent=" + ("true" if data["persistent"] else "false"),
                  "RandomizedDelaySec=%ds" % _number(data, "jitter", 0, 86400),
                  "AccuracySec=%ds" % _number(data, "accuracy", 1, 3600)])
    return "\n".join(lines) + "\n"


def _overlay(unit):
    return UNITS / (unit + ".d") / DROPIN


def _own_file(path):
    if path.parent.is_symlink() or path.is_symlink():
        raise Conflict("O diretório ou ajuste é um link. Revise no servidor.")
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 2048:
        raise Conflict("Já existe um ajuste externo nesse caminho.")
    old = path.read_text(encoding="utf-8")
    if not old.startswith(MARK):
        raise Conflict("O arquivo de ajuste não pertence ao portal.")
    return old


def _system_zone():
    # systemd uses the host timezone even when the portal has its own TZ.
    try:
        with Path("/etc/localtime").open("rb") as source:
            return ZoneInfo.from_file(source)
    except (OSError, ValueError):
        return timezone.utc


def _rows(units):
    props = ("Id,LoadState,ActiveState,UnitFileState,Description,Triggers,LastTriggerUSec,"
             "NextElapseUSecRealtime,NextElapseUSecMonotonic,NeedDaemonReload")
    output = _ctl("show", "--property=" + props, *units)
    rows = []
    for block in output.strip().split("\n\n"):
        values = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        unit = values.get("Id")
        if unit not in units or unit not in LIMITS or values.get("LoadState") != "loaded":
            continue
        service = unit[:-6] + ".service"
        if values.get("Triggers", "").split() != [service]:
            continue
        text = _ctl("cat", unit)
        active = values.get("ActiveState")
        state = values.get("UnitFileState")
        try:
            schedule = parse_schedule(text)
        except ValueError:
            schedule = None
        revision = hashlib.sha256(json.dumps([unit, text, active, state]).encode()).hexdigest()
        last = values.get("LastTriggerUSec", "")
        upcoming = values.get("NextElapseUSecRealtime", "")
        if active == "active" and not upcoming:
            # Monotonic timestamps use the time since boot, not the wall clock.
            raw = values.get("NextElapseUSecMonotonic", "")
            parts = re.findall(r"(\d+(?:\.\d+)?)(min|ms|us|d|h|s)\b", raw)
            if parts and re.sub(r"\d+(?:\.\d+)?(?:min|ms|us|d|h|s)\b", "", raw).strip() == "":
                scale = {"d":86400, "h":3600, "min":60, "s":1, "ms":.001, "us":.000001}
                remaining = sum(float(n) * scale[s] for n, s in parts) - time.monotonic()
                if 0 < remaining < 4000000:
                    due = datetime.fromtimestamp(time.time() + remaining, _system_zone())
                    upcoming = due.strftime("%Y-%m-%d %H:%M:%S %Z")
        rows.append(dict(unit=unit, name=values.get("Description") or unit, state=active,
                         enabled=state == "enabled", last=last, next=upcoming if active == "active" else "",
                         editable=state in ("enabled", "disabled") and values.get("NeedDaemonReload") != "yes",
                         revision=revision, schedule=schedule, minimum=LIMITS[unit], custom=_overlay(unit).exists()))
    return rows


def snapshot():
    result = dict(items=[], writable=False, zone=time.strftime("%Z"), notice="")
    if sys.platform != "linux" or not Path("/run/systemd/system").is_dir():
        result["notice"] = "Timers disponíveis no Linux com systemd. Abra o portal hospedado no Raspberry Pi."
        return result
    try:
        result["zone"] = datetime.now(_system_zone()).strftime("%Z (UTC%z)")
        result["items"] = _rows(LIMITS)
        result["writable"] = os.access(SOCKET, os.W_OK)
        if not result["writable"]:
            result["notice"] = "Somente leitura. Ative survival-timers.socket no servidor para permitir alterações."
        if not result["items"]:
            result["notice"] = "Nenhum timer compatível do Survival Server foi encontrado."
    except (Unavailable, OSError, subprocess.TimeoutExpired):
        result["notice"] = "O servidor não conseguiu consultar os timers do systemd."
    return result


def validate(action, data):
    if not isinstance(data, dict) or not isinstance(action, str) or action not in ACTIONS:
        raise ValueError("Ação de timer inválida.")
    unit = data.get("unit")
    fields = {"unit", "confirm", "revision"}
    if action == "save":
        fields.update(("name", "schedule"))
    if not isinstance(unit, str) or unit not in LIMITS or set(data) != fields or data.get("confirm") is not True:
        raise ValueError("Confirme a operação em um timer permitido.")
    if not isinstance(data["revision"], str) or not re.fullmatch("[a-f0-9]{64}", data["revision"]):
        raise ValueError("Revisão inválida.")
    if action == "save":
        return render(unit, data["name"], data["schedule"])


def _write(path, payload):
    if payload is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(mode=0o755, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())
            if hasattr(os, "fchmod"):
                os.fchmod(tmp.fileno(), 0o644)
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def apply(action, data):
    """Called only inside the locked systemd service, never by the HTTP handler."""
    proposed = validate(action, data)
    unit = data["unit"]
    rows = _rows([unit])
    if not rows or not rows[0]["editable"] or rows[0]["revision"] != data["revision"]:
        raise Conflict("O timer mudou ou está indisponível. Atualize a lista.")
    row = rows[0]
    if action in ("start", "stop", "enable", "disable"):
        args = ["--now"] if action in ("enable", "disable") else []
        _ctl(action, *args, unit)
        return
    path = _overlay(unit)
    old = _own_file(path)
    if action == "reset" and old is None:
        raise Conflict("Não há ajuste do portal para restaurar.")
    if action == "save" and row["schedule"] is None:
        raise Conflict("Esta agenda exige edição no servidor.")
    if proposed == old:
        return
    _write(path, proposed)
    try:
        _ctl("daemon-reload")
        if row["state"] == "active":
            _ctl("restart", unit)
        updated = _rows([unit])
        if not updated or (proposed and (updated[0]["schedule"] != data["schedule"]
                                       or updated[0]["name"] != data["name"].strip())):
            raise Unavailable("A configuração efetiva diverge do ajuste.")
    except Exception as exc:
        _write(path, old)
        _ctl("daemon-reload")
        if row["state"] == "active":
            _ctl("restart", unit)
        raise Unavailable("Falha ao aplicar. O ajuste anterior foi restaurado.") from exc


def request_change(action, data):
    validate(action, data)
    if sys.platform != "linux":
        raise Unavailable("Controle de timers disponível apenas no servidor Linux.")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(35)
            client.connect(SOCKET)
            client.sendall(json.dumps({"action":action, "data":data}, ensure_ascii=False).encode() + b"\n")
            with client.makefile("rb") as reader:
                response = json.loads(reader.readline(2048))
    except (OSError, ValueError) as exc:
        raise Unavailable("Controle indisponível. Confira o socket e atualize o estado do timer.") from exc
    if response.get("conflict"):
        raise Conflict(response["conflict"])
    if response.get("ok") is not True:
        raise Unavailable(response.get("error", "Falha no controle do timer."))


def serve():
    import fcntl
    with socket.socket(fileno=0) as conn:
        conn.settimeout(5)
        try:
            with conn.makefile("rb") as stream:
                msg = json.loads(stream.readline(4096))
            with open(__file__, "rb") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                apply(msg["action"], msg["data"])
            response = {"ok": True}
        except Conflict as exc:
            response = {"conflict": str(exc)}
        except Unavailable as exc:
            response = {"error": str(exc)}
        except (KeyError, TypeError, ValueError, OSError, subprocess.TimeoutExpired):
            response = {"error": "Operação rejeitada ou ocupada. Confira o estado antes de repetir."}
        with contextlib.suppress(OSError):
            conn.sendall(json.dumps(response).encode() + b"\n")


if __name__ == "__main__":
    serve()
