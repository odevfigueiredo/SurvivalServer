"""Survival Hub v1. Only declarative text pages, never code, HTML or host mounts."""
from __future__ import annotations

import base64
import hashlib
import http.client
import io
import json
import os
import platform
import re
import secrets
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import zipfile
import zlib
from pathlib import Path


CORE_VERSION = "0.6.0"
MAX_BUNDLE = 512 * 1024
MAX_INSTALLED = 32
MANIFEST = "survival-plugin.json"
LIMITS = {MANIFEST: 16_384, "page.json": 65_536, "LICENSE.txt": 65_536,
          "README.md": 65_536, "signature.ed25519": 64}
ID = r"[a-z][a-z0-9-]{0,22}(?:\.[a-z][a-z0-9-]{0,22}){1,3}"
VERSION = r"(?:0|[1-9][0-9]{0,6})(?:\.(?:0|[1-9][0-9]{0,6})){2}"
REPO = r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_][A-Za-z0-9._-]{0,99})"
URL = REPO + r"(?:/tree/([0-9a-f]{40})((?:/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}){0,4}))?/?"
SHA = r"[a-f0-9]{64}"
SIGNER = r"[a-z][a-z0-9-]{0,39}"
REQUIRED = {"schema_version", "id", "name", "version", "author", "license", "description",
            "min_core_version", "architectures", "platforms", "type", "offline", "startup",
            "update_policy", "permissions", "ui", "entrypoint", "artifacts"}
_LOCK = threading.Lock()
_DOWNLOAD = threading.BoundedSemaphore(2)
_PENDING = {}  # Process-local, expires after ten minutes and never enters a backup.


def init_db(con):
    """Additive migration. Transaction and commit belong to the Core."""
    con.execute("""CREATE TABLE IF NOT EXISTS hub_plugins (
        id TEXT PRIMARY KEY, bundle BLOB NOT NULL, metadata TEXT NOT NULL,
        enabled INTEGER NOT NULL, audience TEXT NOT NULL,
        previous BLOB, previous_metadata TEXT)""")
    con.execute("""CREATE TABLE IF NOT EXISTS hub_events (
        seq INTEGER PRIMARY KEY, ts INTEGER NOT NULL, username TEXT NOT NULL,
        action TEXT NOT NULL, plugin_id TEXT NOT NULL, version TEXT NOT NULL)""")
    con.execute("""CREATE TABLE IF NOT EXISTS hub_members (
        plugin_id TEXT NOT NULL, username TEXT NOT NULL, PRIMARY KEY(plugin_id,username))""")
    con.execute("CREATE INDEX IF NOT EXISTS hub_members_user ON hub_members(username)")
    con.execute("""CREATE TRIGGER IF NOT EXISTS hub_remove_user AFTER DELETE ON users
                   BEGIN DELETE FROM hub_members WHERE username=OLD.username; END""")
    con.execute("""CREATE TRIGGER IF NOT EXISTS hub_remove_plugin AFTER DELETE ON hub_plugins
                   BEGIN DELETE FROM hub_members WHERE plugin_id=OLD.id; END""")


def _require(valid, message="Manifesto incompatível com o Survival Hub v1"):
    if not valid:
        raise ValueError(message)


def _unique(pairs):
    obj = dict(pairs)
    _require(len(obj) == len(pairs), "Chaves JSON duplicadas")
    return obj


def _json(raw):
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise ValueError("JSON UTF-8 inválido ou com chaves repetidas") from exc
    _require(isinstance(obj, dict), "O JSON deve conter um objeto")
    return obj


def _matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _text(value, limit, multiline=False):
    _require(isinstance(value, str) and 0 < len(value) <= limit and value.strip()
             and (value.replace("\n", "") if multiline else value).isprintable(),
             "Texto inválido, muito longo ou com caracteres de controle")


def validate_manifest(obj):
    _require(isinstance(obj, dict) and REQUIRED <= obj.keys() <= REQUIRED | {"repository", "signing_key"})
    _require(type(obj["schema_version"]) is int and obj["schema_version"] == 1)
    _require(_matches(obj["id"], ID) and _matches(obj["version"], VERSION)
             and _matches(obj["min_core_version"], VERSION), "ID ou versão inválida")
    for key, size in (("name", 72), ("author", 96), ("description", 360), ("license", 96)):
        _text(obj[key], size)
    if "repository" in obj:
        _require(_matches(obj["repository"], REPO), "Repositório não reconhecido")
    if "signing_key" in obj:
        _require(_matches(obj["signing_key"], SIGNER), "Identificador de chave inválido")
    _require(obj["type"] == "content" and obj["entrypoint"] == "page.json"
             and obj["startup"] == "on-demand" and obj["update_policy"] == "manual",
             "Só são aceitas páginas declarativas locais, sem código ou serviços")
    _require(obj["permissions"] == ["page.publish"], "Permissões não suportadas")
    offline = obj["offline"]
    _require(isinstance(offline, dict) and set(offline) == {"runtime", "install_from_bundle"}
             and all(v is True for v in offline.values()))
    for key, choices in (("architectures", {"arm64", "amd64", "armv7"}),
                         ("platforms", {"linux", "windows", "darwin"})):
        items = obj[key]
        _require(isinstance(items, list) and 1 <= len(items) <= len(choices)
                 and all(isinstance(k, str) and k in choices for k in items)
                 and len(set(items)) == len(items), "Plataformas ou arquiteturas inválidas")
    ui = obj["ui"]
    _require(isinstance(ui, dict) and set(ui) == {"category", "icon"})
    _text(ui["category"], 42)
    _require(ui["icon"] in ("puzzle", "books", "maps", "knowledge", "files"))
    files = obj["artifacts"]
    _require(isinstance(files, dict) and {"page.json"} <= files.keys() <= {"page.json", "LICENSE.txt", "README.md"}
             and all(_matches(v, SHA) for v in files.values()), "Arquivos ou hashes SHA-256 inválidos")
    return obj


def _validate_page(page):
    _require(set(page) == {"title", "sections"} and isinstance(page["sections"], list)
             and 1 <= len(page["sections"]) <= 16, "Página inválida")
    _text(page["title"], 96)
    for section in page["sections"]:
        _require(isinstance(section, dict) and set(section) == {"heading", "text"}, "Seção inválida")
        _text(section["heading"], 96)
        _text(section["text"], 3200, multiline=True)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _version(value):
    return tuple(map(int, value.split(".")))


def compatibility(manifest):
    machine = platform.machine().lower()
    arch = {"aarch64": "arm64", "x86_64": "amd64", "armv7l": "armv7"}.get(machine, machine)
    issues = []
    if arch not in manifest["architectures"]:
        issues.append(f"Arquitetura não suportada ({arch})")
    if platform.system().lower() not in manifest["platforms"]:
        issues.append("Sistema operacional não suportado")
    if _version(manifest["min_core_version"]) > _version(CORE_VERSION):
        issues.append(f"Requer Core {manifest['min_core_version']} ou posterior")
    return issues


def _signer(manifest, files):
    """Ed25519 keys are provisioned by the host operator, never by a bundle."""
    key_id = manifest.get("signing_key")
    if not key_id:
        return False
    trust = os.environ.get("SURVIVAL_HUB_TRUST_DIR")
    _require(trust and Path(trust).is_absolute(), "Diretório de chaves locais não configurado")
    key = Path(trust) / (key_id + ".pem")
    _require(key.is_file() and not key.is_symlink() and key.stat().st_size <= 8192,
             "Chave pública ausente ou não autorizada")
    # SubjectPublicKeyInfo prefix for Ed25519. Reject other algorithms, even if
    # pkeyutl also supports them. No user-supplied OpenSSL options or key paths.
    pem = key.read_bytes().strip().splitlines()
    _require(len(pem) >= 3 and pem[0] == b"-----BEGIN PUBLIC KEY-----"
             and pem[-1] == b"-----END PUBLIC KEY-----", "Chave pública inválida")
    der = base64.b64decode(b"".join(pem[1:-1]), validate=True)
    _require(len(der) == 44 and der.startswith(bytes.fromhex("302a300506032b6570032100")),
             "A chave deve ser Ed25519")
    openssl = shutil.which("openssl")
    _require(openssl, "Verificação Ed25519 requer OpenSSL 3 no servidor")
    try:
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "public.der").write_bytes(der)
            (folder / "manifest").write_bytes(files[MANIFEST])
            (folder / "sig").write_bytes(files["signature.ed25519"])
            result = subprocess.run([openssl, "pkeyutl", "-verify", "-pubin", "-keyform", "DER",
                                     "-inkey", "public.der", "-rawin", "-in", "manifest", "-sigfile", "sig"],
                                    cwd=folder, timeout=5, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("Não foi possível verificar a assinatura") from exc
    _require(result.returncode == 0, "Assinatura Ed25519 inválida")
    return True


def _file_names(manifest):
    names = {MANIFEST, *manifest["artifacts"]}
    if "signing_key" in manifest:
        names.add("signature.ed25519")
    return names


def pack(files):
    """Reproducible uncompressed ZIP for a known set of files."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, content in sorted(files.items()):
            _require(name in LIMITS and 0 < len(content) <= LIMITS[name], "Arquivo inválido ou excessivo")
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(entry, content)
    return buf.getvalue()


def unpack(raw):
    # Never extract files. Bound the central directory before ZipFile allocates
    # entries, then check paths, Unix mode, declared sizes, ratio, CRC and hashes.
    _require(0 < len(raw) <= MAX_BUNDLE and raw.startswith(b"PK\x03\x04")
             and raw.count(b"PK\x01\x02") <= len(LIMITS), "Pacote inválido ou acima de 512 KiB")
    files = {}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            for item in archive.infolist():
                name = item.filename
                _require(name in LIMITS and name not in files and item.orig_filename == name
                         and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                         and not (item.flag_bits & 1)
                         and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                         and 0 < item.file_size <= min(LIMITS[name], item.compress_size * 100),
                         "Entrada ZIP inválida, repetida ou excessiva")
                files[name] = archive.read(item)
                _require(len(files[name]) == item.file_size, "Entrada ZIP incompleta")
    except (zipfile.BadZipFile, NotImplementedError, EOFError, OSError, zlib.error, OverflowError) as exc:
        raise ValueError("Pacote ZIP corrompido ou não suportado") from exc
    _require(MANIFEST in files, "Falta survival-plugin.json")
    manifest = validate_manifest(_json(files[MANIFEST]))
    _require(set(files) == _file_names(manifest), "Arquivos divergentes do manifesto")
    for name, expected in manifest["artifacts"].items():
        _require(expected == _sha(files[name]), "Falha de integridade SHA-256")
    page = _json(files["page.json"])
    _validate_page(page)
    return manifest, page, _signer(manifest, files)



def _fetch(host, path, limit, *, accept="application/vnd.github+json", missing=False):
    # The host is always chosen by our adapter. No redirects, proxy variables,
    # credentials, local addresses, URL schemes or ports supplied by the uploader.
    con = http.client.HTTPSConnection(host, timeout=5)
    try:
        con.request("GET", path, headers={"User-Agent": "Survival-Hub/1", "Accept": accept,
                                          "Accept-Encoding": "identity"})
        response = con.getresponse()
        if missing and response.status == 404:
            return None
        _require(response.status == 200, f"GitHub retornou HTTP {response.status}")
        raw = response.read(limit + 1)
        _require(0 < len(raw) <= limit, "Resposta ausente ou grande demais")
        return raw
    except (http.client.HTTPException, OSError) as exc:
        raise ValueError("Falha de conexão TLS com GitHub") from exc
    finally:
        con.close()


def _remote(url):
    match = re.fullmatch(URL, url) if isinstance(url, str) and len(url) <= 420 else None
    _require(match, "Use https://github.com/dono/repositorio ou um link /tree/COMMIT")
    owner, repo, revision, subdir = match.groups()
    project = f"{owner}/{repo}"
    if revision is None:
        release = _fetch("api.github.com", f"/repos/{project}/releases/latest", 262_144, missing=True)
        tag = _json(release).get("tag_name") if release else None
        if release:
            _require(_matches(tag, r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}"),
                     "Tag não suportada. Informe o commit completo no link /tree/COMMIT")
        if tag:
            ref = _json(_fetch("api.github.com", f"/repos/{project}/git/ref/tags/{tag}", 16_384))
            target = ref.get("object")
            for _ in range(4):
                _require(isinstance(target, dict) and _matches(target.get("sha"), r"[0-9a-f]{40}"),
                         "Tag de versão inválida")
                if target.get("type") == "commit":
                    revision = target["sha"]
                    break
                _require(target.get("type") == "tag", "A tag precisa apontar para um commit")
                target = _json(_fetch("api.github.com", f"/repos/{project}/git/tags/{target['sha']}", 32_768)).get("object")
        else:
            sha = _fetch("api.github.com", f"/repos/{project}/commits/HEAD", 42,
                         accept="application/vnd.github.sha")
            revision = sha.decode("ascii", errors="replace").strip()
        _require(_matches(revision, r"[0-9a-f]{40}"), "GitHub não retornou um commit fixado")
    prefix = f"/{project}/{revision}{subdir or ''}/"
    raw = _fetch("raw.githubusercontent.com", prefix + MANIFEST, LIMITS[MANIFEST],
                 accept="application/octet-stream", missing=True)
    _require(raw is not None, "O commit não contém survival-plugin.json no diretório informado")
    manifest = validate_manifest(_json(raw))
    _require(not manifest.get("repository") or manifest["repository"].lower() == f"https://github.com/{project}".lower(),
             "O repositório declarado no manifesto difere da origem")
    files = {MANIFEST: raw}
    for name in _file_names(manifest) - {MANIFEST}:
        files[name] = _fetch("raw.githubusercontent.com", prefix + name, LIMITS[name],
                             accept="application/octet-stream")
    return pack(files), f"https://github.com/{project}/tree/{revision}{subdir or ''}"


def _metadata(manifest, page, source, bundle, verified):
    return {
        **{k: manifest[k] for k in ("id", "name", "version", "author", "license",
                                    "description", "permissions", "architectures", "platforms", "offline")},
        "page": page, "category": manifest["ui"]["category"], "icon": manifest["ui"]["icon"],
        "source": source, "sha256": _sha(bundle), "verified": verified,
    }


def _snapshot(con):
    members = {}
    for row in con.execute("SELECT plugin_id,username FROM hub_members ORDER BY username"):
        members.setdefault(row["plugin_id"], []).append(row["username"])
    plugins = []
    for row in con.execute("""SELECT id,metadata,enabled,audience,previous IS NOT NULL AS can_rollback
                              FROM hub_plugins ORDER BY id"""):
        audience = json.loads(row["audience"])
        plugins.append({**json.loads(row["metadata"]), "enabled": bool(row["enabled"]),
                        "rollback": bool(row["can_rollback"]),
                        "audience": members.get(row["id"], []) if audience == "selected" else audience})
    events = [dict(row) for row in con.execute(
        "SELECT ts,username,action,plugin_id,version FROM hub_events ORDER BY seq DESC LIMIT 30"
    )]
    return {"plugins": plugins, "events": events}


def _pages(con, user, role):
    plugins = []
    for row in con.execute("""SELECT metadata FROM hub_plugins WHERE enabled=1 AND (
                            ?='admin' OR audience=? OR (audience=? AND EXISTS (
                            SELECT 1 FROM hub_members WHERE plugin_id=hub_plugins.id AND username=?)))
                            ORDER BY id""", (role, json.dumps("all"), json.dumps("selected"), user)):
        meta = json.loads(row["metadata"])
        plugins.append({k: meta[k] for k in ("id", "name", "version", "description", "category", "icon", "page")})
    return {"plugins": plugins}


def _review(con, account, body):
    if set(body) == {"url"}:
        _require(_DOWNLOAD.acquire(blocking=False), "O Hub já está analisando origens externas. Tente novamente.")
        try:
            bundle, source = _remote(body["url"])
        finally:
            _DOWNLOAD.release()
    elif set(body) == {"bundle"}:
        encoded = body["bundle"]
        _require(isinstance(encoded, str) and len(encoded) <= 4 * ((MAX_BUNDLE + 2) // 3),
                 "Pacote acima de 512 KiB")
        try:
            bundle = base64.b64decode(encoded, validate=True)
        except ValueError as exc:
            raise ValueError("Pacote base64 inválido") from exc
        source = "offline"
    else:
        raise ValueError("Informe exatamente uma URL pública do GitHub ou um pacote offline")
    manifest, page, verified = unpack(bundle)
    meta = _metadata(manifest, page, source, bundle, verified)
    issues = compatibility(manifest)
    existing = con.execute("SELECT metadata FROM hub_plugins WHERE id=?", (meta["id"],)).fetchone()
    old = json.loads(existing["metadata"]) if existing else None
    if old and (_version(old["version"]) > _version(meta["version"]) or (
            old["version"] == meta["version"] and old["sha256"] != meta["sha256"])):
        issues.append("Versão inferior ou reutilizada com conteúdo diferente. Use a reversão para voltar.")
    ticket = None
    if not issues:
        ticket = secrets.token_urlsafe(32)
        now = time.monotonic()
        with _LOCK:
            for token, (_, expiry, *_rest) in tuple(_PENDING.items()):
                if expiry <= now:
                    del _PENDING[token]
            while len(_PENDING) >= 16:
                del _PENDING[next(iter(_PENDING))]
            _PENDING[ticket] = (account, now + 600, bundle, meta, old["sha256"] if old else None)
    return {"ticket": ticket, "plugin": meta, "compatible": not issues, "issues": issues, "verified": verified}


def _event(con, user, action, identity, version):
    con.execute("INSERT INTO hub_events(ts,username,action,plugin_id,version) VALUES(?,?,?,?,?)",
                (int(time.time()), user, action, identity, version))
    con.execute("DELETE FROM hub_events WHERE seq <= (SELECT MAX(seq)-100 FROM hub_events)")


def _actor(con, user):
    row = con.execute("SELECT role,salt FROM users WHERE username=?", (user,)).fetchone()
    _require(row, "Conta desconhecida")
    return row


def _transaction(con, account, authorize):
    if not con.in_transaction:
        con.execute("BEGIN IMMEDIATE")
    if authorize:
        authorize()
    row = _actor(con, account[1])
    _require(row["role"] == "admin" and row["salt"] == account[2],
             "A conta mudou durante a operação. Faça login novamente.")


def _installed(con, identity):
    _require(_matches(identity, ID), "ID inválido")
    row = con.execute("SELECT * FROM hub_plugins WHERE id=?", (identity,)).fetchone()
    _require(row is not None, "Plugin não instalado")
    return row


def _install(con, account, body, authorize):
    _require(set(body) == {"ticket", "sha256", "permissions", "confirm"} and body["confirm"] is True
             and _matches(body["ticket"], r"[A-Za-z0-9_-]{43}"), "Confirme a versão e as permissões exatas")
    with _LOCK:
        request = _PENDING.get(body["ticket"])
    _require(request and request[0] == account and request[1] > time.monotonic(),
             "Revisão expirada ou não autorizada. Analise o pacote novamente")
    _, _, bundle, meta, expected = request
    _require(body["sha256"] == meta["sha256"] and body["permissions"] == meta["permissions"],
             "A confirmação diverge da revisão exibida")
    manifest, page, verified = unpack(bundle)
    _require(not compatibility(manifest), "A compatibilidade mudou. Analise o pacote novamente")
    meta = _metadata(manifest, page, meta["source"], bundle, verified)
    _transaction(con, account, authorize)
    existing = con.execute("SELECT * FROM hub_plugins WHERE id=?", (meta["id"],)).fetchone()
    old = json.loads(existing["metadata"]) if existing else None
    _require((old["sha256"] if old else None) == expected,
             "Plugin alterado depois da revisão. Analise o pacote novamente")
    with _LOCK:
        _require(_PENDING.pop(body["ticket"], None) is request, "Revisão já utilizada. Analise novamente.")
    identity = meta["id"]
    if existing is None:
        _require(con.execute("SELECT count(*) FROM hub_plugins").fetchone()[0] < MAX_INSTALLED,
                 "O limite de 32 plugins instalados foi atingido")
        con.execute("INSERT INTO hub_plugins(id,bundle,metadata,enabled,audience) VALUES (?,?,?,1,?)",
                    (identity, bundle, json.dumps(meta, ensure_ascii=False), json.dumps("all")))
        _event(con, account[1], "install", identity, meta["version"])
    elif old["sha256"] != meta["sha256"]:
        con.execute("""UPDATE hub_plugins SET previous=bundle,previous_metadata=metadata,
                       bundle=?,metadata=? WHERE id=?""",
                    (bundle, json.dumps(meta, ensure_ascii=False), identity))
        _event(con, account[1], "update", identity, meta["version"])
    return _snapshot(con)


def handle(data, con, user, action, body, *, authorize=None):
    """Mutation dispatcher. HTTP callers also check session, origin and CSRF."""
    row = _actor(con, user)
    role = row["role"]
    account = (str(Path(data).resolve()), user, row["salt"])
    if action == "pages":
        return _pages(con, user, role)
    _require(role == "admin", "Somente administradores podem gerenciar plugins")
    _require(isinstance(body, dict), "Os dados devem ser um objeto JSON")
    if action == "snapshot":
        return _snapshot(con)
    if action == "review":
        return _review(con, account, body)
    if action == "install":
        return _install(con, account, body, authorize)
    if action == "export":
        _require(set(body) == {"id"}, "Informe o ID do plugin")
        plugin = _installed(con, body["id"])
        meta = json.loads(plugin["metadata"])
        _require(_sha(plugin["bundle"]) == meta["sha256"], "Pacote instalado corrompido")
        return {"filename": f"{meta['id']}-{meta['version']}.survivalplugin",
                "bundle": base64.b64encode(plugin["bundle"]).decode("ascii")}
    _require(action in ("enable", "disable", "remove", "rollback", "audience"), "Operação desconhecida")
    expected = {"id", "confirm", "audience"} if action == "audience" else {"id", "confirm"}
    _require(set(body) == expected and body["confirm"] is True, "Confirme a operação")
    _transaction(con, account, authorize)
    identity = body["id"]
    plugin = _installed(con, identity)
    meta = json.loads(plugin["metadata"])
    if action == "remove":
        con.execute("DELETE FROM hub_plugins WHERE id=?", (identity,))
    elif action == "rollback":
        _require(plugin["previous"] and plugin["previous_metadata"], "Não há revisão anterior")
        previous = json.loads(plugin["previous_metadata"])
        _require(_sha(plugin["previous"]) == previous["sha256"], "Revisão anterior corrompida")
        m, p, verified = unpack(plugin["previous"])
        _require(not compatibility(m), "Revisão anterior incompatível")
        meta = _metadata(m, p, previous["source"], plugin["previous"], verified)
        con.execute("""UPDATE hub_plugins SET bundle=previous,metadata=?,previous=NULL,previous_metadata=NULL
                       WHERE id=?""", (json.dumps(meta, ensure_ascii=False), identity))
    elif action == "audience":
        audience = body["audience"]
        _require(audience in ("all", "admin") or (
            isinstance(audience, list) and len(audience) <= 32 and all(
                isinstance(member, str) and con.execute("SELECT 1 FROM users WHERE username=?", (member,)).fetchone()
                for member in audience
            )
        ), "Selecione todos, apenas administradores ou até 32 contas existentes")
        con.execute("DELETE FROM hub_members WHERE plugin_id=?", (identity,))
        if isinstance(audience, list):
            con.executemany("INSERT INTO hub_members(plugin_id,username) VALUES (?,?)",
                            ((identity, name) for name in sorted(set(audience))))
            audience = "selected"
        con.execute("UPDATE hub_plugins SET audience=? WHERE id=?", (json.dumps(audience), identity))
    else:
        if action == "enable":
            _require(_sha(plugin["bundle"]) == meta["sha256"], "Pacote instalado corrompido")
            m, _, verified = unpack(plugin["bundle"])
            _require(not compatibility(m), "Plugin incompatível")
            meta["verified"] = verified
        con.execute("UPDATE hub_plugins SET enabled=?,metadata=? WHERE id=?",
                    (int(action == "enable"), json.dumps(meta, ensure_ascii=False), identity))
    _event(con, user, action, identity, meta["version"])
    return _snapshot(con)
