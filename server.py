#!/usr/bin/env python3
"""Survival Server - Biblioteca e portal familiar 100% offline.
Python >= 3.10, sem dependencias externas. Use somente em rede local confiavel.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import getpass
import hashlib
import hmac
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import zipfile
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from survival import ruby_backup, ruby_discovery
from survival import external_library as ext
from survival import ruby_hub, ruby_media, ruby_modes, ruby_timers
from survival.preview import PdfPreviews, PreviewError

APP_VERSION = "0.5.0"
ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "dados_survival"
STATIC_TYPES = {
    **{f"ruby-icons/services/{key}.svg": "image/svg+xml" for key in ruby_discovery.APP_ICONS},
    **{f"ruby-icons/services/{key.removeprefix('original-')}.webp": "image/webp"
       for key in ruby_discovery.REFERENCE_ICONS},
    "brand/survival-server.svg": "image/svg+xml",
    "brand/simbolo.svg": "image/svg+xml",
    "brand/survival-server.png": "image/png",
    "brand/simbolo.png": "image/png",
    # RUBY-ASSETS: start
    "ruby.css": "text/css; charset=utf-8",
    "ruby.js": "application/javascript; charset=utf-8",
    "ruby-icons/terminal.webp": "image/webp",
    "ruby-icons/cloud.webp": "image/webp",
    "ruby-icons/camera.webp": "image/webp",
    "ruby-icons/bell.webp": "image/webp",
    "ruby-icons/router.webp": "image/webp",
    "ruby-icons/shield.webp": "image/webp",
    "ruby-icons/drive.webp": "image/webp",
    "ruby-icons/heart.webp": "image/webp",
    "ruby-icons/globe.webp": "image/webp",
    "ruby-icons/apps.webp": "image/webp",
    "ruby-icons/plugins.webp": "image/webp",
    "ruby-icons/modes.webp": "image/webp",
    "ruby-icons/backup.webp": "image/webp",
    "ruby-icons/books.webp": "image/webp",
    "ruby-icons/containers.webp": "image/webp",
    "ruby-icons/files.webp": "image/webp",
    "ruby-icons/cabin.svg": "image/svg+xml",
    "ruby-timers.js": "application/javascript; charset=utf-8",
    "ruby-icons/home.webp": "image/webp",
    "ruby-icons/knowledge.webp": "image/webp",
    "ruby-icons/maps.webp": "image/webp",
    "ruby-icons/monitor.webp": "image/webp",
    "ruby-icons/music.webp": "image/webp",
    "ruby-icons/network.webp": "image/webp",
    "ruby-icons/photos.webp": "image/webp",
    "ruby-icons/security.webp": "image/webp",
    "ruby-icons/settings.webp": "image/webp",
    "ruby-icons/share.webp": "image/webp",
    "ruby-icons/sync.webp": "image/webp",
    "ruby-icons/video.webp": "image/webp",
    # RUBY-ASSETS: end
    "index.html": "text/html; charset=utf-8",
    "app.css": "text/css; charset=utf-8",
    "portal.css": "text/css; charset=utf-8",
    "network.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "network.js": "application/javascript; charset=utf-8",
    "accounts.js": "application/javascript; charset=utf-8",
    "settings.js": "application/javascript; charset=utf-8",
    "ruby5.css": "text/css; charset=utf-8",
    "ruby5.js": "application/javascript; charset=utf-8",
    "ruby-backup.js": "application/javascript; charset=utf-8",
    "settings.css": "text/css; charset=utf-8",
    "vendor/ruby5-icons.svg": "image/svg+xml",
    "vendor/qrcode.js": "application/javascript; charset=utf-8",
    "images/ruby-wallpaper-pine.webp": "image/webp",
    "images/ruby-wallpaper-nocturne.webp": "image/webp",
    "images/ruby-wallpaper-dunes.webp": "image/webp",
    "images/ruby-wallpaper.webp": "image/webp",
    "images/network-hero.webp": "image/webp",
}
PBKDF2_ROUNDS = 350_000
SESSION_SECONDS = 8 * 3600
PORTAL_DEFAULTS = {"name": "Survival Server", "page_size": 50, "previews": True}
OPTIONAL_SERVICE_PORTS = {8443, 8444, 8445, 8447, 8448, 8449, 8450, 8451, 8452, 8453, 8454, 9090}
SESSION_COOKIE_CLEAR = "survival_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"
MAX_JSON = 16 * 1024
MAX_BACKUP_BYTES = 200 * 1024**3
FILE_COLUMNS = ("id", "filename", "mime", "size", "sha256", "category", "description", "created_at")
CATEGORIES = ("Documentos", "Manuais", "Mapas", "Vídeos", "Wikipedia/ZIM", "Guias", "Outros")
INLINE_MIMES = {"application/pdf", "image/png", "image/jpeg", "image/webp", "image/gif", "video/mp4", "video/webm", "audio/mpeg", "audio/mp4", "audio/ogg", "text/plain"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  username TEXT PRIMARY KEY, salt TEXT NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','leitor')), created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  digest TEXT PRIMARY KEY, username TEXT NOT NULL, csrf TEXT NOT NULL,
  expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS files (
  id TEXT PRIMARY KEY, filename TEXT NOT NULL, mime TEXT NOT NULL,
  size INTEGER NOT NULL, sha256 TEXT NOT NULL, category TEXT NOT NULL,
  description TEXT NOT NULL, search_text TEXT NOT NULL DEFAULT '', created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS external_refs (id TEXT PRIMARY KEY, root_key TEXT NOT NULL, relative_path TEXT NOT NULL, stamp TEXT NOT NULL, UNIQUE(root_key,relative_path));
CREATE INDEX IF NOT EXISTS idx_files_category ON files(category);
CREATE INDEX IF NOT EXISTS idx_files_date ON files(created_at);
CREATE TABLE IF NOT EXISTS emergency_plan (
  key TEXT PRIMARY KEY, body TEXT NOT NULL, updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL,
  username TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_date ON audit(ts);
CREATE TABLE IF NOT EXISTS portal_settings (
  singleton INTEGER PRIMARY KEY CHECK(singleton=1), revision INTEGER NOT NULL,
  payload TEXT NOT NULL
);
"""


PLAN_KEYS = {
    "contacts": "Contatos essenciais",
    "meeting": "Pontos de encontro",
    "departure": "Plano de evacuação",
    "supplies": "Suprimentos e recursos",
    "instructions": "Instruções para a família",
}


def plan_get(data):
    with contextlib.closing(connect(data)) as con:
        values = {r["key"]: {"body": r["body"], "updated_at": r["updated_at"]} for r in con.execute("SELECT key,body,updated_at FROM emergency_plan")}
    return {k: {"title": title, "body": values.get(k, {}).get("body", ""), "updated_at": values.get(k, {}).get("updated_at", 0)} for k, title in PLAN_KEYS.items()}


def plan_update(data, key, body):
    if key not in PLAN_KEYS:
        raise ValueError("Seção do plano desconhecida")
    if not isinstance(body, str) or len(body) > 4000:
        raise ValueError("O texto deve ter até 4000 caracteres")
    now = utc_ts()
    with contextlib.closing(connect(data)) as con:
        con.execute("INSERT INTO emergency_plan(key,body,updated_at) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET body=excluded.body,updated_at=excluded.updated_at", (key, body.strip(), now))
        con.commit()
    return now


def record_audit(con, username, action, detail=""):
    con.execute("INSERT INTO audit(ts,username,action,detail) VALUES (?,?,?,?)", (utc_ts(), username[:32], action[:40], detail[:120]))


def audit(data, username, action, detail=""):
    with contextlib.closing(connect(data)) as con:
        record_audit(con, username, action, detail)
        con.commit()


def audit_recent(data, limit=30):
    with contextlib.closing(connect(data)) as con:
        return [dict(x) for x in con.execute("SELECT ts,username,action,detail FROM audit ORDER BY id DESC LIMIT ?", (min(max(int(limit),1),100),))]


def diagnostics(data):
    with contextlib.closing(connect(data)) as con:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        count = con.execute("SELECT COUNT(*) FROM files").fetchone()[0]
    usage=shutil.disk_usage(data)
    return {"sqlite_integrity": integrity, "files": count, "disk_free_bytes": usage.free, "disk_total_bytes": usage.total, "data_directory": str(data)}


def utc_ts():
    return int(time.time())


def portal_settings(con, upload_ceiling):
    defaults = {
        **PORTAL_DEFAULTS,
        "hidden_service_ports": [],
        "service_ports": {},
        "session_hours": SESSION_SECONDS // 3600,
        "upload_limit_mb": upload_ceiling,
    }
    row = con.execute("SELECT revision,payload FROM portal_settings WHERE singleton=1").fetchone()
    if row is None:
        return defaults, 0
    saved = json.loads(row["payload"])
    # An operator can lower the startup ceiling after a setting has been saved.
    saved["upload_limit_mb"] = min(saved["upload_limit_mb"], upload_ceiling)
    return defaults | saved, row["revision"]


def validate_portal_settings(obj, upload_ceiling):
    fields = set(PORTAL_DEFAULTS) | {"hidden_service_ports", "service_ports", "session_hours", "upload_limit_mb"}
    if not isinstance(obj, dict) or set(obj) != fields:
        raise ValueError("Envie todos os campos de configuração reconhecidos")
    name = obj["name"]
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 64 or not name.isprintable():
        raise ValueError("O nome deve ter de 1 a 64 caracteres visíveis")
    page_size = obj["page_size"]
    if type(page_size) is not int or page_size not in (20, 50, 100):
        raise ValueError("Escolha 20, 50 ou 100 arquivos por página")
    if type(obj["previews"]) is not bool:
        raise ValueError("Selecione se as prévias devem aparecer no portal")
    hidden = obj["hidden_service_ports"]
    if not isinstance(hidden, list) or len(hidden) > len(OPTIONAL_SERVICE_PORTS) or any(
        type(port) is not int or port not in OPTIONAL_SERVICE_PORTS for port in hidden
    ) or len(set(hidden)) != len(hidden):
        raise ValueError("Selecione serviços reconhecidos para ocultar")
    overrides = obj["service_ports"]
    if not isinstance(overrides, dict) or any(
        key not in {str(port) for port in OPTIONAL_SERVICE_PORTS}
        or type(value) is not int or not 1 <= value <= 65535 or value == 8446
        for key, value in overrides.items()
    ):
        raise ValueError("Use portas entre 1 e 65535 para os serviços. A porta 8446 é reservada ao portal")
    for key, label, maximum in (
        ("session_hours", "A duração da sessão, em horas,", 24),
        ("upload_limit_mb", "O limite de envio, em MiB,", upload_ceiling),
    ):
        if type(obj[key]) is not int or not 1 <= obj[key] <= maximum:
            raise ValueError(f"{label} deve ser um inteiro de 1 a {maximum}")
    return {
        **obj,
        "name": name.strip(),
        "hidden_service_ports": sorted(hidden),
        "service_ports": {key: value for key, value in overrides.items() if str(value) != key},
    }


def data_paths(data: Path):
    return data / "server.sqlite3", data / "objetos"


def data_lock_path(data: Path):
    return data.with_name(f".{data.name}.survival-lock.sqlite3")


@contextlib.contextmanager
def data_access(data: Path, *, exclusive=False):
    """Coordinate directory swaps across processes without locking the catalog."""
    data.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(data_lock_path(data), timeout=0 if exclusive else 5, check_same_thread=False)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE" if exclusive else "BEGIN")
            # A read starts a shared lock that remains until this transaction closes.
            lock.execute("SELECT name FROM sqlite_master LIMIT 1").fetchone()
        except sqlite3.OperationalError as exc:
            if "locked" in str(exc):
                if exclusive:
                    raise ValueError("Pasta de dados em uso. Encerre o servidor e os outros comandos antes de restaurar.") from exc
                raise ValueError("Pasta de dados em uso. Aguarde a restauração terminar.") from exc
            raise
        yield


def connect(data: Path):
    dbpath, _ = data_paths(data)
    con = sqlite3.connect(dbpath, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=30000")
    return con


def ensure_db(data: Path):
    data = Path(data)
    data.mkdir(parents=True, exist_ok=True)
    try:
        data.chmod(0o700)
    except OSError:
        pass
    _, objects = data_paths(data)
    objects.mkdir(exist_ok=True)
    with contextlib.closing(connect(data)) as con:
        con.executescript("BEGIN IMMEDIATE;\n" + SCHEMA)
        ruby_modes.init_db(con)
        ruby_hub.init_db(con)
        ruby_discovery.init_db(con)
        ruby_media.init_db(con)
        con.commit()


def validate_username(username):
    if not isinstance(username, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{3,32}", username):
        raise ValueError("Usuario deve ter 3 a 32 caracteres: letras, numeros, _, ., -")
    return username


def validate_password(password):
    if not isinstance(password, str) or len(password) < 10:
        raise ValueError("Senha deve conter pelo menos 10 caracteres")
    if len(password) > 256:
        raise ValueError("Senha muito longa")
    return password


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS).hex()


def new_password_digest(password):
    validate_password(password)
    salt = secrets.token_hex(16)
    try:
        return salt, password_hash(password, salt)
    except UnicodeEncodeError as exc:
        raise ValueError("Senha contém caracteres inválidos") from exc


def validate_role(role):
    if role not in ("admin", "leitor"):
        raise ValueError("Papel invalido")
    return role


def insert_user(con, username, salt, digest, role):
    con.execute(
        "INSERT INTO users(username,salt,password_hash,role,created_at) VALUES (?,?,?,?,?)",
        (username, salt, digest, role, utc_ts()),
    )


def add_user(data, username, password, role="leitor"):
    validate_username(username)
    validate_role(role)
    salt, digest = new_password_digest(password)
    with contextlib.closing(connect(data)) as con:
        insert_user(con, username, salt, digest, role)
        con.commit()


def verified_user(con, username, password):
    if not isinstance(username, str) or not isinstance(password, str) or len(password) > 256:
        return None
    try:
        user = con.execute("SELECT username,salt,password_hash,role FROM users WHERE username=?", (username,)).fetchone()
        if user and hmac.compare_digest(password_hash(password, user["salt"]), user["password_hash"]):
            return user
    except UnicodeEncodeError:
        pass
    return None


def check_password(data, username, password):
    with contextlib.closing(connect(data)) as con:
        user = verified_user(con, username, password)
    return {"username": user["username"], "role": user["role"]} if user else None


def safe_filename(filename):
    if not isinstance(filename, str):
        raise ValueError("Nome de arquivo invalido")
    filename = filename.replace("\\", "/").split("/")[-1]
    filename = "".join(ch for ch in filename if ch.isprintable() and ch not in "\x00\r\n").strip(" .")
    if not filename or filename in (".", ".."):
        raise ValueError("Nome de arquivo invalido")
    if len(filename) > 180:
        raise ValueError("Nome de arquivo muito longo (maximo 180 caracteres)")
    return filename


def sanitize_metadata(category, description):
    if not isinstance(category, str) or category not in CATEGORIES:
        raise ValueError("Categoria invalida")
    if not isinstance(description, str) or len(description) > 500:
        raise ValueError("Descricao invalida (maximo 500 caracteres)")
    return category, description.strip()


def text_index(path, filename, max_bytes=100_000):
    if Path(filename).suffix.lower() not in (".txt", ".md", ".csv", ".json", ".log"):
        return ""
    try:
        with open(path, "rb") as stream:
            return stream.read(max_bytes).decode("utf-8-sig", errors="replace")
    except OSError:
        return ""


def add_stream(data, filename, stream, length, category="Outros", description="", limit=None, *, username=None):
    filename = safe_filename(filename)
    category, description = sanitize_metadata(category, description)
    if not isinstance(length, int) or length <= 0:
        raise ValueError("O arquivo deve ter tamanho maior que zero")
    if limit is not None and length > limit:
        raise ValueError("Arquivo excede o limite de upload")
    dbpath, objects = data_paths(data)
    if not dbpath.exists():
        raise ValueError("Servidor ainda nao inicializado")
    file_id = secrets.token_hex(16)
    tmp = objects / (".upload-" + file_id)
    dest = objects / file_id
    sha = hashlib.sha256()
    remaining = length
    published = False
    try:
        with open(tmp, "xb") as out:
            while remaining:
                chunk = stream.read(min(1024 * 1024, remaining))
                if not chunk:
                    raise ValueError("Upload interrompido: tamanho incompleto")
                out.write(chunk)
                sha.update(chunk)
                remaining -= len(chunk)
        mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        index = text_index(tmp, filename)
        with contextlib.closing(connect(data)) as con:
            con.execute(
                "INSERT INTO files(id,filename,mime,size,sha256,category,description,search_text,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (file_id, filename, mime, length, sha.hexdigest(), category, description, index, utc_ts()),
            )
            if username is not None:
                record_audit(con, username, "file_upload", filename[:100])
            # Publish under the SQLite write lock, before the row becomes visible.
            os.replace(tmp, dest)
            published = True
            con.commit()
        return file_id
    except Exception:
        tmp.unlink(missing_ok=True)
        if published:
            dest.unlink(missing_ok=True)
        raise


def import_file(data, path, category="Outros", description=""):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.is_symlink():
        raise ValueError("Nao importe links simbolicos")
    # Evita autoimportar arquivos do diretorio gerenciado.
    _, objects = data_paths(data)
    if objects.resolve() in path.resolve().parents:
        raise ValueError("Arquivo ja esta na pasta interna do servidor")
    with path.open("rb") as src:
        return add_stream(data, path.name, src, path.stat().st_size, category, description)


def file_dict(row):
    result = {key: row[key] for key in FILE_COLUMNS}
    result["external"] = bool(row["external"]) if "external" in row.keys() else False
    return result


def list_files(data, query="", category="", *, limit=500, offset=0, include_total=False):
    where = []
    values = []
    if category and category != "Todas":
        where.append("category=?")
        values.append(category)
    if query:
        escaped = query[:120].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("(filename LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\' OR search_text LIKE ? ESCAPE '\\')")
        values.extend([f"%{escaped}%"] * 3)
    filtered = "FROM files" + (" WHERE " + " AND ".join(where) if where else "")
    sql = f"SELECT {','.join(FILE_COLUMNS)}, EXISTS(SELECT 1 FROM external_refs e WHERE e.id=files.id) AS external {filtered} ORDER BY created_at DESC,id DESC"
    page_values = values
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        page_values = [*values, limit, offset]
    with contextlib.closing(connect(data)) as con:
        if include_total:
            con.execute("BEGIN")
            total = con.execute(f"SELECT COUNT(*) {filtered}", values).fetchone()[0]
        files = [file_dict(row) for row in con.execute(sql, page_values)]
    return (files, total) if include_total else files


def stats(data):
    with contextlib.closing(connect(data)) as con:
        r = con.execute("SELECT COUNT(*) AS total, COALESCE(SUM(size),0) AS bytes FROM files").fetchone()
        cats = {x["category"]: x["n"] for x in con.execute("SELECT category,COUNT(*) n FROM files GROUP BY category")}
    return {"files": r["total"], "bytes": r["bytes"], "categories": cats}


def get_file(data, file_id):
    if not re.fullmatch(r"[0-9a-f]{32}", file_id):
        return None
    with contextlib.closing(connect(data)) as con:
        row = con.execute("SELECT *, EXISTS(SELECT 1 FROM external_refs e WHERE e.id=files.id) AS external FROM files WHERE id=?", (file_id,)).fetchone()
    return file_dict(row) if row else None


def write_backup_entry(archive, path, name):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as src, archive.open(name, "w", force_zip64=True) as dst:
        while chunk := src.read(1024 * 1024):
            dst.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    return {"sha256": digest.hexdigest(), "bytes": size}


def has_external_catalog(connection):
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='external_refs'"
    ).fetchone() is not None


def backup_data(data, output):
    data, output = Path(data).resolve(), Path(output)
    resolved_output = output.resolve()
    if resolved_output.is_relative_to(data) or resolved_output == data_lock_path(data):
        raise ValueError("Salve o backup fora da pasta de dados e do arquivo de coordenação")
    dbpath, objects = data_paths(data)
    with data_access(data):
        if not dbpath.is_file():
            raise ValueError("Servidor ainda nao inicializado")
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as temp, contextlib.closing(connect(data)) as guard:
            # Prevent catalog writes and deletions while copying the matching objects.
            guard.execute("BEGIN IMMEDIATE")
            has_external = has_external_catalog(guard)
            managed_only = " WHERE id NOT IN (SELECT id FROM external_refs)" if has_external else ""
            catalog = guard.execute(f"SELECT id,filename,sha256,size FROM files{managed_only} ORDER BY id").fetchall()
            db_copy = Path(temp) / "server.sqlite3"
            omitted = 0
            with contextlib.closing(connect(data)) as src, contextlib.closing(sqlite3.connect(db_copy)) as dst:
                src.backup(dst)
                dst.execute("PRAGMA secure_delete=ON")
                dst.execute("DELETE FROM sessions")
                if has_external:
                    omitted = dst.execute("DELETE FROM files WHERE id IN (SELECT id FROM external_refs)").rowcount
                    dst.execute("DELETE FROM external_refs")
                dst.commit()
                if has_external:
                    # Also discard free pages left by previous scans of external roots.
                    dst.execute("VACUUM")
            if db_copy.stat().st_size + sum(row["size"] for row in catalog) > MAX_BACKUP_BYTES:
                raise ValueError("O backup excede o limite de 200 GiB")
            entries = {}
            manifest = {
                "format": "survival-server-backup-v1",
                "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                "entries": entries,
                "external_catalog_omitted": omitted,
            }
            fd, temp_name = tempfile.mkstemp(prefix=".survival-backup-", suffix=".tmp", dir=output.parent)
            tmp_zip = Path(temp_name)
            try:
                with os.fdopen(fd, "wb") as out, zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
                    entries["server.sqlite3"] = write_backup_entry(z, db_copy, "server.sqlite3")
                    for row in catalog:
                        file_id = row["id"]
                        if not isinstance(file_id, str) or not re.fullmatch(r"[0-9a-f]{32}", file_id):
                            raise ValueError("Identificador inválido no catálogo")
                        path = objects / file_id
                        if path.is_symlink() or not path.is_file() or path.stat().st_size != row["size"]:
                            raise ValueError(f"Objeto ausente ou com tamanho incorreto: {row['filename']}")
                        name = f"objetos/{file_id}"
                        entry = write_backup_entry(z, path, name)
                        if entry != {"sha256": row["sha256"], "bytes": row["size"]}:
                            raise ValueError(f"Integridade incorreta: {row['filename']}")
                        entries[name] = entry
                    z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
                os.replace(tmp_zip, output)
            finally:
                tmp_zip.unlink(missing_ok=True)
    return len(entries), output


def restore_data(data, archive):
    data, archive = Path(data).resolve(), Path(archive).resolve()
    if not archive.is_file():
        raise ValueError("Arquivo de backup inexistente")
    if archive.is_relative_to(data) or archive == data_lock_path(data):
        raise ValueError("Backup deve estar fora da pasta de dados")
    with data_access(data, exclusive=True):
        return restore_locked(data, archive)


def restore_locked(data, archive):
    stage = Path(tempfile.mkdtemp(prefix="survival_restore_", dir=data.parent))
    try:
        with zipfile.ZipFile(archive) as z:
            filenames = z.namelist()
            if len(filenames) != len(set(filenames)):
                raise ValueError("Backup invalido: arquivos duplicados")
            if "manifest.json" not in filenames:
                raise ValueError("Manifesto do backup ausente")
            manifest = json.loads(z.read("manifest.json"))
            if not isinstance(manifest, dict) or manifest.get("format") != "survival-server-backup-v1":
                raise ValueError("Formato de backup nao reconhecido")
            entries = manifest.get("entries")
            if not isinstance(entries, dict) or "server.sqlite3" not in entries or set(filenames) != set(entries) | {"manifest.json"}:
                raise ValueError("Lista de arquivos do backup inconsistente")
            total_bytes = 0
            for name, meta in entries.items():
                if name != "server.sqlite3" and not re.fullmatch(r"objetos/[0-9a-f]{32}", name):
                    raise ValueError("Caminho nao permitido no backup")
                if (not isinstance(meta, dict) or type(meta.get("bytes")) is not int or meta["bytes"] < 0
                        or not isinstance(meta.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", meta["sha256"])):
                    raise ValueError("Metadados de backup invalidos")
                info = z.getinfo(name)
                total_bytes += info.file_size
                if info.file_size != meta["bytes"] or total_bytes > MAX_BACKUP_BYTES:
                    raise ValueError("Tamanho invalido do backup")
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                copied = 0
                with z.open(name) as src, target.open("xb") as dst:
                    while chunk := src.read(1024 * 1024):
                        copied += len(chunk)
                        if copied > meta["bytes"]:
                            raise ValueError(f"Tamanho incorreto: {name}")
                        digest.update(chunk)
                        dst.write(chunk)
                if copied != meta["bytes"] or not hmac.compare_digest(digest.hexdigest(), meta["sha256"]):
                    raise ValueError(f"Integridade incorreta: {name}")
        # Check the legacy core schema before applying the additive migrations.
        with contextlib.closing(sqlite3.connect(stage / "server.sqlite3")) as con:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Banco SQLite danificado")
            con.execute("SELECT username,salt,password_hash,role,created_at FROM users LIMIT 0")
            con.execute("SELECT digest,username,csrf,expires_at FROM sessions LIMIT 0")
            con.execute(f"SELECT {','.join(FILE_COLUMNS)},search_text FROM files LIMIT 0")
            for file_id, digest, size in con.execute("SELECT id,sha256,size FROM files"):
                if not isinstance(file_id, str) or not re.fullmatch(r"[0-9a-f]{32}", file_id):
                    raise ValueError("Identificador inválido no catálogo do backup")
                entry = entries.get(f"objetos/{file_id}")
                if entry is None or entry["sha256"] != digest or entry["bytes"] != size:
                    raise ValueError(f"Objeto ausente ou divergente no catálogo do backup: {file_id}")
            con.execute("DROP TABLE IF EXISTS external_refs")
            con.execute("DELETE FROM sessions")
            con.commit()
        ensure_db(stage)
        old = None
        if data.exists():
            old = data.with_name(data.name + ".anterior_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + secrets.token_hex(3))
            os.replace(data, old)
        try:
            os.replace(stage, data)
        except Exception:
            if old:
                os.replace(old, data)
            raise
        return old
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def verify_data(data, roots=None):
    dbpath, objects = data_paths(data)
    if not dbpath.exists():
        raise ValueError("Servidor nao inicializado")
    failures = []
    with contextlib.closing(connect(data)) as con:
        con.execute("BEGIN IMMEDIATE")
        external = ("e.root_key,e.relative_path,e.stamp FROM files LEFT JOIN external_refs e ON e.id=files.id"
                    if has_external_catalog(con) else "NULL AS root_key FROM files")
        rows = con.execute(f"SELECT files.id,files.filename,files.sha256,files.size,{external}").fetchall()
        for row in rows:
            file_id = row["id"]
            if not isinstance(file_id, str) or not re.fullmatch(r"[0-9a-f]{32}", file_id):
                failures.append(row["filename"] + " (identificador inválido)")
                continue
            if row["root_key"] is not None:
                try:
                    with ext.open_file(roots or {}, row) as stream:
                        if ext.digest(stream) != row["sha256"] or ext.stamp(os.fstat(stream.fileno())) != row["stamp"]:
                            failures.append(row["filename"] + " (externo alterado)")
                except (OSError, ValueError):
                    failures.append(row["filename"] + " (externo indisponível ou alterado; reindexe)")
                continue
            path = objects / file_id
            try:
                if path.is_symlink() or not path.is_file() or path.stat().st_size != row["size"]:
                    failures.append(row["filename"] + " (ausente ou tamanho errado)")
                    continue
                digest = hashlib.sha256()
                with path.open("rb") as f:
                    while chunk := f.read(1024 * 1024):
                        digest.update(chunk)
            except OSError:
                failures.append(row["filename"] + " (falha de leitura)")
                continue
            if digest.hexdigest() != row["sha256"]:
                failures.append(row["filename"] + " (SHA-256 divergente)")
    return len(rows), failures


class ApiError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class LoginLimiter:
    def __init__(self):
        self.bad = {}
        self.lock = threading.Lock()

    def is_blocked(self, ip):
        now = time.monotonic()
        with self.lock:
            arr = [t for t in self.bad.get(ip, []) if now - t < 300]
            self.bad[ip] = arr
            return len(arr) >= 5

    def fail(self, ip):
        with self.lock:
            self.bad.setdefault(ip, []).append(time.monotonic())

    def clear(self, ip):
        with self.lock:
            self.bad.pop(ip, None)


def https_origin(url):
    if not re.fullmatch(r"https://(?:[a-zA-Z0-9.-]+|\[[a-fA-F0-9:.]+\])(?::[0-9]+)?", url):
        raise ValueError("Informe uma origem HTTPS sem caminho, como https://survival.example:8443")
    parsed = urllib.parse.urlsplit(url)
    port = parsed.port
    if port == 0:
        raise ValueError("Porta da origem HTTPS inválida")
    host = parsed.hostname
    if ":" in host:
        host = f"[{ipaddress.IPv6Address(host).compressed}]"
    elif len(host) > 253 or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                                for label in host.split(".")):
        raise ValueError("Host da origem HTTPS inválido")
    return f"https://{host}:{port}" if port not in (None, 443) else f"https://{host}"



class DiscoveryWorker(threading.Thread):
    """One event-driven loop per Core. Disabled and paused modes sleep until notified."""

    def __init__(self, server):
        super().__init__(name="ruby-discovery", daemon=True)
        self.server = server
        self.wake = threading.Event()
        self.stopping = threading.Event()

    def close(self):
        self.stopping.set()
        self.wake.set()
        self.join()

    def tick(self, con):
        settings = ruby_discovery.policy(con)
        if not settings["enabled"] or not ruby_modes.current(con)["allow_heavy_tasks"]:
            return None
        delay = settings["next_due"] - time.time()
        if delay > 0:
            return min(delay, settings["interval_seconds"])
        if ruby_discovery.SCAN_LOCK.locked():
            return 5
        addresses = ruby_discovery.interface_addresses(local_ipv4_addresses)
        host = self.server.server_address[0]
        if self.server.public_urls:
            host = urllib.parse.urlsplit(self.server.public_urls[0]).hostname
        elif host == "0.0.0.0":
            host = addresses[0] if addresses else ""

        def allowed():
            return (not self.stopping.is_set() and ruby_discovery.policy(con)["enabled"]
                    and ruby_modes.current(con)["allow_heavy_tasks"])

        try:
            ruby_discovery.refresh(con, host, addresses, allowed=allowed)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
            con.rollback()
            if allowed():
                con.execute("UPDATE ruby_discovery_policy SET last_attempt=?,failed=1", (int(time.time()),))
        return settings["interval_seconds"]

    def run(self):
        while True:
            self.wake.clear()
            if self.stopping.is_set():
                return
            try:
                with contextlib.closing(connect(self.server.data_dir)) as con, con:
                    delay = self.tick(con)
            except sqlite3.Error:
                delay = 60
            self.wake.wait(delay)


class SurvivalHTTPServer(ThreadingHTTPServer):
    request_queue_size = 32  # The portal loads a grid of independent local icons.
    daemon_threads = False
    allow_reuse_address = True

    def __init__(self, address, data, upload_limit_mb=512, *, roots=None, public_urls=()):
        self.data_dir = Path(data).resolve()
        self.roots = roots or {}
        self.public_urls = tuple(dict.fromkeys(https_origin(url) for url in public_urls))
        if self.public_urls and address[0] != "127.0.0.1":
            raise ValueError("Proxy exige loopback")
        self._storage = contextlib.ExitStack()
        with contextlib.ExitStack() as startup:
            startup.enter_context(data_access(self.data_dir))
            ensure_db(self.data_dir)
            with contextlib.closing(connect(self.data_dir)) as con:
                indexed = {r[0] for r in con.execute("SELECT DISTINCT root_key FROM external_refs")}
            if not indexed <= self.roots.keys():
                raise ValueError("Raízes externas ausentes; reindexe com a configuração correta")
            self.upload_limit = int(upload_limit_mb) * 1024 * 1024
            self.login_limiter = LoginLimiter()
            self.password_limiter = LoginLimiter()
            self.pdf_previews = PdfPreviews()
            self.verify_lock = threading.Lock()
            self.ruby_telemetry = ruby_modes.KernelTelemetry()
            super().__init__(address, SurvivalHandler)
            self._storage = startup.pop_all()
        self.discovery = DiscoveryWorker(self)
        self.discovery.start()

    def server_close(self):
        if hasattr(self, "discovery"):
            self.discovery.close()
        try:
            super().server_close()
        finally:
            self._storage.close()


class SurvivalHandler(BaseHTTPRequestHandler):
    server_version = f"SurvivalServer/{APP_VERSION}"
    sys_version = ""
    timeout = 30

    def log_request(self, code="-", size="-"):
        if isinstance(code, HTTPStatus):
            code = code.value
        method = getattr(self, "command", None) or "-"
        path = getattr(self, "path", "-").partition("?")[0]
        if path.startswith("/api/v1/media/image/"):
            path = "/api/v1/media/image"
        self.log_message('"%s %s %s" %s %s', method, path, self.request_version, code, size)


    def log_message(self, fmt, *args):
        safe = re.sub(r"[\x00-\x1f\x7f]", "?", fmt % args)
        print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {self._client_ip()} {safe}")

    def _proxy_origin(self):
        headers = getattr(self, "headers", None)
        if headers is not None and self.client_address[0] == "127.0.0.1":
            hosts = headers.get_all("Host", [])
            if len(hosts) == 1:
                with contextlib.suppress(ValueError):
                    origin = https_origin("https://" + hosts[0])
                    if origin in self.server.public_urls:
                        return origin
        return None


    def _client_ip(self):
        if self.server.public_urls and self._proxy_origin():
            clients = self.headers.get_all("X-Real-IP", [])
            if len(clients) == 1 and "%" not in clients[0]:
                with contextlib.suppress(ValueError):
                    return str(ipaddress.ip_address(clients[0]))
        return self.client_address[0]

    def _headers(self, code, ctype="application/json; charset=utf-8", length=0, more=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "geolocation=(),camera=(),microphone=()")
        headers = {"Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}
        headers.update(more or {})
        for key, val in headers.items():
            if key.lower() == "set-cookie" and self.server.public_urls:
                val = str(val) + "; Secure"
            self.send_header(key, str(val))
        self.end_headers()

    def _json(self, code, obj, more=None):
        payload = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._headers(code, length=len(payload), more=more)
        self.wfile.write(payload)

    def _error(self, code, msg):
        self.close_connection = True
        self._json(code, {"error": msg})
        if code == 413:
            # On Windows, closing a socket with unread upload data can reset the
            # connection before the client sees the 413. Finish the response first,
            # then discard a bounded amount of in-flight data without storing it.
            with contextlib.suppress(OSError, ValueError):
                self.connection.shutdown(socket.SHUT_WR)
                remaining = min(int(self.headers.get("Content-Length", "0")), 4 * 1024**2)
                deadline = time.monotonic() + 0.2
                while remaining > 0 and time.monotonic() < deadline:
                    self.connection.settimeout(0.05)
                    chunk = self.rfile.read1(min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)

    def _host_valid(self):
        host = self.headers.get("Host", "")
        if self.server.public_urls:
            return self._proxy_origin() is not None
        try:
            parsed = urllib.parse.urlsplit("http://" + host)
            name = (parsed.hostname or "").lower()
            if not name or parsed.username or parsed.password or parsed.path or parsed.query:
                return False
            if name == "localhost" or name.endswith(".local"):
                return True
            addr = ipaddress.ip_address(name)
            return addr.is_private or addr.is_loopback or addr.is_link_local
        except (ValueError, AttributeError):
            return False

    def _origin_valid(self):
        origin = self.headers.get("Origin")
        if not origin:
            return True
        if self.server.public_urls:
            try:
                return https_origin(origin) == self._proxy_origin()
            except ValueError:
                return False
        return origin in ("http://" + self.headers.get("Host", ""), "https://" + self.headers.get("Host", ""))

    def _body_json(self, limit=MAX_JSON):
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            raise ApiError(400, "Content-Length invalido")
        if length < 0 or length > limit:
            raise ApiError(413, "JSON muito grande ou tamanho ausente")
        raw = self.rfile.read(length)
        try:
            obj = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError):
            raise ApiError(400, "JSON invalido")
        if not isinstance(obj, dict):
            raise ApiError(400, "JSON deve ser um objeto")
        return obj

    def _session(self, required=True, admin=False, csrf=False, *, connection=None):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            pass
        item = cookie.get("survival_session")
        token = item.value if item else ""
        if not token or len(token) > 128:
            if required:
                raise ApiError(401, "Faça login para continuar")
            return None
        digest = hashlib.sha256(token.encode("ascii", errors="ignore")).hexdigest()
        db = contextlib.nullcontext(connection) if connection is not None else contextlib.closing(connect(self.server.data_dir))
        with db as con:
            row = con.execute("SELECT sessions.csrf,sessions.expires_at,users.username,users.role FROM sessions JOIN users ON sessions.username=users.username WHERE digest=?", (digest,)).fetchone()
        if not row or row["expires_at"] <= utc_ts():
            if required:
                raise ApiError(401, "Sessao expirada; entre novamente")
            return None
        if admin and row["role"] != "admin":
            raise ApiError(403, "Somente administradores")
        if csrf:
            csrf_token = self.headers.get("X-CSRF-Token", "")
            if not csrf_token.isascii() or not hmac.compare_digest(csrf_token, row["csrf"]):
                raise ApiError(403, "Token CSRF ausente ou invalido")
        return {"username": row["username"], "role": row["role"], "csrf": row["csrf"], "digest": digest}

    def _route(self, method):
        if not self._host_valid():
            raise ApiError(400, "Endereco Host nao autorizado")
        if method in ("POST", "PUT", "PATCH", "DELETE") and not self._origin_valid():
            raise ApiError(403, "Origem nao autorizada")
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)
        asset = "index.html" if path == "/" else path[1:]
        if method == "GET" and asset in STATIC_TYPES:
            return self._static(asset)
        if method == "GET" and path == "/api/health":
            return self._json(200, {"ok": True, "name": "Survival Server", "version": APP_VERSION})
        if method == "POST" and path == "/api/login":
            return self._login()
        if method == "GET" and path == "/api/me":
            session = self._session(required=False)
            return self._json(200, {"session": {"username": session["username"], "role": session["role"], "csrf": session["csrf"]} if session else None})
        if method == "POST" and path == "/api/logout":
            session = self._session(csrf=True)
            with contextlib.closing(connect(self.server.data_dir)) as con:
                con.execute("DELETE FROM sessions WHERE digest=?", (session["digest"],))
                con.commit()
            return self._json(200, {"ok": True}, {"Set-Cookie": SESSION_COOKIE_CLEAR})
        if method == "PUT" and path == "/api/me/password":
            return self._change_own_password()
        if path == "/api/settings" and method in ("GET", "PUT"):
            return self._settings(method)
        if method == "GET" and path == "/api/portal-settings":
            self._session()
            with contextlib.closing(connect(self.server.data_dir)) as con:
                settings, _ = portal_settings(con, self.server.upload_limit // 1024**2)
            return self._json(200, {
                key: settings[key]
                for key in (*PORTAL_DEFAULTS, "hidden_service_ports", "service_ports")
            })
        if path == "/api/users":
            if method == "GET":
                self._session(admin=True)
                with contextlib.closing(connect(self.server.data_dir)) as con:
                    users = [dict(user) for user in con.execute(
                        "SELECT username,role,created_at FROM users ORDER BY username"
                    )]
                return self._json(200, {"users": users})
            if method == "POST":
                return self._manage_user(method)
        if method in ("PUT", "DELETE"):
            user_path = re.fullmatch(r"/api/users/([^/]+)(/password)?", path)
            if user_path and ((method == "PUT") == bool(user_path[2])):
                return self._manage_user(method, urllib.parse.unquote(user_path[1]))
        self._session()
        if method == "GET" and path == "/api/access":
            if self.server.public_urls:
                url = self._proxy_origin()
                return self._json(200, {
                    "access_urls": [{"url": url, "kind": "lan"}],
                    "lan_enabled": True,
                    "scheme": "https",
                    "port": urllib.parse.urlsplit(url).port or 443,
                })
            return self._json(200, access_info(self.server.server_address, self.connection.getsockname()[0]))
        if path.startswith("/api/v1/"):
            return self._ruby5(method, path)
        # RUBY-EDITION-2026: start
        # RUBY-V3-ZIM-CATALOG: start
        if method == "GET" and path == "/api/ruby-zim":
            self._session()
            try:
                ruby_data = json.loads(Path(os.environ.get("SURVIVAL_RUBY_STATUS", "/run/survival-ruby/status.json")).read_text(encoding="utf-8"))
                if not abs(time.time() - ruby_data["timestamp"]) <= 120:
                    raise ValueError("stale snapshot")
                zim = ruby_data.get("zim", {"state": "unavailable"})
                if not isinstance(zim, dict):
                    raise ValueError("invalid catalog")
            except (OSError, ValueError, TypeError, KeyError):
                return self._json(503, {"error": "Catálogo indisponível"})
            return self._json(200, zim)
        # RUBY-V3-ZIM-CATALOG: end
        # RUBY4-ROUTES-BEGIN
        if method == "GET" and path == "/api/ruby4-ops":
            self._session(admin=True)
            try:
                data = json.loads(Path(os.environ.get("SURVIVAL_RUBY_OPS", "/run/survival-ruby4/ops.json")).read_text(encoding="utf-8"))
                if not abs(time.time() - data["timestamp"]) <= 900:
                    raise ValueError("stale snapshot")
            except (OSError, ValueError, KeyError, TypeError):
                return self._json(503, {"error": "Coleta indisponível"})
            return self._json(200, data)
        pin_download = method == "GET" and path == "/api/ruby4-family/pin/download"
        if pin_download or (path == "/api/ruby4-family" and method in ("GET", "POST")):
            from survival.ruby_family import apply

            with contextlib.closing(connect(self.server.data_dir)) as accounts:
                accounts.execute("BEGIN")
                user = self._session(csrf=(method == "POST"), connection=accounts)
                account_generation = accounts.execute(
                    "SELECT COALESCE(MAX(id), 0), COALESCE(MAX(action='user_delete'), 0) "
                    "FROM audit WHERE detail=? AND action IN ('user_create', 'user_delete')",
                    (user["username"],)
                ).fetchone()
            generation, was_deleted = account_generation
            user["pin_owner"] = f"{user['username']}:{generation}"
            user["pin_legacy_owner"] = None if was_deleted else user["username"]
            try:
                result = apply(self.server.data_dir, user, self._body_json(limit=128 * 1024) if method == "POST" else None)
            except PermissionError:
                return self._json(403, {"error": "Ação administrativa"})
            except (ValueError, TypeError, KeyError, OverflowError):
                return self._json(400, {"error": "Dados inválidos ou limite atingido"})
            if pin_download:
                if result["pin"] is None:
                    raise ApiError(404, "Nenhuma cópia privada de favoritos")
                return self._json(200, result["pin"], {"Content-Disposition": 'attachment; filename="favoritos-survival.json"'})
            return self._json(200, result)
        # RUBY4-ROUTES-END
        if method == "GET" and path == "/api/ruby-status":
            self._session(admin=True)
            try:
                ruby_data = json.loads(Path(os.environ.get("SURVIVAL_RUBY_STATUS", "/run/survival-ruby/status.json")).read_text(encoding="utf-8"))
                if not abs(time.time() - ruby_data["timestamp"]) <= 120:
                    raise ValueError("stale snapshot")
            except (OSError, ValueError, TypeError, KeyError):
                return self._json(503, {"error": "Coleta de métricas indisponível"})
            return self._json(200, ruby_data)
        # RUBY-EDITION-2026: end
        if method == "GET" and path == "/api/stats":
            return self._json(200, stats(self.server.data_dir))
        if method == "GET" and path == "/api/emergency":
            return self._json(200, {"plan": plan_get(self.server.data_dir)})
        if method == "PUT" and path.startswith("/api/emergency/"):
            self._session(admin=True, csrf=True)
            key = path.rsplit("/", 1)[-1]
            obj = self._body_json(limit=32 * 1024)
            try: updated = plan_update(self.server.data_dir, key, obj.get("body"))
            except ValueError as ex: raise ApiError(400, str(ex))
            session=self._session()
            audit(self.server.data_dir, session["username"], "plan_change", key)
            return self._json(200, {"ok": True, "updated_at": updated})
        if method == "GET" and path == "/api/diagnostics":
            self._session(admin=True)
            return self._json(200, diagnostics(self.server.data_dir))
        if method == "POST" and path == "/api/verify":
            self._session(admin=True,csrf=True)
            with contextlib.closing(connect(self.server.data_dir)) as con:
                try:
                    ruby_modes.check_backup_allowed(con)
                except ValueError as exc:
                    raise ApiError(409, str(exc)) from exc
            if not self.server.verify_lock.acquire(blocking=False):
                raise ApiError(409, "Já há uma verificação em andamento")
            try:
                total, failures = verify_data(self.server.data_dir, self.server.roots)
            finally:
                self.server.verify_lock.release()
            return self._json(200, {"ok": len(failures)==0, "files":total, "failures":failures[:100], "truncated":len(failures)>100})
        if method == "GET" and path == "/api/audit":
            self._session(admin=True)
            return self._json(200, {"events":audit_recent(self.server.data_dir)})
        if method == "GET" and path in ("/api/manifest", "/api/manifest/download"):
            created = dt.datetime.now(dt.timezone.utc)
            headers = None
            if path.endswith("/download"):
                headers = {"Content-Disposition": f'attachment; filename="survival_manifesto_{created.date()}.json"'}
            return self._json(200, {
                "format": "survival-server-manifest-v1",
                "created_utc": created.isoformat(),
                "files": list_files(self.server.data_dir, limit=None),
            }, headers)
        if method == "GET" and path == "/api/files":
            q = params.get("q", [""])[0]
            category = params.get("category", [""])[0]
            if category and category not in CATEGORIES and category != "Todas":
                raise ApiError(400, "Categoria invalida")
            if "page" in params or "page_size" in params:
                try:
                    page = int(params.get("page", ["1"])[0])
                    if "page_size" in params:
                        page_size = int(params["page_size"][0])
                    else:
                        with contextlib.closing(connect(self.server.data_dir)) as con:
                            settings, _ = portal_settings(con, self.server.upload_limit // 1024**2)
                        page_size = settings["page_size"]
                    if not (1 <= page <= 2**31 - 1 and 1 <= page_size <= 500):
                        raise ValueError
                except ValueError:
                    raise ApiError(400, "Página inválida ou tamanho de página fora do intervalo de 1 a 500")
                files, total = list_files(self.server.data_dir, q, category, limit=page_size,
                                          offset=(page - 1) * page_size, include_total=True)
                return self._json(200, {"files": files, "total": total, "page": page, "page_size": page_size})
            return self._json(200, {"files": list_files(self.server.data_dir, q, category)})
        if method == "POST" and path == "/api/files/upload":
            session = self._session(admin=True, csrf=True)
            return self._upload(params, session["username"])
        match = re.fullmatch(r"/api/files/([0-9a-f]{32})(?:/(download|view|metadata|preview))?", path)
        if match:
            file_id, action = match.groups()
            if method == "GET" and action in ("download", "view", "preview"):
                return self._send_file(file_id, inline=action == "view", preview=action == "preview")
            if method == "DELETE" and not action:
                self._session(admin=True, csrf=True)
                return self._delete(file_id)
            if method == "PUT" and action == "metadata":
                self._session(admin=True, csrf=True)
                obj = self._body_json()
                try:
                    cat, description = sanitize_metadata(obj.get("category", ""), obj.get("description", ""))
                except ValueError as exc:
                    raise ApiError(400, str(exc))
                with contextlib.closing(connect(self.server.data_dir)) as con:
                    con.execute("BEGIN IMMEDIATE")
                    if con.execute("SELECT 1 FROM external_refs WHERE id=?", (file_id,)).fetchone():
                        raise ApiError(403, "Metadados externos gerenciados pela indexação")
                    res = con.execute("UPDATE files SET category=?, description=? WHERE id=?", (cat, description, file_id))
                    con.commit()
                if res.rowcount == 0:
                    raise ApiError(404, "Arquivo nao encontrado")
                return self._json(200, {"ok": True})
        raise ApiError(404, "Recurso nao encontrado")

    def _visible_shortcuts(self, con, session):
        admin = session["role"] == "admin"
        ids = {row[0] for row in con.execute("""SELECT id FROM ruby_apps a WHERE ? OR NOT restricted
            OR EXISTS (SELECT 1 FROM ruby_app_acl WHERE app_id=a.id AND username=?)""",
            (admin, session["username"]))}
        settings, _ = portal_settings(con, self.server.upload_limit // 1024**2)
        ports = {8445, 8446, 8448, 8450, 8452, 8454}
        if admin:
            ports.update({8443, 8444, 8447, 8449, 8451, 9090})
        ids.update(f"legacy-{p}" for p in ports.difference(settings["hidden_service_ports"]))
        ids.update({"core-library", "core-emergency", "core-guide", "core-services", "core-apps"})
        return ids

    def _media(self, method, path):
        read = method == "GET"
        session = self._session(csrf=not read)
        user = session["username"]
        action = path.removeprefix("/api/v1/media/") if path != "/api/v1/media" else "snapshot"
        with contextlib.closing(connect(self.server.data_dir)) as con, con:
            visible = self._visible_shortcuts(con, session)
            if read and action.startswith("image/"):
                parts = action.split("/")
                if len(parts) != 3 or parts[1] not in visible | {"wallpaper"} or not ruby_media.DIGEST.fullmatch(parts[2]):
                    raise ApiError(404, "Imagem não encontrada.")
                content = ruby_media.read(con, user, parts[1], parts[2])
                if content is None:
                    raise ApiError(404, "Imagem não encontrada.")
                self._headers(200, "image/webp", len(content),
                              {"Vary": "Cookie", "Cross-Origin-Resource-Policy": "same-origin"})
                self.wfile.write(content)
                return
            if read and action == "snapshot":
                return self._json(200, ruby_media.snapshot(con, user, visible))
            if method != "POST":
                raise ApiError(405, "Método não permitido")
            body = self._body_json(ruby_media.MAX_JSON)
            try:
                slot = ruby_media.validate_action(action, body)
                if slot not in visible | {"wallpaper"}:
                    raise ApiError(404, "Atalho não encontrado.")
                kind = "wallpaper" if slot == "wallpaper" else "icon"
                content = ruby_media.prepare_image(body["bundle"], kind) if "bundle" in body else None
                # Decode outside the write lock and check access again before committing.
                con.execute("BEGIN IMMEDIATE")
                session = self._session(csrf=True, connection=con)
                visible = self._visible_shortcuts(con, session)
                if slot not in visible | {"wallpaper"}:
                    raise ApiError(404, "Atalho não encontrado.")
                ruby_media.apply(con, user, action, slot, body, content)
                if kind == "wallpaper":
                    prefs = ruby_modes.preferences(con, user, "snapshot", {})
                    if content or prefs["wallpaper"] == "personal":
                        prefs["wallpaper"] = "personal" if content else "plain"
                        ruby_modes.preferences(con, user, "save", prefs)
                result = ruby_media.snapshot(con, user, visible)
            except ValueError as exc:
                raise ApiError(400, str(exc)) from exc
        return self._json(200, result)

    def _ruby5(self, method, path):
        if path == "/api/v1/media" or path.startswith("/api/v1/media/"):
            return self._media(method, path)
        match = re.fullmatch(r"/api/v1/(dashboard|appearance|profiles|apps|hub|backup|activity|diagnostics|timers)(?:/([a-z_]+))?", path)
        if not match:
            raise ApiError(404, "Rota Ruby desconhecida")
        area, action = match[1], match[2] or "snapshot"
        reads = {"snapshot"} if area != "hub" else {"snapshot", "pages"}
        read = action in reads
        if method != ("GET" if read else "POST"):
            raise ApiError(405, "Método não permitido")
        admin_only = (
            area in ("backup", "activity", "diagnostics", "timers")
            or (area == "hub" and action != "pages")
            or (area == "profiles" and not read)
            or (area == "apps" and action not in ("snapshot", "favorite", "hide"))
        )
        session = self._session(admin=admin_only, csrf=not read)
        data = self.server.data_dir
        username, admin = session["username"], session["role"] == "admin"
        if area == "timers":
            if read:
                return self._json(200, ruby_timers.snapshot())
            body = self._body_json(4096)
            try:
                ruby_timers.request_change(action, body)
            except ruby_timers.Conflict as exc:
                raise ApiError(409, str(exc)) from exc
            except ValueError as exc:
                raise ApiError(400, str(exc)) from exc
            except ruby_timers.Unavailable as exc:
                audit(data, username, "timer_failed", action + " " + body["unit"])
                raise ApiError(503, str(exc)) from exc
            audit(data, username, "timer_" + action, body["unit"])
            return self._json(200, {"ok": True})
        if area == "activity" and read:
            return self._json(200, {"events": audit_recent(data)})
        limit = 3 * 1024 * 1024 if area in ("hub", "backup") else MAX_JSON
        body = {} if read else self._body_json(limit)
        try:
            with contextlib.closing(connect(data)) as con, con:
                if not read and (
                    area in ("appearance", "profiles") or (area == "apps" and action != "scan")
                ):
                    con.execute("BEGIN IMMEDIATE")
                    self._session(admin=admin_only, csrf=True, connection=con)
                if area == "dashboard" and read:
                    result = ruby_modes.dashboard(con, admin, self.server.ruby_telemetry)
                elif area == "diagnostics" and read:
                    settings = ruby_modes.current(con)
                    inventory = ruby_discovery.handle(data, con, username, True, "snapshot", {})
                    result = {
                        "format": "survival-ruby-diagnostics-v1",
                        "time_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                        "core_version": APP_VERSION,
                        "platform": sys.platform,
                        "integrity": con.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok",
                        "apps": len(inventory["apps"]),
                        "sources": inventory["sources"],
                        "last_scan": inventory["scanned_at"],
                        "profile": settings["name"],
                        "plugins": con.execute("SELECT count(*) FROM hub_plugins").fetchone()[0],
                        "core_backup_configured": bool(os.environ.get("SURVIVAL_CORE_BACKUP_VAULT")),
                    }
                elif area == "appearance":
                    if action == "save" and body.get("wallpaper") == "personal" and not con.execute(
                        "SELECT 1 FROM ruby_user_art WHERE username=? AND slot='wallpaper'", (username,)
                    ).fetchone():
                        raise ValueError("Envie primeiro a imagem de fundo.")
                    result = ruby_modes.preferences(con, username, action, body)
                elif area == "profiles":
                    result = ruby_modes.profiles(con, username, action, body)
                elif area == "apps":
                    if action == "scan":
                        if not ruby_modes.current(con)["allow_heavy_tasks"]:
                            raise ApiError(409, "Descoberta pausada pelo modo ativo")
                        origin = self._proxy_origin() if self.server.public_urls else "//" + self.headers["Host"]
                        body = {"host": urllib.parse.urlsplit(origin).hostname or "",
                                "addresses": ruby_discovery.interface_addresses(local_ipv4_addresses)}
                    result = ruby_discovery.handle(data, con, username, admin, action, body)
                    if admin:
                        result["policy"]["paused"] = not ruby_modes.current(con)["allow_heavy_tasks"]
                elif area == "hub":
                    if action == "review" and "url" in body and not ruby_modes.current(con)["allow_plugin_downloads"]:
                        raise ApiError(409, "O modo ativo permite instalar plugins apenas por pacote local")
                    result = ruby_hub.handle(
                        data, con, username, action, body,
                        authorize=lambda: self._session(admin=True, csrf=True, connection=con),
                    )
                elif area == "backup":
                    if action in ("create", "verify", "restore", "core"):
                        ruby_modes.check_backup_allowed(con)
                    result = ruby_backup.handle(data, con, username, action, body)
                else:
                    raise ApiError(404, "Ação Ruby desconhecida")
        except ValueError as exc:
            raise ApiError(400, str(exc)) from exc
        if not read and (area == "profiles" or (area == "apps" and action in ("policy", "scan"))):
            self.server.discovery.wake.set()
        headers = ({"Content-Disposition": 'attachment; filename="survival-diagnostico.json"'}
                   if area == "diagnostics" else None)
        return self._json(200, result, headers)

    def _static(self, name):
        path = ROOT / "static" / name
        content = path.read_bytes()
        csp = "default-src 'self'; connect-src 'self'; img-src 'self' blob: data:; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        self._headers(200, STATIC_TYPES[name], len(content), {"Content-Security-Policy": csp})
        self.wfile.write(content)

    def _login(self):
        ip = self._client_ip()
        if self.server.login_limiter.is_blocked(ip):
            raise ApiError(429, "Muitas tentativas. Aguarde cinco minutos")
        obj = self._body_json()
        # Older API clients already expect the configured lifetime in Max-Age.
        remember = obj.get("remember", True)
        if type(remember) is not bool:
            raise ApiError(400, "Preferência de sessão inválida")
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(32)
        with contextlib.closing(connect(self.server.data_dir)) as con, con:
            user = verified_user(con, obj.get("username"), obj.get("password"))
            if not user:
                self.server.login_limiter.fail(ip)
                raise ApiError(401, "Usuario ou senha incorretos")
            now = utc_ts()
            con.execute("DELETE FROM sessions WHERE expires_at<=?", (now,))
            settings, _ = portal_settings(con, self.server.upload_limit // 1024**2)
            duration = settings["session_hours"] * 3600
            # A password change or account deletion may have committed during verification.
            inserted = con.execute(
                "INSERT INTO sessions(digest,username,csrf,expires_at) "
                "SELECT ?,username,?,? FROM users WHERE username=? AND salt=? AND password_hash=?",
                (hashlib.sha256(token.encode()).hexdigest(), csrf, now + duration,
                 user["username"], user["salt"], user["password_hash"]),
            )
            if not inserted.rowcount:
                self.server.login_limiter.fail(ip)
                raise ApiError(401, "Usuario ou senha incorretos")
            record_audit(con, user["username"], "login", "successful")
        self.server.login_limiter.clear(ip)
        cookie = f"survival_session={token}; HttpOnly; SameSite=Strict; Path=/"
        if remember:
            cookie += f"; Max-Age={duration}"
        return self._json(200, {"username": user["username"], "role": user["role"]}, {"Set-Cookie": cookie})

    def _settings(self, method):
        mutating = method == "PUT"
        self._session(admin=True, csrf=mutating)
        upload_ceiling = self.server.upload_limit // 1024**2
        if mutating:
            body = self._body_json()
            expected = body.get("revision")
            if set(body) != {"settings", "revision"} or type(expected) is not int or expected < 0:
                raise ApiError(400, "Informe a revisão atual das configurações")
            try:
                proposed = validate_portal_settings(body["settings"], upload_ceiling)
            except ValueError as exc:
                raise ApiError(400, str(exc)) from exc
        with contextlib.closing(connect(self.server.data_dir)) as con, con:
            if mutating:
                con.execute("BEGIN IMMEDIATE")
                actor = self._session(admin=True, csrf=True, connection=con)
            settings, revision = portal_settings(con, upload_ceiling)
            if mutating:
                if expected != revision:
                    raise ApiError(409, "As configurações foram atualizadas. Recarregue antes de editar")
                changed = [key for key in settings if settings[key] != proposed[key]]
                if changed:
                    revision += 1
                    settings = proposed
                    con.execute(
                        "INSERT INTO portal_settings VALUES (1,?,?) "
                        "ON CONFLICT(singleton) DO UPDATE SET revision=excluded.revision,payload=excluded.payload",
                        (revision, json.dumps(settings, ensure_ascii=False)),
                    )
                    record_audit(con, actor["username"], "settings_update", ", ".join(changed))
        proxy_origin = self._proxy_origin()
        host, port = self.server.server_address
        return self._json(200, {
            "settings": settings,
            "revision": revision,
            "limits": {"upload_limit_mb": upload_ceiling},
            "deployment": {
                "data_directory": str(self.server.data_dir),
                "external_roots": [{"path": str(path), "category": category} for path, category in self.server.roots.values()],
                "lan_enabled": bool(proxy_origin) or not ipaddress.ip_address(host).is_loopback,
                "scheme": "https" if proxy_origin else "http",
                "port": (urllib.parse.urlsplit(proxy_origin).port or 443) if proxy_origin else port,
            },
        })

    def _change_own_password(self):
        actor = self._session(csrf=True)
        username = actor["username"]
        limiter = self.server.password_limiter
        if limiter.is_blocked(username):
            raise ApiError(429, "Muitas tentativas. Aguarde cinco minutos")
        body = self._body_json()
        try:
            validate_password(body.get("new_password"))
        except ValueError as exc:
            raise ApiError(400, str(exc)) from exc
        with contextlib.closing(connect(self.server.data_dir)) as con, con:
            user = verified_user(con, username, body.get("current_password"))
            if not user:
                limiter.fail(username)
                raise ApiError(403, "A senha atual está incorreta")
            try:
                salt, digest = new_password_digest(body["new_password"])
            except ValueError as exc:
                raise ApiError(400, str(exc)) from exc
            con.execute("BEGIN IMMEDIATE")
            self._session(csrf=True, connection=con)
            updated = con.execute(
                "UPDATE users SET salt=?,password_hash=? WHERE username=? AND salt=? AND password_hash=?",
                (salt, digest, username, user["salt"], user["password_hash"]),
            )
            if not updated.rowcount:
                raise ApiError(409, "As credenciais mudaram. Entre novamente")
            con.execute("DELETE FROM sessions WHERE username=?", (username,))
            record_audit(con, username, "user_password", username)
        limiter.clear(username)
        return self._json(200, {"ok": True}, {"Set-Cookie": SESSION_COOKIE_CLEAR})

    def _manage_user(self, method, username=None):
        self._session(admin=True, csrf=True)
        body = self._body_json() if method in ("POST", "PUT") else {}
        try:
            username = validate_username(body.get("username") if method == "POST" else username)
            if method == "POST":
                role = validate_role(body.get("role"))
            if method in ("POST", "PUT"):
                salt, digest = new_password_digest(body.get("password"))
        except ValueError as exc:
            raise ApiError(400, str(exc)) from exc

        with contextlib.closing(connect(self.server.data_dir)) as con, con:
            con.execute("BEGIN IMMEDIATE")
            actor = self._session(admin=True, csrf=True, connection=con)["username"]
            target = con.execute("SELECT role FROM users WHERE username=?", (username,)).fetchone()
            if method == "POST":
                if target:
                    raise ApiError(409, "Já existe uma conta com este usuário")
                insert_user(con, username, salt, digest, role)
                action = "user_create"
            else:
                if not target:
                    raise ApiError(404, "Usuário não encontrado")
                if method == "PUT":
                    con.execute("UPDATE users SET salt=?, password_hash=? WHERE username=?", (salt, digest, username))
                    action = "user_password"
                else:
                    if username == actor:
                        raise ApiError(409, "Você não pode excluir a conta em uso")
                    if target["role"] == "admin":
                        remaining_admins = con.execute(
                            "SELECT COUNT(*) FROM users WHERE role='admin' AND username<>?", (username,)
                        ).fetchone()[0]
                        if not remaining_admins:
                            raise ApiError(409, "Mantenha pelo menos um administrador")
                    ruby_discovery.forget_user(con, username)
                    con.execute("DELETE FROM users WHERE username=?", (username,))
                    action = "user_delete"
                con.execute("DELETE FROM sessions WHERE username=?", (username,))
            record_audit(con, actor, action, username)

        if method == "POST":
            return self._json(201, {"ok": True})
        if method == "PUT":
            reauthenticate = username == actor
            headers = {"Set-Cookie": SESSION_COOKIE_CLEAR} if reauthenticate else None
            return self._json(200, {"ok": True, "reauthenticate": reauthenticate}, headers)
        return self._json(200, {"ok": True})

    def _upload(self, params, username):
        filename = params.get("filename", [""])[0]
        category = params.get("category", ["Outros"])[0]
        description = params.get("description", [""])[0]
        try:
            size = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            raise ApiError(400, "Tamanho invalido")
        if size <= 0:
            raise ApiError(400, "Arquivo vazio ou Content-Length ausente")
        with contextlib.closing(connect(self.server.data_dir)) as con:
            settings, _ = portal_settings(con, self.server.upload_limit // 1024**2)
        limit_mb = settings["upload_limit_mb"]
        limit = limit_mb * 1024**2
        if size > limit:
            raise ApiError(413, f"Limite do upload: {limit_mb} MiB. Para ZIM grande, use o comando import-file")
        try:
            file_id = add_stream(self.server.data_dir, filename, self.rfile, size, category, description,
                                 limit, username=username)
        except (ValueError, OSError) as exc:
            raise ApiError(400, str(exc))
        return self._json(201, {"ok": True, "id": file_id})

    def _send_file(self, file_id, inline=False, *, preview=False):
        with contextlib.closing(connect(self.server.data_dir)) as con:
            row = con.execute(
                "SELECT f.filename,f.mime,f.size,f.sha256,e.root_key,e.relative_path,e.stamp FROM files f "
                "LEFT JOIN external_refs e ON e.id=f.id WHERE f.id=?", (file_id,),
            ).fetchone()
        if not row:
            raise ApiError(404, "Arquivo nao encontrado")
        try:
            if row["root_key"] is not None:
                stream = ext.open_file(self.server.roots, row)
            else:
                path = self.server.data_dir / "objetos" / file_id
                if path.is_symlink() or not path.is_file():
                    raise FileNotFoundError(path)
                stream = path.open("rb")
        except ValueError as exc:
            raise ApiError(409, "Arquivo externo alterado ou indisponível; reindexe") from exc
        except OSError as exc:
            raise ApiError(404, "Arquivo indisponível") from exc
        with stream:
            current = os.fstat(stream.fileno())
            if current.st_size != row["size"]:
                raise ApiError(409, "Integridade do tamanho do arquivo nao confere")
            if row["stamp"] is not None and ext.stamp(current) != row["stamp"]:
                raise ApiError(409, "Arquivo externo alterado; reindexe")
            if preview:
                return self._send_preview(file_id, row, stream, current)
            self._send_stream(stream, row, current.st_size, inline)

    def _send_preview(self, file_id, meta, stream, current):
        if meta["mime"] != "application/pdf":
            raise ApiError(415, "Prévia PDF não disponível para este formato")
        stamp = ext.stamp(current)
        try:
            png = self.server.pdf_previews.render(stream, (file_id, meta["sha256"], stamp))
        except PreviewError as exc:
            raise ApiError(exc.code, exc.message) from exc
        if ext.stamp(os.fstat(stream.fileno())) != stamp:
            raise ApiError(409, "Arquivo alterado durante a prévia")
        self._headers(200, "image/png", len(png), {"Content-Security-Policy": "default-src 'none'; sandbox"})
        self.wfile.write(png)


    def _send_stream(self, stream, meta, size, inline):
        safe_inline = inline and meta["mime"] in INLINE_MIMES
        disposition = "inline" if safe_inline else "attachment"
        filename = meta["filename"]
        encoded = urllib.parse.quote(filename, safe="")
        headers = {
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{encoded}",
            "Accept-Ranges": "bytes",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        }
        start, end = 0, size - 1
        range_header = self.headers.get("Range", "")
        code = 200
        if range_header:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
            if not m or (not m[1] and not m[2]):
                raise ApiError(416, "Intervalo de bytes invalido")
            if not m[1]:
                suffix = int(m[2])
                if suffix == 0:
                    raise ApiError(416, "Intervalo de bytes invalido")
                start = max(0, size - suffix)
            else:
                start = int(m[1])
                if m[2]:
                    end = min(size - 1, int(m[2]))
            if start > end or start >= size:
                raise ApiError(416, "Intervalo indisponivel")
            code = 206
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        remaining = end - start + 1
        self._headers(code, meta["mime"], remaining, headers)
        try:
            stream.seek(start)
            while remaining:
                chunk = stream.read(min(1024 * 1024, remaining))
                if not chunk or (meta["stamp"] is not None and ext.stamp(os.fstat(stream.fileno())) != meta["stamp"]):
                    self.close_connection = True
                    return
                self.wfile.write(chunk)
                remaining -= len(chunk)
        except OSError:
            self.close_connection = True

    def _delete(self, file_id):
        with contextlib.closing(connect(self.server.data_dir)) as con:
            con.execute("BEGIN IMMEDIATE")
            if con.execute("SELECT 1 FROM external_refs WHERE id=?",(file_id,)).fetchone():
                raise ApiError(403,"Exclusão de arquivo externo bloqueada")
            r = con.execute("DELETE FROM files WHERE id=?", (file_id,))
            con.commit()
        if r.rowcount == 0:
            raise ApiError(404, "Arquivo nao encontrado")
        (self.server.data_dir / "objetos" / file_id).unlink(missing_ok=True)
        audit(self.server.data_dir, self._session()["username"], "file_delete", file_id)
        return self._json(200, {"ok": True})

    def _safe_dispatch(self, method):
        try:
            self._route(method)
        except ApiError as exc:
            self._error(exc.code, exc.message)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            try:
                self._error(500, "Erro interno. Veja o terminal do servidor")
            except OSError:
                pass

    def do_GET(self):
        self._safe_dispatch("GET")

    def do_POST(self):
        self._safe_dispatch("POST")

    def do_PUT(self):
        self._safe_dispatch("PUT")

    def do_DELETE(self):
        self._safe_dispatch("DELETE")


def local_ipv4_addresses():
    candidates = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            # Asks the OS for a route and source address without sending a packet.
            s.connect(("192.0.2.1", 9))
            candidates.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        addresses = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM)
        candidates.extend(address[4][0] for address in addresses)
    except OSError:
        pass
    return candidates


def access_info(binding, connection_host=None):
    host, port = binding
    wildcard = host == "0.0.0.0"
    lan_enabled = not ipaddress.IPv4Address(host).is_loopback
    candidates = [connection_host, *local_ipv4_addresses()] if wildcard else [host]
    addresses = []
    for candidate in dict.fromkeys(candidates):
        if not candidate:
            continue
        ip = ipaddress.IPv4Address(candidate)
        if (ip.is_private or ip.is_link_local) and not (ip.is_loopback or ip.is_unspecified or ip.is_reserved):
            addresses.append({"url": f"http://{ip}:{port}", "kind": "lan"})
    if wildcard or not lan_enabled:
        loopback = "127.0.0.1" if wildcard else host
        addresses.append({"url": f"http://{loopback}:{port}", "kind": "loopback"})
    return {"access_urls": addresses, "lan_enabled": lan_enabled, "scheme": "http", "port": port}


def main(argv=None):
    p = argparse.ArgumentParser(description="Survival Server - biblioteca offline para sua familia")
    p.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Pasta de dados (padrao: ./dados_survival)")
    p.add_argument("--external-config", type=Path, help="JSON de raízes externas autorizadas (Linux)")
    sp = p.add_subparsers(dest="cmd", required=True)
    init = sp.add_parser("init", help="Configurar usuarios e biblioteca inicial")
    init.add_argument("--vazio", action="store_true", help="Nao importar os guias de exemplo")
    init.add_argument("--if-needed", action="store_true", help="Pular se a pasta já tiver usuários")
    add = sp.add_parser("add-user", help="Criar usuario adicional")
    add.add_argument("username")
    add.add_argument("--role", choices=("admin", "leitor"), default="leitor")
    run = sp.add_parser("run", help="Executar o servidor")
    run.add_argument("--lan", action="store_true", help="Permitir acesso pela rede Wi-Fi local")
    run.add_argument("--host", default=None, help="IP ao qual vincular (avancado)")
    run.add_argument("--port", type=int, default=8765)
    run.add_argument("--max-upload-mb", type=int, default=512)
    run.add_argument("--public-url", action="append", default=[], help="Origem HTTPS atendida por proxy local; repetível")
    scan = sp.add_parser("scan-external", help="Atualizar o catálogo externo por referência (Linux)")
    scan.add_argument("--settle-seconds", type=int, default=120, help="Idade mínima dos arquivos em segundos")
    imp = sp.add_parser("import-file", help="Importar arquivo, inclusive ZIM grande")
    imp.add_argument("path", type=Path)
    imp.add_argument("--category", choices=CATEGORIES, default="Outros")
    imp.add_argument("--description", default="")
    back = sp.add_parser("backup", help="Criar ZIP de backup (SEM criptografia)")
    back.add_argument("path", type=Path, nargs="?")
    restore = sp.add_parser("restore", help="Restaurar ZIP de backup (servidor DESLIGADO)")
    restore.add_argument("path", type=Path)
    restore.add_argument("--yes", action="store_true")
    sp.add_parser("verify", help="Validar SHA-256 de todos os arquivos")
    sp.add_parser("doctor", help="Checar SQLite, espaco livre e integridade dos arquivos")
    args = p.parse_args(argv)
    data = args.data.resolve()
    if args.cmd == "restore":
        if not args.yes:
            p.error("A restauracao substitui os dados atuais. Execute com --yes e o servidor desligado")
        previous = restore_data(data, args.path)
        print("Backup restaurado com sucesso.")
        if previous:
            print(f"Dados anteriores preservados em: {previous}")
        return 0
    args.roots = ext.load_config(args.external_config, data, CATEGORIES, ROOT) if args.external_config else {}
    if args.cmd in ("run", "backup"):
        return run_command(p, args, data)
    with data_access(data):
        return run_command(p, args, data)


def run_command(p, args, data):
    if args.cmd == "init":
        ensure_db(data)
        with contextlib.closing(connect(data)) as con:
            exists = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if exists:
            if args.if_needed:
                return 0
            p.error("A pasta ja tem usuarios. Use add-user ou escolha outra pasta --data")
        print(f"\nSURVIVAL SERVER {APP_VERSION} - Configuracao inicial\n")
        pw = getpass.getpass("Crie a SENHA do administrador (min. 10 caracteres): ")
        verify = getpass.getpass("Repita a senha: ")
        if pw != verify:
            p.error("As senhas nao coincidem")
        validate_password(pw)
        answer = input("Criar usuario de leitura 'familia'? [S/n] ").strip().lower()
        reader_pw = None
        if answer not in ("n", "nao", "não"):
            reader_pw = getpass.getpass("Senha para 'familia' (min. 10 caracteres): ")
            validate_password(reader_pw)
        add_user(data, "admin", pw, "admin")
        print("Administrador 'admin' criado.")
        if reader_pw is not None:
            add_user(data, "familia", reader_pw, "leitor")
        if not args.vazio:
            for example in sorted((ROOT / "survival" / "exemplos").glob("*.md")):
                import_file(data, example, "Guias", "Guia inicial editavel de preparacao")
        print(f"\nPronto. Dados em: {data}\nPara iniciar: python server.py run --lan\n")
    else:
        dbpath, _ = data_paths(data)
        if not dbpath.exists():
            p.error("Pasta nao inicializada. Primeiro execute: python server.py init")
        if args.cmd == "add-user":
            pw = getpass.getpass(f"Senha para {args.username}: ")
            confirm = getpass.getpass("Confirme a senha: ")
            if pw != confirm:
                p.error("Senhas nao coincidem")
            add_user(data, args.username, pw, args.role)
            print("Usuario criado")
        elif args.cmd == "scan-external":
            if not args.external_config or args.settle_seconds < 0:
                p.error("Informe --external-config e tempo não negativo")
            ensure_db(data)
            result = ext.scan(data, args.roots, connect, safe_filename, args.settle_seconds)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.cmd == "run":
            if args.port < 1024 or args.port > 65535 or args.max_upload_mb <= 0:
                p.error("Porta deve ser 1024..65535 e upload positivo")
            host = args.host or ("0.0.0.0" if args.lan else "127.0.0.1")
            server = SurvivalHTTPServer((host, args.port), data, args.max_upload_mb,
                                        roots=args.roots, public_urls=args.public_url)
            print(f"\nSURVIVAL SERVER {APP_VERSION}")
            if server.public_urls:
                for url in server.public_urls:
                    print(f"Endereço HTTPS no proxy local: {url}")
            else:
                access = access_info(server.server_address)
                for entry in access["access_urls"]:
                    label = "Rede local" if entry["kind"] == "lan" else "Este computador"
                    print(f"{label}: {entry['url']}")
                if access["lan_enabled"] and not any(entry["kind"] == "lan" for entry in access["access_urls"]):
                    print("Nenhum IPv4 local encontrado. Consulte ipconfig (Windows) ou ip -4 addr (Linux).")
                print("AVISO: HTTP local nao e criptografado. Use somente Wi-Fi de confianca; NUNCA exponha a internet.")
            print("Para parar: Ctrl+C\n")
            try:
                server.serve_forever(poll_interval=0.2)
            except KeyboardInterrupt:
                print("\nServidor encerrado")
            finally:
                server.server_close()
        elif args.cmd == "import-file":
            fid = import_file(data, args.path, args.category, args.description)
            print(f"Importado: {args.path.name} | ID {fid}")
        elif args.cmd == "backup":
            path = args.path or (data.parent / ("SurvivalServer_Backup_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S") + ".zip"))
            qty, output = backup_data(data, path)
            print(f"Backup gerado: {output} ({qty} itens incluindo banco de dados). ATENCAO: NAO CRIPTOGRAFADO")
        elif args.cmd == "doctor":
            report=diagnostics(data)
            total,failures=verify_data(data, args.roots)
            report["verified_files"]=total;report["failed_hashes"]=failures
            print(json.dumps(report,ensure_ascii=False,indent=2))
            return 0 if report["sqlite_integrity"]=="ok" and not failures else 2
        elif args.cmd == "verify":
            total, failures = verify_data(data, args.roots)
            print(f"Verificados: {total} arquivo(s). Falhas: {len(failures)}")
            for failure in failures:
                print("-", failure)
            if failures:
                return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, sqlite3.Error, zipfile.BadZipFile) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)
