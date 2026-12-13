"""Render the recovered server tree into a new staging directory for offline review."""
import argparse
import hashlib
import ipaddress
import json
from pathlib import Path, PurePosixPath
import re
import shutil

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / "rootfs"
TOKEN = re.compile(r"@([A-Z][A-Z0-9_]*)@")
ACCOUNT = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
IDENTIFIER = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
PATH = re.compile(r"/(?:[a-zA-Z0-9_.-]+/)*[a-zA-Z0-9_.-]+")
REQUIRED_PATHS = {
    "NAS_ROOT", "INSTALL_ROOT", "SERVER_DATA", "OPERATOR_HOME", "ZIM_DOWNLOADER",
    "TLS_CERT", "TLS_KEY", "NETDATA_AUTH_FILE",
}
NETWORK_IDENTIFIERS = {"HOME_UUID", "AP_UUID", "AP5_UUID"}


def require_string(cfg, name, pattern):
    value = cfg.get(name)
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"Valor inválido para {name}")
    return value


def configuration(config):
    cfg = json.loads(config.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise ValueError("A configuração deve ser um objeto JSON")
    values = {}
    for key in REQUIRED_PATHS:
        pattern = re.compile(r"/(?:[a-zA-Z0-9_. -]+/)*[a-zA-Z0-9_. -]+") if key == "SERVER_DATA" else PATH
        value = require_string(cfg, key, pattern)
        if any(part in {".", ".."} for part in PurePosixPath(value).parts):
            raise ValueError(f"Caminho inválido para {key}")
        values[key] = value
    for key in ("SERVICE_USER", "SERVICE_GROUP"):
        values[key] = require_string(cfg, key, ACCOUNT)
        if values[key] == "root":
            raise ValueError(f"Use uma conta de serviço sem privilégios em {key}")
    for key in ("SERVICE_UID", "SERVICE_GID"):
        value = cfg.get(key)
        if type(value) is not int or not 1 <= value <= 2**31 - 1:
            raise ValueError(f"ID inválido para {key}")
        values[key] = str(value)
    for key in ("WIFI_INTERFACE", "ETH_INTERFACE"):
        values[key] = require_string(cfg, key, re.compile(r"[a-zA-Z0-9_.-]{1,15}"))
    for key in NETWORK_IDENTIFIERS | {"DISK_UUID"}:
        if key in NETWORK_IDENTIFIERS and cfg.get(key, "") == "":
            values[key] = ""
        else:
            values[key] = require_string(cfg, key, IDENTIFIER)
    host_list = cfg.get("HTTPS_HOSTS")
    if not isinstance(host_list, list) or not host_list or len(host_list) > 8:
        raise ValueError("Configure de um a oito nomes DNS ou IPv4 em HTTPS_HOSTS")
    for host in host_list:
        if not isinstance(host, str) or not 1 <= len(host) <= 253 or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split(".")
        ):
            raise ValueError("Host HTTPS inválido")
    hosts = list(dict.fromkeys(host_list))
    cidrs = cfg.get("LAN_CIDRS")
    if not isinstance(cidrs, list) or len(cidrs) > 8:
        raise ValueError("LAN_CIDRS deve ser uma lista de até oito redes")
    parsed = []
    for cidr in cidrs:
        if not isinstance(cidr, str) or "/" not in cidr:
            raise ValueError("Informe redes em notação CIDR")
        network = ipaddress.ip_network(cidr, strict=True)
        if network.prefixlen == 0:
            raise ValueError("Use apenas as sub-redes confiáveis na LAN")
        parsed.append(str(network))
    values["LAN_ALLOW"] = "\n    ".join(f"allow {net};" for net in dict.fromkeys(parsed))
    values["SERVER_NAMES"] = " ".join(hosts)
    values["PRIMARY_HOST"] = hosts[0]
    for port in (8446, 8447, 8448, 8449, 8450):
        values[f"HOSTS_{port}"] = "\n    ".join(f'"{host}:{port}" 1;' for host in hosts)
    values["PUBLIC_URL_ARGS"] = " ".join(f"--public-url https://{host}:8446" for host in hosts)
    values["MOUNT_UNIT"] = values["NAS_ROOT"].strip("/").replace("-", "\\x2d").replace("/", "-") + ".mount"
    values["INSTALL_ROOT_REL"] = values["INSTALL_ROOT"].lstrip("/")
    values["SERVER_DATA_PARENT"] = str(PurePosixPath(values["SERVER_DATA"]).parent)
    return values


def render(config, output, *, maps_assets=None):
    values = configuration(config)
    if output.exists() or output.is_symlink():
        raise ValueError("A saída deve ser um diretório novo")
    files = {}
    for path in sorted(TEMPLATES.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(TEMPLATES)
        if "__pycache__" in relative.parts or relative.suffix in {".pyc", ".pyo"}:
            continue
        text = path.read_text(encoding="utf-8")
        text = TOKEN.sub(lambda match: values[match[1]], text)
        # Keep the rescue destination paths aligned with the configured installation tree.
        if relative.parts[:2] == ("opt", "survival-nas"):
            relative = Path(values["INSTALL_ROOT_REL"]) / Path(*relative.parts[2:])
        if relative in files:
            raise ValueError("Dois modelos resolvem para o mesmo destino")
        executable = relative.parts[:2] == ("usr", "local") or relative.suffix in {".py", ".sh"}
        files[relative] = (text, executable)
    project = HERE.parents[1]
    app = Path(values["INSTALL_ROOT_REL"]) / "apps/survival-server"
    package = project / "survival"
    runtime = [project / "server.py", package / "requirements-visual.txt"]
    runtime.extend(package.glob("*.py"))
    runtime.extend((package / "exemplos").glob("*.md"))
    runtime.extend(path for path in (project / "static").rglob("*") if path.is_file())
    for path in runtime:
        files[app / path.relative_to(project)] = (path.read_bytes(), False)

    # Keep entry points used by existing systemd units and external schedules.
    for script, module in (("ruby-collector", "ruby_collector"), ("ruby_backup", "ruby_backup"),
                           ("ruby_discovery", "ruby_discovery")):
        command = f'#!/usr/bin/env python3\nfrom runpy import run_module\nrun_module("survival.{module}", run_name="__main__")\n'
        files[app / (script + ".py")] = (command, True)
    # The privileged service must not import the web application's writable tree.
    files[Path("usr/local/lib/survival/timers.py")] = ((project / "survival" / "ruby_timers.py").read_bytes(), False)
    if maps_assets is not None:
        manifest = json.loads((HERE / "maps-assets.json").read_text(encoding="utf-8"))
        origin = maps_assets.resolve(strict=True)
        for name, digest in manifest.items():
            relative = PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts or "\\" in name:
                raise ValueError("Manifesto de mapas inválido")
            asset = origin.joinpath(*relative.parts)
            if asset.resolve(strict=True) != asset or not asset.is_file() or asset.stat().st_size > 32 * 1024**2:
                raise ValueError("Recurso de mapas inválido")
            data = asset.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Recurso de mapas divergente: {name}")
            files[Path(values["INSTALL_ROOT_REL"]) / "apps/survival-maps/assets" / name] = (data, False)
    output.mkdir(mode=0o700, parents=True)
    try:
        for relative, (text, executable) in files.items():
            dest = output / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(text, bytes):
                dest.write_bytes(text)
            else:
                dest.write_text(text, encoding="utf-8", newline="\n")
            if executable:
                dest.chmod(0o755)
    except OSError:
        shutil.rmtree(output)
        raise
    return len(files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--maps-assets", type=Path, help="diretório de assets originais do Survival Maps")
    args = parser.parse_args()
    try:
        count = render(args.config, args.output, maps_assets=args.maps_assets)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{count} arquivos renderizados para revisão.")
