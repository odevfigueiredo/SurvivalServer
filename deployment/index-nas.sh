#!/usr/bin/env bash
set -euo pipefail
umask 077

fail() { printf '%s\n' "$*" >&2; exit 1; }

(( $# == 4 )) || fail 'Uso: index-nas.sh APP_DIR DATA_DIR BACKUP_DIR ROOTS_JSON'
(( EUID == 0 )) || fail 'Execute com sudo após revisar o acervo.'

app_dir=$(realpath -e -- "$1")
data_dir=$(realpath -e -- "$2")
backup_dir=$(realpath -e -- "$3")
[[ -f $4 && ! -L $4 ]] || fail 'Informe um JSON com as raízes revisadas.'
roots_json=$(realpath -e -- "$4")
service=${SURVIVAL_SERVICE:-survival-server.service}
service_user=${SURVIVAL_SERVICE_USER:-survivalserver}
config=${SURVIVAL_EXTERNAL_CONFIG:-/etc/survival-server-external.json}
storage_check=${SURVIVAL_STORAGE_CHECK:-}
python=/usr/bin/python3

[[ $service =~ ^[A-Za-z0-9_.@-]+\.service$ ]] || fail 'Unidade systemd inválida.'
[[ $service_user =~ ^[A-Za-z_][A-Za-z0-9_.-]*$ ]] || fail 'Usuário de serviço inválido.'
service_uid=$(id -u -- "$service_user") || fail 'Usuário de serviço inexistente.'
(( service_uid != 0 )) || fail 'Informe um usuário de serviço sem privilégios de root.'
for directory in "$app_dir" "$data_dir" "$backup_dir"; do
    [[ $directory != / && -d $directory && $directory != *[[:cntrl:]]* ]] || fail 'Informe diretórios existentes e válidos.'
done
[[ $backup_dir != "$data_dir" && $backup_dir != "$data_dir/"* && $backup_dir != "$app_dir" && $backup_dir != "$app_dir/"* ]] || fail 'A pasta de backup deve ficar fora do código e dos dados.'
[[ $config == /* && $config != *[[:cntrl:]]* && -f $config && $config == "$(realpath -e -- "$config")" && $config != "$roots_json" ]] || fail 'Informe uma configuração ativa canônica e separada do exemplo.'
config_dir=$(dirname -- "$config")
[[ $(stat -c %u -- "$config_dir") == 0 && $(stat -c %u -- "$config") == 0 ]] || fail 'A configuração ativa e sua pasta devem pertencer a root.'
for location in "$config_dir" "$config"; do
    mode=$(stat -c %a -- "$location")
    (( (8#$mode & 022) == 0 )) || fail 'A configuração ativa e sua pasta não podem dar escrita para grupo ou outros.'
done
[[ $(stat -c %u -- "$backup_dir") == 0 ]] || fail 'A pasta de backup deve pertencer a root.'
mode=$(stat -c %a -- "$backup_dir")
(( (8#$mode & 077) == 0 )) || fail 'A pasta de backup precisa ser privada, por exemplo modo 0700.'

for tool in flock getfacl setfacl systemctl runuser nice ionice xargs; do
    command -v "$tool" >/dev/null || fail "Dependência ausente: $tool"
done
[[ -x $python ]] || fail "Dependência ausente: $python"
if [[ -n $storage_check ]]; then
    [[ $storage_check == /* && -x $storage_check && -f $storage_check ]] || fail 'Informe o caminho absoluto do verificador de armazenamento.'
    "$storage_check" check
fi

lock_dir=/run/survivalserver-maintenance
[[ ! -L $lock_dir ]] || fail 'Diretório de bloqueio inválido.'
install -d -m 700 -o root -g root -- "$lock_dir"
exec 9>"$lock_dir/$service.lock"
flock -n 9 || fail 'Outra manutenção do SurvivalServer está em andamento.'

systemctl is-active --quiet "$service"
[[ $(systemctl show --property=User --value "$service") == "$service_user" ]] || fail 'O usuário configurado na unidade difere de SURVIVAL_SERVICE_USER.'
[[ -f $data_dir/server.sqlite3 ]] || fail 'Banco existente não encontrado.'
grep -q '^APP_VERSION = "0.4.1"$' "$app_dir/server.py" || fail 'Instale primeiro o SurvivalServer 0.4.1.'

backup=$(mktemp -d -- "$backup_dir/survivalserver-index.XXXXXXXX")
cp -a -- "$config" "$backup/config.json"
install -m 600 -- "$roots_json" "$backup/roots.json"

"$python" - "$backup/config.json" "$backup/roots.json" "$app_dir" "$data_dir" "$backup_dir" <<'PY'
import ast
import json
import sys
from pathlib import Path

previous, proposed, app, data, backup = map(Path, sys.argv[1:])
if json.loads(previous.read_text(encoding='utf-8')) != {'roots': []}:
    raise SystemExit('Esta etapa inicial exige uma configuração ativa sem raízes.')
source = ast.parse((app / 'server.py').read_bytes())
categories = next(
    ast.literal_eval(statement.value)
    for statement in source.body
    if isinstance(statement, ast.Assign)
    and any(isinstance(target, ast.Name) and target.id == 'CATEGORIES' for target in statement.targets)
)
entries = json.loads(proposed.read_text(encoding='utf-8'))
if not isinstance(entries, dict) or not isinstance(entries.get('roots'), list) or not entries['roots']:
    raise SystemExit('Informe ao menos uma raiz externa revisada.')
roots = []
for entry in entries['roots']:
    if not isinstance(entry, dict) or not isinstance(entry.get('path'), str) or entry.get('category') not in categories:
        raise SystemExit('Informe caminho e categoria válida para cada raiz.')
    raw = entry['path']
    root = Path(raw)
    if not root.is_absolute() or root == Path('/') or str(root.resolve(strict=True)) != raw or not root.is_dir() or any(ord(c) < 32 or ord(c) == 127 for c in raw):
        raise SystemExit('As raízes precisam ser diretórios absolutos e canônicos, sem links ou caracteres de controle.')
    if any(root.is_relative_to(path) or path.is_relative_to(root) for path in (app, data, backup, *roots)):
        raise SystemExit('As raízes externas devem ser separadas entre si, do código, dos dados e do backup.')
    roots.append(root)
    print(f'  {root} ({entry["category"]})')
PY

printf 'Todos os usuários autenticados poderão ler o conteúdo publicado.\nConclua cópias e suspenda alterações nessas árvores durante a operação.\n'
read -r -p 'Digite PUBLICAR para confirmar: ' answer
[[ $answer == PUBLICAR ]] || exit 1

# Planeje o conjunto de ACLs sem seguir links, sem cruzar dispositivos e sem
# tocar em arquivos que o catálogo ignora por serem ocultos, especiais ou hardlinks.
"$python" - "$backup" <<'PY'
import json
import os
import stat
import sys
from contextlib import ExitStack
from pathlib import Path

backup = Path(sys.argv[1])
roots = [Path(item['path']) for item in json.loads((backup / 'roots.json').read_text(encoding='utf-8'))['roots']]

def fail(error):
    raise error

with ExitStack() as stack:
    dirs = stack.enter_context((backup / 'dirs.nul').open('wb'))
    files = stack.enter_context((backup / 'files.nul').open('wb'))
    parents = stack.enter_context((backup / 'parents.nul').open('wb'))
    ancestors = {parent for root in roots for parent in root.parents if parent != Path('/')}
    for parent in sorted(ancestors, key=lambda path: (len(path.parts), path)):
        parents.write(os.fsencode(parent) + b'\0')
    for root in roots:
        device = root.stat().st_dev
        for directory, names, filenames in os.walk(root, followlinks=False, onerror=fail):
            path = Path(directory)
            if not stat.S_ISDIR(path.lstat().st_mode):
                raise SystemExit('A árvore foi alterada durante a preparação.')
            dirs.write(os.fsencode(path) + b'\0')
            names[:] = [name for name in names if not name.startswith('.') and
                        not (path / name).is_symlink() and (path / name).lstat().st_dev == device]
            for name in filenames:
                if name.startswith('.'):
                    continue
                child = path / name
                info = child.lstat()
                if stat.S_ISREG(info.st_mode) and info.st_dev == device and info.st_nlink == 1:
                    files.write(os.fsencode(child) + b'\0')
PY

while IFS= read -r -d '' parent; do
    if ! runuser -u "$service_user" -- test -x "$parent"; then
        printf '%s\0' "$parent"
    fi
done < "$backup/parents.nul" > "$backup/traverse.nul"
cat -- "$backup/traverse.nul" "$backup/dirs.nul" "$backup/files.nul" |
    xargs -0 -r getfacl -p -n -- > "$backup/acl.txt"

pending_config=$(mktemp -- "$config_dir/.survivalserver-external.XXXXXXXX")
service_touched=0
acl_touched=0
config_touched=0
scan_attempted=0
finished=0

scan() {
    # Na primeira publicação, a árvore está em manutenção e os ajustes de ACL
    # acabaram de atualizar o ctime. Varreduras manuais mantêm os 120 segundos.
    runuser -u "$service_user" -- nice -n 15 ionice -c 3 "$python" "$app_dir/server.py" \
        --data "$data_dir" --external-config "$1" scan-external --settle-seconds 0
}

on_exit() {
    local status=$? recovered=1
    trap - EXIT INT TERM
    set +e
    if (( !finished )); then
        if (( service_touched )); then
            printf 'A publicação falhou. Tentando restaurar configuração, índice e ACLs.\n' >&2
            if systemctl stop "$service"; then
                if (( config_touched )); then
                    cp --preserve=mode,ownership -- "$backup/config.json" "$pending_config" &&
                        mv -T -- "$pending_config" "$config" || recovered=0
                fi
                if (( scan_attempted && recovered )); then
                    # A configuração inicial está vazia. A varredura só remove referências externas.
                    scan "$config" || recovered=0
                fi
                if (( acl_touched )); then setfacl --restore="$backup/acl.txt" || recovered=0; fi
                if (( recovered )); then
                    systemctl start "$service" && systemctl is-active --quiet "$service" || recovered=0
                fi
            else
                recovered=0
            fi
            if (( !recovered )); then printf 'Reversão incompleta. Revise o serviço, o catálogo e as ACLs antes de tentar novamente.\n' >&2; fi
        fi
        printf 'Cópias de configuração e ACL: %s\n' "$backup" >&2
    fi
    rm -f -- "$pending_config"
    exit "$status"
}
trap on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

install -m 644 -o root -g root -- "$backup/roots.json" "$pending_config"
service_touched=1
systemctl stop "$service"
runuser -u "$service_user" -- "$python" - "$data_dir/server.sqlite3" <<'PY'
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

with closing(sqlite3.connect(Path(sys.argv[1]).as_uri() + '?mode=ro', uri=True)) as db:
    if db.execute('SELECT 1 FROM external_refs LIMIT 1').fetchone():
        raise SystemExit('O catálogo já tem referências externas. Reconcilie a instalação antes de publicar.')
PY
acl_touched=1
# Preserve a máscara anterior de cada ACL. Se a máscara impedir leitura,
# aborte para que o operador decida explicitamente como ajustá-la.
while IFS= read -r -d '' parent; do
    if ! runuser -u "$service_user" -- test -x "$parent"; then
        setfacl -n -m "u:$service_user:--x" -- "$parent"
    fi
done < "$backup/traverse.nul"
xargs -0 -r setfacl -n -m "u:$service_user:r-x" -- < "$backup/dirs.nul"
xargs -0 -r setfacl -n -m "u:$service_user:r--" -- < "$backup/files.nul"
verify_acl='import os,sys; flags=int(sys.argv[1]); invalid=next((p for p in sys.argv[2:] if not os.access(p,flags) or os.access(p,os.W_OK)), None); sys.exit(f"O usuário do serviço precisa de leitura sem escrita: {invalid}" if invalid is not None else 0)'
xargs -0 -r runuser -u "$service_user" -- "$python" -c "$verify_acl" 5 < "$backup/dirs.nul"
xargs -0 -r runuser -u "$service_user" -- "$python" -c "$verify_acl" 4 < "$backup/files.nul"

if [[ -n $storage_check ]]; then "$storage_check" check; fi
scan_attempted=1
scan "$pending_config"
config_touched=1
mv -T -- "$pending_config" "$config"
systemctl start "$service"
systemctl is-active --quiet "$service"
finished=1
printf 'Publicação concluída. ACLs e configuração anteriores: %s\n' "$backup"
