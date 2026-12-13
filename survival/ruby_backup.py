"""Backup Ruby 5. Run a pinned Backup Guardian CLI in a separate, unprivileged process."""
from __future__ import annotations

import argparse
import base64
import binascii
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

_ID = re.compile(r"\d{8}_\d{6}_[0-9a-f]{6}", re.ASCII)
_DIGEST = re.compile(r"[0-9a-f]{64}", re.ASCII)
_CONFIG = ("SURVIVAL_GUARDIAN_CLI", "SURVIVAL_GUARDIAN_SHA256", "SURVIVAL_GUARDIAN_VAULT")
_ARCA_MAX = 2 * 1024**2
_TIMEOUT = 3600
_SCHEMA = """
CREATE TABLE IF NOT EXISTS guardian_snapshots (
    id TEXT PRIMARY KEY, created_at INTEGER NOT NULL, encrypted INTEGER NOT NULL,
    verified_at INTEGER, volume TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'guardian'
);
CREATE TABLE IF NOT EXISTS guardian_history (
    key INTEGER PRIMARY KEY, ts INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
    status TEXT NOT NULL, snapshot_id TEXT
);
CREATE TABLE IF NOT EXISTS guardian_policy (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    enabled INTEGER NOT NULL, hour INTEGER NOT NULL, encrypted INTEGER NOT NULL,
    actor TEXT NOT NULL, last_day TEXT, actor_key TEXT
);
CREATE TABLE IF NOT EXISTS arca_archives (
    id TEXT PRIMARY KEY, actor TEXT NOT NULL, created_at INTEGER NOT NULL,
    size INTEGER NOT NULL, digest TEXT NOT NULL, volume TEXT NOT NULL
);
"""
# The real Guardian CLI prompts with getpass. Adapt that prompt in a child
# process so a configured key travels only by pipe. Never use getpass fallback.
_BRIDGE = """import getpass, runpy, sys
sys.argv = sys.argv[1:]
getpass.getpass = lambda *args, **kwargs: sys.stdin.readline().rstrip('\\n')
runpy.run_path(sys.argv[0], run_name='__main__')
"""


def _record(db, action, user, status, item=None):
    db.execute("INSERT INTO guardian_history(ts,actor,action,status,snapshot_id) VALUES(?,?,?,?,?)",
               (int(time.time()), user, action, status, item))
    db.execute("DELETE FROM guardian_history WHERE key <= (SELECT MAX(key)-200 FROM guardian_history)")


def _state(data, *, write=False):
    file = data / "ruby-backups.sqlite3"
    if not write and not file.exists():
        return None
    if file.exists() or file.is_symlink():
        _regular(file)
    # Create the administrative sidecar with restrictive permissions.
    if write:
        try:
            fd = os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
    db = sqlite3.connect(file if write else file.as_uri() + "?mode=ro", timeout=0, uri=not write)
    try:
        db.row_factory = sqlite3.Row
        if write:
            db.execute("PRAGMA busy_timeout=100")
            db.executescript(_SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            if not any(row["name"] == "kind" for row in db.execute("PRAGMA table_info(guardian_snapshots)")):
                db.execute("ALTER TABLE guardian_snapshots ADD COLUMN kind TEXT NOT NULL DEFAULT 'guardian'")
            if not any(row["name"] == "actor_key" for row in db.execute("PRAGMA table_info(guardian_policy)")):
                db.execute("ALTER TABLE guardian_policy ADD COLUMN actor_key TEXT")
        return db
    except Exception:
        db.close()
        raise


def _plain(raw):
    if not raw:
        raise ValueError("Configure o Backup Guardian no host")
    path = Path(raw)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("Configure caminhos absolutos, canônicos e sem redirecionamento")
    return path


def _info(path, kind):
    info = path.lstat()
    redirect = getattr(info, "st_reparse_tag", 0) & 0x20000000
    if redirect or not kind(info.st_mode) or path.resolve(strict=True) != path:
        raise ValueError("Local configurado inválido ou redirecionado")
    return info


def _regular(path):
    info = _info(path, stat.S_ISREG)
    if info.st_nlink != 1:
        raise ValueError("Arquivo compartilhado por hard links")
    return info


def _directory(path):
    return _info(path, stat.S_ISDIR)


def _overlap(a, b):
    return a.is_relative_to(b) or b.is_relative_to(a)


def _vault(data, variable=_CONFIG[2]):
    vault = _plain(os.environ.get(variable))
    info = _directory(vault)
    if _overlap(vault, data) or _overlap(vault, Path(__file__).resolve().parents[1]):
        raise ValueError("Use um cofre separado do código e dos dados ativos")
    if hasattr(os, "geteuid") and (os.geteuid() == 0 or info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise ValueError("Use conta de serviço sem privilégios e cofre privado (modo 0700)")
    return vault, info


def _volume(info):
    # Device number and directory identity block most accidental fallback
    # paths after unmount. Never claim that separate mount IDs mean redundancy.
    return f"{info.st_dev}:{info.st_ino}"


def _script(data, vault):
    cli = _plain(os.environ.get(_CONFIG[0]))
    expected = os.environ.get(_CONFIG[1], "").lower()
    info = _regular(cli)
    if (_overlap(cli, data) or _overlap(cli, vault) or cli.suffix.lower() != ".py"
            or info.st_size > 1024**2 or not _DIGEST.fullmatch(expected)):
        raise ValueError("Configure a CLI fora do cofre e dos dados, com o SHA-256 revisado")
    with cli.open("rb") as stream:
        raw = stream.read(1024**2 + 1)
    if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected):
        raise ValueError("O SHA-256 da CLI Backup Guardian mudou")
    return raw


def _key(data, vault):
    path = _plain(os.environ.get("SURVIVAL_GUARDIAN_KEY_FILE"))
    info = _regular(path)
    if _overlap(path, data) or _overlap(path, vault) or info.st_size > 1024:
        raise ValueError("Use uma chave privada fora do cofre e dos dados")
    if hasattr(os, "geteuid") and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise ValueError("Restrinja a chave à conta de serviço, com modo 0400 ou 0600")
    with path.open("rb") as stream:
        key = stream.read(1025).decode("utf-8").rstrip("\r\n")
    if not 12 <= len(key) <= 384 or any(ord(c) < 32 for c in key):
        raise ValueError("A chave deve ter uma única linha com pelo menos 12 caracteres")
    return key


def _guardian(scratch, script, command, *paths, key=None):
    cli = scratch / "backup_guardian.py"
    if not cli.exists():
        with cli.open("xb") as file:
            file.write(script)
    invocation = [sys.executable, "-I", "-X", "utf8"]
    if key is not None:
        invocation.extend(["-c", _BRIDGE])
    # Keep only system environment keys needed by the Python executable.
    env = {name: os.environ[name] for name in ("SYSTEMROOT", "WINDIR") if name in os.environ}
    env.update(TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch))
    child = subprocess.run([*invocation, str(cli), command, *map(str, paths)],
                           env=env, cwd=scratch, input=((key + "\n") * 2 if key is not None else ""),
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           encoding="utf-8", errors="replace", timeout=_TIMEOUT, check=False,
                           start_new_session=os.name == "posix")
    if child.returncode:
        if command == "verify":
            raise ValueError("A verificação do Backup Guardian falhou")
        raise ValueError("O Backup Guardian não concluiu a operação. Verifique a configuração no host")
    return child.stdout


def _folder(parent, name):
    path = parent / name
    path.mkdir(mode=0o700, exist_ok=True)
    _directory(path)
    return path


def _space(vault, size):
    if shutil.disk_usage(vault).free < size + 64 * 1024**2:
        raise ValueError("Espaço livre insuficiente para a operação e a reserva de 64 MiB")


def _new_id():
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + secrets.token_hex(3)


def _create(data, con, db, vault, info, encrypted):
    from server import backup_data

    if type(encrypted) is not bool:
        raise ValueError("Escolha um formato de backup")
    raw = _script(data, vault)
    key = _key(data, vault) if encrypted else None
    # Guardian forbids a snapshot source inside the vault.
    work = Path(tempfile.gettempdir()).resolve()
    if os.environ.get("SURVIVAL_GUARDIAN_SCRATCH"):
        work = _plain(os.environ["SURVIVAL_GUARDIAN_SCRATCH"])
        _directory(work)
    if work.is_relative_to(data) or work.is_relative_to(vault):
        raise ValueError("Use uma pasta temporária fora do cofre e dos dados")
    with tempfile.TemporaryDirectory(prefix=".guardian-", dir=work) as temp:
        scratch = Path(temp)
        source = _folder(scratch, "export")
        archive = source / "survival-core.zip"
        total = con.execute("SELECT COALESCE(SUM(size), 0) FROM files WHERE id NOT IN (SELECT id FROM external_refs)").fetchone()[0]
        estimate = total + (data / "server.sqlite3").stat().st_size
        _space(work, 2 * estimate)
        _space(vault, 2 * estimate)
        backup_data(data, archive)
        if encrypted:
            if archive.stat().st_size > (64 * 1024**3 - 32):
                raise ValueError("O formato BGUARD1 tem limite de 64 GiB menos 32 bytes")
            item = _new_id()
            target = _folder(vault, "sealed") / (item + ".bgc")
            _guardian(scratch, raw, "seal", archive, target, key=key)
        else:
            output = _guardian(scratch, raw, "create", source, vault)
            # Stable current CLI format is "Criado: <snapshot path> <files>".
            line = output.strip()
            if not line.startswith("Criado: ") or " " not in line[8:]:
                raise ValueError("Não foi possível identificar o snapshot criado")
            snapshot = Path(line[8:].rsplit(" ", 1)[0])
            item = snapshot.name
            if not _ID.fullmatch(item) or snapshot.parent != vault / "snapshots":
                raise ValueError("A CLI não devolveu um snapshot no cofre autorizado")
    db.execute("INSERT INTO guardian_snapshots(id,created_at,encrypted,verified_at,volume) VALUES(?,?,?,?,?)",
               (item, int(time.time()), int(encrypted), None, _volume(info)))
    return {"id": item, "encrypted": encrypted}


def _create_core(data, con, db, vault, info):
    from server import backup_data

    content = con.execute("SELECT COALESCE(SUM(size), 0) FROM files WHERE id NOT IN (SELECT id FROM external_refs)").fetchone()[0]
    _space(vault, 2 * (content + (data / "server.sqlite3").stat().st_size))
    item = _new_id()
    archive = _folder(vault, "core") / (item + ".zip")
    backup_data(data, archive)
    db.execute("INSERT INTO guardian_snapshots VALUES(?,?,?,?,?,?)",
               (item, int(time.time()), 0, None, _volume(info), "core"))
    return {"id": item, "kind": "core", "encrypted": False}


def _get_snapshot(db, item):
    if not isinstance(item, str) or not _ID.fullmatch(item):
        raise ValueError("Identificador do backup inválido")
    row = db.execute("SELECT * FROM guardian_snapshots WHERE id=?", (item,)).fetchone()
    if row is None:
        raise ValueError("Snapshot desconhecido")
    return row


def _verify_or_restore(data, db, item, *, restore):
    from server import restore_data

    row = _get_snapshot(db, item)
    core_export = row["kind"] == "core"
    vault, info = _vault(data, "SURVIVAL_CORE_BACKUP_VAULT" if core_export else _CONFIG[2])
    if row["volume"] != _volume(info):
        raise ValueError("O volume de backup original está indisponível")
    raw = None if core_export else _script(data, vault)
    with tempfile.TemporaryDirectory(prefix=".guardian-", dir=vault) as temp:
        scratch = Path(temp)
        if core_export:
            archive = vault / "core" / (item + ".zip")
        elif row["encrypted"]:
            sealed = vault / "sealed" / (item + ".bgc")
            size = _regular(sealed).st_size
            _space(vault, size)
            archive = scratch / "survival-core.zip"
            _guardian(scratch, raw, "unseal", sealed, archive, key=_key(data, vault))
        else:
            snapshot = vault / "snapshots" / item
            _directory(snapshot)
            _guardian(scratch, raw, "verify", snapshot)
            if not restore:
                db.execute("UPDATE guardian_snapshots SET verified_at=? WHERE id=?", (int(time.time()), item))
                return {"id": item, "verified": True}
            files = vault / "snapshots" / item / "arquivos" / "survival-core.zip"
            _space(vault, _regular(files).st_size)
            restored = scratch / "guardian-restore"
            _guardian(scratch, raw, "restore", snapshot, restored)
            archive = restored / "survival-core.zip"
        archive_size = _regular(archive).st_size
        # Restore performs full manifest, object and SQLite verification.
        with zipfile.ZipFile(archive) as backup:
            unpacked = sum(entry.file_size for entry in backup.infolist())
        _space(vault, max(archive_size, unpacked))
        if restore:
            run = _new_id()
            recovery = _folder(_folder(vault, "recovery"), run)
        else:
            run = None
            recovery = scratch
        target = recovery / "dados"
        try:
            restore_data(target, archive)
        except Exception:
            if restore:
                shutil.rmtree(recovery)
            raise
    db.execute("UPDATE guardian_snapshots SET verified_at=? WHERE id=?", (int(time.time()), item))
    return {"id": item, "verified": True, "recovery": f"recovery/{run}/dados" if run else None}


def _read_restic():
    """Read an explicit local cache only. Never access or start Restic here."""
    try:
        path = _plain(os.environ.get("SURVIVAL_RUBY_RESTIC_STATUS"))
        if _regular(path).st_size > 4096:
            return None
        with path.open("rb") as stream:
            report = json.loads(stream.read(4096))
        timestamp = report.get("timestamp")
        if report.get("state") in ("ok", "error", "running") and type(timestamp) is int and timestamp > 0:
            return {"state": report["state"], "timestamp": timestamp}
    except (AttributeError, OSError, ValueError, RecursionError):
        pass
    return None


def _snapshot(data, con, user):
    result = {
        "configured": all(os.environ.get(name) for name in _CONFIG),
        "core_configured": bool(os.environ.get("SURVIVAL_CORE_BACKUP_VAULT")),
        "encrypted": bool(os.environ.get("SURVIVAL_GUARDIAN_KEY_FILE")),
        "arca_configured": bool(os.environ.get(_CONFIG[2])),
        "snapshots": [], "history": [], "arca": [],
        "policy": {"enabled": False, "hour": 3, "encrypted": True},
        "restic": _read_restic(),
    }
    db = _state(data)
    if db is not None:
        with contextlib.closing(db):
            policy = db.execute("SELECT enabled,hour,encrypted FROM guardian_policy WHERE singleton=1").fetchone()
            if policy:
                result["policy"] = {"enabled": bool(policy["enabled"]), "hour": policy["hour"],
                                    "encrypted": bool(policy["encrypted"])}
            result["snapshots"] = [dict(row) for row in db.execute(
                "SELECT * FROM guardian_snapshots ORDER BY created_at DESC LIMIT 100")]
            for row in result["snapshots"]:
                row.pop("volume")
                row.setdefault("kind", "guardian")
            result["history"] = [dict(row) for row in db.execute(
                "SELECT ts,actor,action,status,snapshot_id FROM guardian_history ORDER BY key DESC LIMIT 40")]
            result["arca"] = [dict(row) for row in db.execute(
                "SELECT id,created_at,size,digest FROM arca_archives WHERE actor=? ORDER BY created_at DESC LIMIT 20", (_identity(con, user),))]
    return result


def _policy(con, db, user, body):
    enabled, hour, encrypted = body.get("enabled"), body.get("hour"), body.get("encrypted")
    if type(enabled) is not bool or type(hour) is not int or not 0 <= hour <= 23 or type(encrypted) is not bool:
        raise ValueError("Informe a ativação, o formato e a hora UTC entre 0 e 23")
    if enabled:
        if body.get("confirm") is not True or not all(os.environ.get(name) for name in _CONFIG):
            raise ValueError("Confirme o agendamento após autorizar a integração no host")
        if encrypted and not os.environ.get("SURVIVAL_GUARDIAN_KEY_FILE"):
            raise ValueError("Configure a chave privada para o agendamento criptografado")
    subject = _identity(con, user, write=True) if enabled else None
    db.execute("""INSERT INTO guardian_policy(singleton,enabled,hour,encrypted,actor,last_day,actor_key)
               VALUES(1,?,?,?,?,NULL,?)
               ON CONFLICT(singleton) DO UPDATE SET enabled=excluded.enabled,hour=excluded.hour,
               encrypted=excluded.encrypted,actor=excluded.actor,actor_key=excluded.actor_key""",
               (int(enabled), hour, int(encrypted), user, subject))
    return {"enabled": enabled, "hour": hour, "encrypted": encrypted}


def _arca(data, con, db, user, action, body):
    vault, info = _vault(data)
    subject = _identity(con, user, write=(action == "arca_import"))
    if subject is None:
        raise ValueError("Cópia indisponível neste cofre")
    name = subject
    if action == "arca_export":
        item = body.get("id")
        if not isinstance(item, str) or not _ID.fullmatch(item):
            raise ValueError("Identificador do arquivo Arca inválido")
        row = db.execute("SELECT * FROM arca_archives WHERE id=? AND actor=?", (item, subject)).fetchone()
        if row is None or row["volume"] != _volume(info):
            raise ValueError("Cópia indisponível neste cofre")
        path = vault / "arca" / name / (item + ".arca")
        if _regular(path).st_size != row["size"] or row["size"] > _ARCA_MAX:
            raise ValueError("Tamanho da cópia diverge do registro")
        with path.open("rb") as stream:
            raw = stream.read(_ARCA_MAX + 1)
        if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), row["digest"]):
            raise ValueError("A cópia do Arca falhou na verificação SHA-256")
        return {"id": item, "filename": f"arca-{item}.arca", "bundle": base64.b64encode(raw).decode("ascii")}

    payload = body.get("bundle")
    if not isinstance(payload, str) or len(payload) > ((_ARCA_MAX + 2) // 3) * 4:
        raise ValueError("O limite para cópias do Arca é de 2 MiB")
    try:
        raw = base64.b64decode(payload, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Selecione um arquivo .arca válido") from exc
    if (not 57 <= len(raw) <= _ARCA_MAX or raw[:8] != b"ARCAOF01"
            or not 210_000 <= int.from_bytes(raw[8:12], "big") <= 2_000_000):
        raise ValueError("Cabeçalho do arquivo .arca inválido")
    digest = hashlib.sha256(raw).hexdigest()
    previous = db.execute("SELECT id FROM arca_archives WHERE actor=? AND digest=? AND volume=?",
                          (subject, digest, _volume(info))).fetchone()
    if previous:
        return {"id": previous["id"], "digest": digest}
    if db.execute("SELECT COUNT(*) FROM arca_archives WHERE actor=?", (subject,)).fetchone()[0] >= 20:
        raise ValueError("Limite de 20 versões atingido. Arquive as cópias no host")
    _space(vault, len(raw))
    item = _new_id()
    path = _folder(_folder(vault, "arca"), name) / (item + ".arca")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    db.execute("INSERT INTO arca_archives VALUES(?,?,?,?,?,?)",
               (item, subject, int(time.time()), len(raw), digest, _volume(info)))
    return {"id": item, "digest": digest}


def _admin(con, user):
    if not isinstance(user, str) or con.execute("SELECT 1 FROM users WHERE username=? AND role='admin'",
                                                (user,)).fetchone() is None:
        raise ValueError("A central de backups requer administração")


def _identity(con, user, *, write=False):
    """Bind ownership to an account incarnation, even if its name is reused."""
    if write:
        with con:
            con.execute("""CREATE TABLE IF NOT EXISTS ruby_backup_owners
                (username TEXT PRIMARY KEY, subject TEXT NOT NULL UNIQUE)""")
            con.execute("""CREATE TRIGGER IF NOT EXISTS ruby_backup_delete_owner AFTER DELETE ON users
                BEGIN DELETE FROM ruby_backup_owners WHERE username=OLD.username; END""")
            _admin(con, user)
            con.execute("INSERT OR IGNORE INTO ruby_backup_owners VALUES(?,?)", (user, secrets.token_hex(32)))
    elif con.execute("SELECT 1 FROM sqlite_master WHERE name='ruby_backup_owners' AND type='table'").fetchone() is None:
        return None
    row = con.execute("SELECT subject FROM ruby_backup_owners WHERE username=?", (user,)).fetchone()
    return row[0] if row else None


def _execute(data, con, db, user, action, body):
    item = None
    try:
        if action == "policy":
            result = _policy(con, db, user, body)
        elif action in ("arca_import", "arca_export"):
            result = _arca(data, con, db, user, action, body)
        else:
            if action in ("create", "core", "restore") and body.get("confirm") is not True:
                raise ValueError("Confirme a operação antes de continuar")
            if action == "create":
                vault, info = _vault(data)
                result = _create(data, con, db, vault, info, body.get("encrypted"))
            elif action == "core":
                vault, info = _vault(data, "SURVIVAL_CORE_BACKUP_VAULT")
                result = _create_core(data, con, db, vault, info)
            else:
                result = _verify_or_restore(data, db, body.get("id"), restore=(action == "restore"))
        item = result.get("id")
    except (OSError, ValueError, sqlite3.Error, subprocess.TimeoutExpired, zipfile.BadZipFile) as exc:
        _record(db, action, user, "fail", item)
        db.commit()
        if isinstance(exc, ValueError) and not isinstance(exc, (UnicodeError, json.JSONDecodeError)):
            raise
        raise ValueError("Operação interrompida. Verifique permissões, espaço, integridade e configuração no host") from None
    _record(db, action, user, "ok", item)
    db.commit()
    return result


def handle(data: Path, con: sqlite3.Connection, user: str, action: str, body: dict) -> dict:
    _admin(con, user)
    data = Path(data).resolve(strict=True)
    if not isinstance(body, dict):
        raise ValueError("Envie um objeto JSON")
    if action == "snapshot":
        return _snapshot(data, con, user)
    if action not in ("create", "core", "verify", "restore", "policy", "arca_import", "arca_export"):
        raise ValueError("Operação de backup desconhecida")
    try:
        with contextlib.closing(_state(data, write=True)) as db:
            return _execute(data, con, db, user, action, body)
    except sqlite3.OperationalError:
        raise ValueError("Uma operação de backup está em andamento ou o catálogo não pode ser gravado") from None


def run_due(data, con, now=None):
    """Run at most one authorized attempt per UTC day. Requires operator scheduler."""
    data = Path(data).resolve(strict=True)
    if not (data / "ruby-backups.sqlite3").is_file():
        return None
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.utcoffset() != dt.timedelta():
        now = now.astimezone(dt.timezone.utc)
    day = now.date().isoformat()
    query = "SELECT * FROM guardian_policy WHERE singleton=1 AND enabled=1 AND hour=? AND COALESCE(last_day,'')<>?"
    with contextlib.closing(_state(data)) as db:
        if db.execute(query, (now.hour, day)).fetchone() is None:
            return None
    with contextlib.closing(_state(data, write=True)) as db:
        policy = db.execute(query, (now.hour, day)).fetchone()
        if policy is None:
            return None
        user = policy["actor"]
        _admin(con, user)
        if not policy["actor_key"] or policy["actor_key"] != _identity(con, user):
            raise ValueError("A conta que autorizou o agendamento mudou. Confirme novamente a política")
        from survival import ruby_modes
        ruby_modes.check_backup_allowed(con)
        db.execute("UPDATE guardian_policy SET last_day=? WHERE singleton=1", (day,))
        return _execute(data, con, db, user, "create", {"encrypted": bool(policy["encrypted"]), "confirm": True})


def main():
    parser = argparse.ArgumentParser(description="Execute apenas o backup Ruby 5 com agendamento autorizado")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--due", action="store_true", required=True)
    args = parser.parse_args()
    if not (args.data / "server.sqlite3").is_file():
        parser.exit(1, "Catálogo Survival Server não encontrado\n")
    from server import connect
    try:
        with contextlib.closing(connect(args.data)) as con:
            result = run_due(args.data, con)
    except (ValueError, OSError, sqlite3.Error):
        parser.exit(1, "Backup agendado indisponível. Confira o histórico e a configuração do cofre\n")
    if result:
        print("Backup concluído:", result["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
