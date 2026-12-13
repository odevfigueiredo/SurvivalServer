#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

mode=$1
shift
[[ $mode == backup || $mode == check ]]
: "${SURVIVAL_STORAGE_CHECK:?Informe o verificador do HD}"
: "${SURVIVAL_RUBY_BACKUP_ROOT:?Informe o destino privado do restic}"
: "${SURVIVAL_RUBY_DATA_DIR:?Informe a pasta do catálogo}"
: "${RESTIC_PASSWORD_FILE:?Informe o caminho de uma chave local protegida}"
state=${SURVIVAL_RUBY_OPS_STATE:-/var/lib/survival-ruby4}
root=$SURVIVAL_RUBY_BACKUP_ROOT

guard() {
    [[ $SURVIVAL_STORAGE_CHECK == /* && -x $SURVIVAL_STORAGE_CHECK ]]
    "$SURVIVAL_STORAGE_CHECK" check
    [[ $(realpath -e "$root") == "$root" && $(stat -c %a "$root") == 700 ]]
}
guard
[[ $(realpath -e "$state") == "$state" && $(stat -c %a "$state") == 700 ]]
[[ $(realpath -e "$RESTIC_PASSWORD_FILE") == "$RESTIC_PASSWORD_FILE" && -f $RESTIC_PASSWORD_FILE && -s $RESTIC_PASSWORD_FILE ]]
[[ $(stat -c %a "$RESTIC_PASSWORD_FILE") =~ ^[46]00$ ]]
export RESTIC_REPOSITORY="$root/repository" RESTIC_CACHE_DIR="$root/cache" GOMAXPROCS=2
[[ ! -L $RESTIC_CACHE_DIR && ! -L $RESTIC_REPOSITORY && ! -L $state/backup.lock ]]
exec 9>"$state/backup.lock"
flock -n 9

if [[ $mode == check ]]; then
    restic check --read-data-subset=5%
    scratch=$(mktemp -d "$root/restore-test.XXXXXXXX")
    trap 'rm -rf -- "$scratch"' EXIT
    restic ls latest --tag ruby4-config --json > "$scratch/list.jsonl"
    python3 - "$scratch" <<'PY'
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

scratch = Path(sys.argv[1])
wanted = {"server.sqlite3": "emergency_plan", "ruby-family.sqlite3": "checks"}
rows = [json.loads(line) for line in (scratch / "list.jsonl").read_text().splitlines()]
paths = {}
for row in rows:
    path = Path(row.get("path", ""))
    if row.get("type") == "file" and path.name in wanted and path.parent.name.startswith("stage."):
        if path.name in paths:
            raise SystemExit("Mais de uma cópia do banco no snapshot")
        paths[path.name] = str(path)
if "server.sqlite3" not in paths:
    raise SystemExit("Catálogo ausente do snapshot")
for name, path in paths.items():
    local = scratch / name
    with local.open("wb") as file:
        subprocess.run(["restic", "dump", "latest", "--tag", "ruby4-config", path], check=True, stdout=file)
    with closing(sqlite3.connect(local.as_uri() + "?mode=ro", uri=True)) as connection:
        if connection.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise SystemExit("Banco restaurado inconsistente")
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name=?", (wanted[name],)).fetchone() is None:
            raise SystemExit("Tabela esperada ausente")
PY
    guard
    date -Is > "$state/last-check.txt"
    exit 0
fi

[[ $(df -B1 --output=avail "$root" | tail -1) -gt 53687091200 ]]
install -d -m 700 "$RESTIC_CACHE_DIR"
scratch=$(mktemp -d "$root/stage.XXXXXXXX")
result=error
report() {
    python3 - "$result" "$state" <<'PY'
import json
import sys
import tempfile
import time
from pathlib import Path
state = Path(sys.argv[2])
with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=state, delete=False) as file:
    json.dump({"state": sys.argv[1], "timestamp": int(time.time())}, file)
    path = Path(file.name)
path.replace(state / "backup.json")
PY
}
trap 'rm -rf -- "$scratch"; report' EXIT

python3 - "$scratch" "$SURVIVAL_RUBY_DATA_DIR" <<'PY'
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
source = Path(sys.argv[2])
for name in ("server.sqlite3", "ruby-family.sqlite3"):
    path = source / name
    if name == "ruby-family.sqlite3" and not path.exists() and not path.is_symlink():
        continue
    if not path.is_file() or path.resolve() != path:
        raise SystemExit("Banco inválido ou caminho simbólico")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=30)) as src:
        with closing(sqlite3.connect(Path(sys.argv[1]) / name)) as dest:
            src.backup(dest, pages=128, sleep=.1)
            if dest.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise SystemExit("Cópia do banco inconsistente")
PY

config=()
for path in "$@"; do
    [[ $path == /* && -f $path && $(realpath -e "$path") == "$path" ]]
    config+=("$path")
done
guard
if [[ ! -e $RESTIC_REPOSITORY/config ]]; then
    restic init
fi
restic backup --tag ruby4-config -- "$scratch" "${config[@]}"
guard
result=ok
