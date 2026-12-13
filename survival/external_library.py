"""Catálogo de arquivos externos no Linux, sem copiar ou alterar os originais."""

import contextlib
import hashlib
import json
import mimetypes
import os
import secrets
import stat
import sys
import time
from pathlib import Path


EXTENSIONS = {
    ".pdf", ".epub", ".txt", ".md", ".doc", ".docx", ".rtf", ".png", ".jpg", ".jpeg",
    ".webp", ".gif", ".mp4", ".webm", ".mp3", ".m4a", ".ogg", ".zim", ".zip", ".rar",
    ".cbz", ".cbr", ".xls", ".xlsx", ".xlsm",
}
CHUNK_BYTES = 1024 * 1024
TEXT_BYTES = 100_000


def load_config(path, data, categories, code):
    if sys.platform != "linux":
        raise ValueError("Bibliotecas externas requerem Linux")

    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(config, dict) or not isinstance(config.get("roots"), list):
        raise ValueError("Configuração externa inválida")

    roots = {}
    protected = [Path(data).resolve(), Path(code).resolve()]
    for item in config["roots"]:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("Raiz externa inválida")
        root = Path(item["path"])
        try:
            if root.anchor != "/" or root == Path("/") or root != root.resolve() or ".." in root.parts:
                raise ValueError("A raiz externa deve ser um caminho absoluto sem links")
            root_key = hashlib.sha256(os.fsencode(root)).hexdigest()
        except (OSError, RuntimeError, UnicodeError) as exc:
            raise ValueError("Não foi possível verificar o caminho da raiz externa") from exc

        if any(root.is_relative_to(other) or other.is_relative_to(root) for other in protected):
            raise ValueError("Raízes sobrepostas, código e dados internos ficam fora do catálogo externo")
        category = item.get("category")
        if not isinstance(category, str) or category not in categories:
            raise ValueError("Categoria da raiz externa inválida")
        roots[root_key] = (root, category)
        protected.append(root)
    return roots


@contextlib.contextmanager
def root_fd(root):
    flags = os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    if root.anchor != "/" or root == Path("/") or ".." in root.parts:
        raise ValueError("Caminho da raiz externa inválido")
    fd = os.open("/", flags)
    try:
        for component in root.parts[1:]:
            child = os.open(component, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def stamp(st):
    return ":".join(map(str, (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)))


def digest(stream):
    sha = hashlib.sha256()
    while chunk := stream.read(CHUNK_BYTES):
        sha.update(chunk)
    return sha.hexdigest()


def _relative_parts(relative_path):
    if not isinstance(relative_path, str):
        raise ValueError("Caminho externo inválido")
    parts = relative_path.split("/")
    if any(not part or part.startswith(".") or "\\" in part or "\x00" in part for part in parts):
        raise ValueError("Caminho externo inválido")
    try:
        relative_path.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("Caminho externo inválido") from exc
    return parts


def _identity(st):
    return st.st_dev, st.st_ino


def _eligible_file(st, device):
    return stat.S_ISREG(st.st_mode) and st.st_dev == device and st.st_nlink == 1


def _open_regular(parent, name, device, observed=None):
    if observed is None:
        observed = os.stat(name, dir_fd=parent, follow_symlinks=False)
    if not _eligible_file(observed, device):
        raise ValueError("Arquivo externo não elegível")

    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY | os.O_CLOEXEC
    fd = os.open(name, flags, dir_fd=parent)
    try:
        current = os.fstat(fd)
        if not _eligible_file(current, device) or _identity(current) != _identity(observed):
            raise ValueError("Arquivo externo alterado durante a abertura")
        return os.fdopen(fd, "rb")
    except BaseException:
        with contextlib.suppress(OSError):
            os.close(fd)
        raise


def open_file(roots, row, check=True):
    root_key = row["root_key"]
    if not isinstance(root_key, str) or root_key not in roots:
        raise ValueError("Raiz externa não autorizada")
    parts = _relative_parts(row["relative_path"])
    with root_fd(roots[root_key][0]) as parent, contextlib.ExitStack() as directories:
        root_device = os.fstat(parent).st_dev
        flags = os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        for component in parts[:-1]:
            parent = os.open(component, flags, dir_fd=parent)
            directories.callback(os.close, parent)
            if os.fstat(parent).st_dev != root_device:
                raise ValueError("Diretório em outro sistema de arquivos")
        stream = _open_regular(parent, parts[-1], root_device)

    try:
        if check and stamp(os.fstat(stream.fileno())) != row["stamp"]:
            raise ValueError("Arquivo externo alterado; reindexe")
        return stream
    except BaseException:
        stream.close()
        raise


@contextlib.contextmanager
def _scan_lock(data):
    import fcntl

    flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open(data / ".external-scan.lock", flags, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("Arquivo de trava da indexação inválido")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise OSError("Já existe uma indexação externa em andamento") from exc
        yield
    finally:
        os.close(fd)


def _raise_walk_error(error):
    raise error


def _walk_files(root_handle, device):
    for directory, dirs, files, handle in os.fwalk(
        ".", follow_symlinks=False, dir_fd=root_handle, onerror=_raise_walk_error
    ):
        if os.fstat(handle).st_dev != device:
            dirs.clear()
            continue

        eligible_dirs = []
        for name in sorted(dirs):
            try:
                _relative_parts(name)
            except ValueError:
                continue
            entry = os.stat(name, dir_fd=handle, follow_symlinks=False)
            if stat.S_ISDIR(entry.st_mode) and entry.st_dev == device:
                eligible_dirs.append(name)
        dirs[:] = eligible_dirs

        for name in sorted(files):
            if not name.startswith(".") and Path(name).suffix.lower() in EXTENSIONS:
                yield handle, name, (Path(directory) / name).as_posix()


def _scan_root(root, category, key, old, seen, changes, result, safe_filename, settle_ns):
    with root_fd(root) as root_handle:
        root_identity = _identity(os.fstat(root_handle))
        device = root_identity[0]
        for directory, name, relative in _walk_files(root_handle, device):
            pair = (key, relative)
            try:
                _relative_parts(relative)
                observed = os.stat(name, dir_fd=directory, follow_symlinks=False)
            except (FileNotFoundError, ValueError):
                result["skipped"] += 1
                continue
            except OSError:
                # A falha pode ser temporária. Uma referência anterior fica protegida.
                seen.add(pair)
                result["skipped"] += 1
                continue
            if not _eligible_file(observed, device):
                result["skipped"] += 1
                continue

            seen.add(pair)
            previous = old.get(pair)
            try:
                with _open_regular(directory, name, device, observed) as stream:
                    current = os.fstat(stream.fileno())
                    signature = stamp(current)
                    last_change = max(current.st_mtime_ns, current.st_ctime_ns)
                    if current.st_size <= 0 or time.time_ns() - last_change < settle_ns:
                        result["skipped"] += 1
                        continue
                    if previous and previous["stamp"] == signature and previous["category"] == category:
                        result["unchanged"] += 1
                        continue

                    filename = safe_filename(name)
                    sha = digest(stream)
                    index = ""
                    if Path(name).suffix.lower() in (".txt", ".md"):
                        stream.seek(0)
                        index = stream.read(TEXT_BYTES).decode("utf-8-sig", "replace")
                    if stamp(os.fstat(stream.fileno())) != signature:
                        result["skipped"] += 1
                        continue
            except (OSError, ValueError):
                result["skipped"] += 1
                continue

            file_id = previous["id"] if previous else secrets.token_hex(16)
            mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
            description = (root.name + "/" + relative)[:500]
            metadata = (filename, mime, current.st_size, sha, category, description, index)
            changes.append((file_id, metadata, key, relative, signature, int(time.time()), previous is not None))
            result["updated" if previous else "added"] += 1
        return root_identity


def scan(data, roots, connect, safe_filename, settle=120):
    if sys.platform != "linux":
        raise ValueError("Bibliotecas externas requerem Linux")
    if type(settle) is not int or settle < 0:
        raise ValueError("O tempo de espera deve ser um número inteiro não negativo")
    data = Path(data)
    result = dict(added=0, updated=0, unchanged=0, removed=0, skipped=0)

    with _scan_lock(data):
        with contextlib.closing(connect(data)) as con:
            old = {
                (row["root_key"], row["relative_path"]): dict(row)
                for row in con.execute(
                    "SELECT e.*, f.category FROM external_refs e JOIN files f ON f.id=e.id"
                )
            }
        seen, changes, root_identities = set(), [], {}
        settle_ns = settle * 10**9
        try:
            for key, (root, category) in roots.items():
                root_identities[key] = _scan_root(
                    root, category, key, old, seen, changes, result, safe_filename, settle_ns
                )
            with contextlib.closing(connect(data)) as con, con:
                con.execute("BEGIN IMMEDIATE")
                for key, (root, _category) in roots.items():
                    with root_fd(root) as handle:
                        if _identity(os.fstat(handle)) != root_identities[key]:
                            raise OSError("A raiz externa mudou durante a varredura")
                for file_id, metadata, key, relative, signature, created_at, exists in changes:
                    if exists:
                        con.execute(
                            "UPDATE files SET filename=?, mime=?, size=?, sha256=?, category=?, "
                            "description=?, search_text=? WHERE id=?",
                            (*metadata, file_id),
                        )
                        con.execute("UPDATE external_refs SET stamp=? WHERE id=?", (signature, file_id))
                    else:
                        con.execute(
                            "INSERT INTO files(id,filename,mime,size,sha256,category,description,search_text,created_at) "
                            "VALUES (?,?,?,?,?,?,?,?,?)",
                            (file_id, *metadata, created_at),
                        )
                        con.execute(
                            "INSERT INTO external_refs(id,root_key,relative_path,stamp) VALUES (?,?,?,?)",
                            (file_id, key, relative, signature),
                        )
                for pair in old.keys() - seen:
                    file_id = old[pair]["id"]
                    con.execute("DELETE FROM external_refs WHERE id=?", (file_id,))
                    con.execute("DELETE FROM files WHERE id=?", (file_id,))
                    result["removed"] += 1
        except OSError as exc:
            raise OSError("Raiz externa indisponível ou varredura incompleta; catálogo preservado") from exc
    return result
