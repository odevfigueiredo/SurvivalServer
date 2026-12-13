#!/usr/bin/env python3
"""Build or validate a Survival Hub content bundle without network access."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from survival import ruby_hub as hub


def read(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Não é um arquivo regular: {path.name}")
    with path.open("rb") as source:
        raw = source.read(limit + 1)
    if not 0 < len(raw) <= limit:
        raise ValueError(f"Tamanho inválido: {path.name}")
    return raw


def sign(raw, private_key):
    openssl = shutil.which("openssl")
    if not openssl:
        raise ValueError("A assinatura do pacote requer OpenSSL 3")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work / "manifest").write_bytes(raw)
        subprocess.run([openssl, "pkeyutl", "-sign", "-rawin", "-inkey", str(private_key.resolve()),
                        "-in", "manifest", "-out", "signature.ed25519"], cwd=work,
                       check=True, timeout=30, stdin=subprocess.DEVNULL)
        sig = read(work / "signature.ed25519", 64)
        if len(sig) != 64:
            raise ValueError("Use uma chave privada Ed25519")
        return sig


def build(directory, signer=None, key=None):
    manifest = hub._json(read(directory / "manifest.in.json", hub.LIMITS[hub.MANIFEST]))
    files = {"page.json": read(directory / "page.json", hub.LIMITS["page.json"])}
    hub._validate_page(hub._json(files["page.json"]))
    for name in ("README.md", "LICENSE.txt"):
        path = directory / name
        if path.exists() or path.is_symlink():
            files[name] = read(path, hub.LIMITS[name])
    manifest["artifacts"] = {name: hub._sha(data) for name, data in files.items()}
    if signer:
        manifest["signing_key"] = signer
    elif "signing_key" in manifest:
        raise ValueError("Defina a chave com --signer e --private-key")
    hub.validate_manifest(manifest)
    raw = files[hub.MANIFEST] = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    if signer:
        files["signature.ed25519"] = sign(raw, key)
    return files, hub.pack(files)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    actions = p.add_subparsers(dest="action", required=True)
    cmd = actions.add_parser("pack", help="gera um pacote local")
    cmd.add_argument("source", type=Path)
    cmd.add_argument("destination", type=Path)
    cmd.add_argument("--files", type=Path, help="diretório novo para exportar os arquivos do repositório")
    cmd.add_argument("--signer", help="identificador da chave pública cadastrada")
    cmd.add_argument("--private-key", type=Path, help="chave privada Ed25519")
    validate = actions.add_parser("verify", help="verifica manifesto, conteúdo, hashes e assinatura, se presente")
    validate.add_argument("bundle", type=Path)
    args = p.parse_args()
    try:
        if args.action == "pack":
            if bool(args.signer) != bool(args.private_key):
                raise ValueError("Use --signer e --private-key juntos")
            if args.destination.suffix != ".survivalplugin":
                raise ValueError("Use a extensão .survivalplugin")
            files, raw = build(args.source, args.signer, args.private_key)
            with args.destination.open("xb") as out:
                out.write(raw)
            if args.files:
                args.files.mkdir()
                for name, data in files.items():
                    with (args.files / name).open("xb") as out:
                        out.write(data)
            print(hub._sha(raw))
        else:
            raw = read(args.bundle, hub.MAX_BUNDLE)
            manifest, _, verified = hub.unpack(raw)
            print(json.dumps({"id": manifest["id"], "version": manifest["version"],
                              "sha256": hub._sha(raw), "signature_verified": verified,
                              "compatibility_issues": hub.compatibility(manifest)}, ensure_ascii=False))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        p.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
