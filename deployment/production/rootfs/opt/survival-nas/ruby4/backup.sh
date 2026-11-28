#!/bin/bash
set -Eeuo pipefail
umask 077
export RESTIC_PASSWORD_FILE=/etc/survival-ruby4/restic.key
export GOMAXPROCS=2
BASE=@NAS_ROOT@
ROOT="$BASE/99 - Sistema/Backups do Sistema/Ruby4"
STATE=/var/lib/survival-ruby4
/usr/local/sbin/survival-storage check
# Never follow untrusted symlinks or use a fallback directory on the SD.
[[ $(realpath -e "$ROOT") == "$ROOT" && $(stat -c %u "$ROOT") == 0 && $(stat -c %a "$ROOT") == 700 ]]
export RESTIC_REPOSITORY="$ROOT/repository"
export RESTIC_CACHE_DIR="$ROOT/cache"
[[ ! -L "$RESTIC_CACHE_DIR" && ! -L "$RESTIC_REPOSITORY" ]]
install -d -m 700 "$RESTIC_CACHE_DIR"
[[ $(df -B1 --output=avail "$ROOT" | tail -1) -gt 53687091200 ]]
exec 9>"$STATE/backup.lock"
flock -n 9 || exit 1
result=error
report(){ python3 - "$result" "$STATE" <<'PY'
import json,sys,time,os
from pathlib import Path
p=Path(sys.argv[2])/'backup.json';t=p.with_suffix('.tmp');t.write_text(json.dumps({'state':sys.argv[1],'timestamp':int(time.time())}));os.replace(t,p)
PY
}
trap report EXIT
# Backup is deliberately restricted to known system files and consistent SQLite copies.
if [[ ! -e "$RESTIC_REPOSITORY/config" ]]; then [[ ${1:-backup} != check ]] || { trap - EXIT; echo "Ainda não existe backup"; exit 1; }; restic init; fi
if [[ ${1:-backup} == check ]]; then
 trap - EXIT
 restic check --read-data-subset=5%
 # Test restoration of a real catalog into a private temporary directory; never overwrite live data.
 TEST=$(mktemp -d "$ROOT/restore-test.XXXXXXXX")
 trap 'rm -rf -- "$TEST"' EXIT
 restic ls latest --tag ruby4-config --json > "$TEST/list.jsonl"
 FILE=$(python3 - "$TEST/list.jsonl" <<'PYTEST'
import json,sys
rows=[json.loads(x) for x in open(sys.argv[1])]
paths=[x['path'] for x in rows if x.get('type')=='file' and '/stage.' in x.get('path','') and x['path'].endswith('/server.sqlite3')]
if len(paths)!=1:raise SystemExit('Snapshot de catálogo não encontrado')
print(paths[0])
PYTEST
)
 restic dump latest --tag ruby4-config "$FILE" > "$TEST/catalog.sqlite3"
 python3 - "$TEST/catalog.sqlite3" <<'PYTEST'
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as c:
 assert c.execute('PRAGMA quick_check').fetchone()[0]=='ok'
 assert c.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='emergency_plan'").fetchone()[0]==1
PYTEST
 date -Is > "$STATE/last-check.txt"
 exit 0
fi
STAGE=$(mktemp -d "$ROOT/stage.XXXXXXXX")
trap 'rm -rf -- "$STAGE"; report' EXIT
python3 - "$STAGE" <<'PY'
import sqlite3,sys,contextlib
from pathlib import Path
base=Path('@SERVER_DATA@')
for name in ('server.sqlite3','ruby-family.sqlite3'):
 p=base/name
 if not p.exists() and name=='ruby-family.sqlite3':continue
 if not p.is_file() or p.resolve()!=p:raise SystemExit('Banco inválido')
 with contextlib.closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=30)) as src,contextlib.closing(sqlite3.connect(Path(sys.argv[1])/name)) as dest:
  src.backup(dest,pages=128,sleep=.1)
  if dest.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise SystemExit('Banco inconsistente')
  dest.commit()
PY
paths=(/etc/survival-nas /etc/nginx /etc/samba /etc/systemd/system /etc/fstab @INSTALL_ROOT@/apps/survival-server @INSTALL_ROOT@/apps/survival-maps @INSTALL_ROOT@/stacks /usr/local/sbin /usr/local/bin "$STAGE")
APP="$BASE/99 - Sistema/AppData"
CONF="$BASE/99 - Sistema/Configurações"
paths+=("$CONF/Navidrome/navidrome.toml" "$APP/Syncthing/config.xml" "$APP/Syncthing/cert.pem" "$APP/Syncthing/key.pem" "$APP/File Browser/config.yaml" "$APP/Kavita/config/appsettings.json")
for p in "$APP/Jellyfin/config/config/"*.xml; do [[ ! -f "$p" ]] || paths+=("$p");done
existing=(); for p in "${paths[@]}"; do [[ ! -e "$p" || -L "$p" || $(realpath -e "$p") != "$p" ]] || existing+=("$p"); done
# Avoid constantly changing full media databases and caches; no media backup is implied.
restic backup --tag ruby4-config --exclude __pycache__ --exclude '*.pyc' --exclude 'dados_survival' --exclude '.git' "${existing[@]}"
/usr/local/sbin/survival-storage check
result=ok
# No automatic deletion/pruning; review retention with administrator.
