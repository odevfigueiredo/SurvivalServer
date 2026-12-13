#!/usr/bin/env bash
# Atualiza somente os arquivos da aplicação. Preserva a unidade e as raízes externas.
set -euo pipefail
umask 077

fail() { printf '%s\n' "$*" >&2; exit 1; }

(( $# == 4 || $# == 5 )) || fail 'Uso: upgrade-042.sh SOURCE_DIR APP_DIR DATA_DIR BACKUP_DIR [HTTPS_PUBLIC_URL]'
(( EUID == 0 )) || fail 'Execute com sudo após revisar a configuração da instalação.'

source_dir=$(realpath -e -- "$1")
app_dir=$(realpath -e -- "$2")
data_dir=$(realpath -e -- "$3")
backup_dir=$(realpath -e -- "$4")
public_url=${5:-}
service=${SURVIVAL_SERVICE:-survival-server.service}
service_user=${SURVIVAL_SERVICE_USER:-survivalserver}
config=${SURVIVAL_EXTERNAL_CONFIG:-/etc/survival-server-external.json}
port=${SURVIVAL_PORT:-8765}
tls_ca=${SURVIVAL_TLS_CA:-}
storage_check=${SURVIVAL_STORAGE_CHECK:-}
python=/usr/bin/python3
manifest=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/baseline-041.sha256

for directory in "$source_dir" "$app_dir" "$data_dir" "$backup_dir"; do
    [[ $directory != / && -d $directory && $directory != *[[:cntrl:]]* ]] || fail 'Informe diretórios existentes e válidos.'
done
[[ $app_dir != "$data_dir" && $app_dir != "$data_dir/"* && $data_dir != "$app_dir/"* ]] || fail 'Código e dados devem ficar em árvores separadas.'
[[ $backup_dir != "$data_dir" && $backup_dir != "$data_dir/"* && $backup_dir != "$app_dir" && $backup_dir != "$app_dir/"* ]] || fail 'A pasta de backup deve ficar fora do código e dos dados.'
[[ $(stat -c %u -- "$backup_dir") == 0 ]] || fail 'A pasta de backup deve pertencer a root.'
mode=$(stat -c %a -- "$backup_dir")
(( (8#$mode & 077) == 0 )) || fail 'A pasta de backup precisa ser privada, por exemplo modo 0700.'
[[ $service =~ ^[A-Za-z0-9_.@-]+\.service$ ]] || fail 'Unidade systemd inválida.'
[[ $service_user =~ ^[A-Za-z_][A-Za-z0-9_.-]*$ ]] || fail 'Usuário de serviço inválido.'
service_uid=$(id -u -- "$service_user") || fail 'Usuário de serviço inexistente.'
(( service_uid != 0 )) || fail 'Informe um usuário de serviço sem privilégios de root.'
[[ $port =~ ^[1-9][0-9]{3,4}$ ]] && (( port >= 1024 && port <= 65535 )) || fail 'A porta deve estar entre 1024 e 65535.'

for tool in curl flock pdftoppm prlimit sha256sum systemctl; do
    command -v "$tool" >/dev/null || fail "Dependência ausente: $tool"
done
[[ -x $python ]] || fail "Dependência ausente: $python"
if [[ -n $storage_check ]]; then
    [[ $storage_check == /* && -x $storage_check && -f $storage_check ]] || fail 'Informe o caminho absoluto do verificador de armazenamento.'
    "$storage_check" check
fi

curl_options=(--disable --silent --show-error --noproxy '*' --connect-timeout 3 --max-time 5)
endpoint="http://127.0.0.1:$port"
if [[ -n $public_url ]]; then
    proxy_endpoint=$("$python" - "$public_url" <<'PY'
import re
import sys
from urllib.parse import urlsplit

value = sys.argv[1]
if not re.fullmatch(r'https://[a-z0-9.-]+(?::[1-9][0-9]{0,4})?', value):
    raise SystemExit('Informe uma origem HTTPS canônica, sem caminho nem credenciais.')
url = urlsplit(value)
if not url.hostname or url.port == 443:
    raise SystemExit('Informe hostname e omita a porta HTTPS padrão.')
print(f'{url.hostname}:{url.port or 443}')
PY
    )
    endpoint=$public_url
    curl_options+=(--proto '=https' --resolve "$proxy_endpoint:127.0.0.1")
    if [[ -n $tls_ca ]]; then
        [[ -r $tls_ca && -f $tls_ca ]] || fail 'Arquivo da CA TLS ilegível.'
        curl_options+=(--cacert "$tls_ca")
    fi
else
    [[ -z $tls_ca ]] || fail 'A CA TLS requer uma origem HTTPS.'
    curl_options+=(--proto '=http')
fi

lock_dir=/run/survivalserver-maintenance
[[ ! -L $lock_dir ]] || fail 'Diretório de bloqueio inválido.'
install -d -m 700 -o root -g root -- "$lock_dir"
exec 9>"$lock_dir/$service.lock"
flock -n 9 || fail 'Outra manutenção do SurvivalServer está em andamento.'

systemctl is-active --quiet "$service"
[[ $(systemctl show --property=User --value "$service") == "$service_user" ]] || fail 'O usuário configurado na unidade difere de SURVIVAL_SERVICE_USER.'
[[ -f $data_dir/server.sqlite3 && -s $config && -f /etc/systemd/system/$service.d/50-external-library.conf ]] || fail 'Banco, configuração externa ou drop-in da versão 0.4.1 ausente.'
[[ -d $app_dir/static && ! -L $app_dir/static && -d $source_dir/static && ! -L $source_dir/static ]] || fail 'Pasta estática inexistente ou simbólica.'
[[ -r $manifest && -f $manifest ]] || fail 'Manifesto de integridade da base 0.4.1 ausente.'
[[ -f $app_dir/external_library.py && ! -L $app_dir/external_library.py ]] || fail 'O módulo de biblioteca externa da base deve ser um arquivo regular.'
if ! (cd -- "$app_dir" && sha256sum --check --strict -- "$manifest"); then
    fail 'A base instalada diverge da revisão 09a4891. Revise os arquivos marcados pelo sha256sum e confirme a terminação LF antes de atualizar.'
fi
grep -q '^APP_VERSION = "0.4.2"$' "$source_dir/server.py" || fail 'A fonte deve conter a versão 0.4.2.'
if grep -Fq 'RUBY-EDITION-2026: start' "$source_dir/server.py"; then
    fail 'Use uma revisão servidor 0.4.2 anterior à Ruby. Consulte deployment/ruby/README.md.'
fi
[[ ! -e $app_dir/preview.py && ! -L $app_dir/preview.py ]] || fail 'Existe um preview.py na instalação anterior. Resolva a divergência antes de atualizar.'
payload=(server.py preview.py static/app.js static/index.html static/portal.css)
for file in "${payload[@]}"; do
    [[ -f $source_dir/$file && ! -L $source_dir/$file && ! -L $app_dir/$file ]] || fail "Arquivo de atualização inválido: $file"
done

available_bytes() { df -B1 --output=avail -- "$1" | tail -n 1 | tr -d ' '; }
code_bytes=$(du -sb -- "$app_dir" | cut -f1)
(( $(available_bytes "$(dirname -- "$app_dir")") >= code_bytes )) || fail 'Espaço insuficiente para preparar a cópia de código.'
backup=$(mktemp -d -- "$backup_dir/survivalserver-upgrade.XXXXXXXX")
suffix=${backup##*.}
previous="$app_dir.before-042-$suffix"
failed_app="$app_dir.failed-042-$suffix"
stage=$(mktemp -d -- "$app_dir.stage-042.XXXXXXXX")
[[ ! -e $previous && ! -L $previous && ! -e $failed_app && ! -L $failed_app ]] || fail 'Caminho de reversão já existe.'
service_touched=0
finished=0

on_exit() {
    local status=$? recovered=1
    trap - EXIT INT TERM
    set +e
    if (( !finished )); then
        if (( service_touched )); then
            printf 'Falha na atualização. Tentando restaurar apenas o código anterior.\n' >&2
            if systemctl stop "$service"; then
                if [[ -d $previous ]]; then
                    if [[ -d $app_dir ]]; then mv -T -- "$app_dir" "$failed_app" || recovered=0; fi
                    if (( recovered )); then mv -T -- "$previous" "$app_dir" || recovered=0; fi
                fi
                if (( recovered )); then
                    systemctl start "$service" && systemctl is-active --quiet "$service" || recovered=0
                fi
            else
                recovered=0
            fi
            if (( !recovered )); then printf 'Reversão incompleta. Confira a unidade e as cópias de código antes de iniciar o serviço.\n' >&2; fi
        fi
        printf 'Artefatos preservados, se gerados: %s, %s, %s\n' "$backup" "$stage" "$failed_app" >&2
    fi
    exit "$status"
}
trap on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

cp -a -- "$app_dir/." "$stage/"
chown --reference="$app_dir" -- "$stage"
chmod --reference="$app_dir" -- "$stage"
for file in "${payload[@]}"; do
    install -m 644 -o root -g root -- "$source_dir/$file" "$stage/$file"
done
"$python" - "$stage/server.py" "$stage/preview.py" <<'PY'
import ast
import sys
from pathlib import Path

for filename in sys.argv[1:]:
    ast.parse(Path(filename).read_bytes(), filename=filename)
PY

db_bytes=$(stat -c %s -- "$data_dir/server.sqlite3")
(( $(available_bytes "$backup_dir") >= db_bytes * 2 + 1073741824 )) || fail 'Espaço insuficiente para o snapshot com reserva de 1 GiB.'
service_touched=1
systemctl stop "$service"
if [[ -n $storage_check ]]; then "$storage_check" check; fi

# Snapshot SQLite, sem copiar os objetos gerenciados nem o acervo externo.
"$python" - "$data_dir/server.sqlite3" "$backup/catalog.sqlite3" <<'PY'
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

source = Path(sys.argv[1]).as_uri() + '?mode=ro'
with closing(sqlite3.connect(source, uri=True)) as src, closing(sqlite3.connect(sys.argv[2])) as dst:
    src.backup(dst)
    if dst.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
        raise SystemExit('Falha na verificação de integridade do snapshot.')
    print('Catálogo preservado:', dst.execute('SELECT COUNT(*) FROM files').fetchone()[0], 'arquivos')
PY
chmod 600 -- "$backup/catalog.sqlite3"
mv -T -- "$app_dir" "$previous"
mv -T -- "$stage" "$app_dir"
systemctl start "$service"

healthy=0
for (( attempt=0; attempt<20; attempt++ )); do
    if health=$(curl "${curl_options[@]}" --fail "$endpoint/api/health" 2>/dev/null) &&
        "$python" -c 'import json,sys; d=json.load(sys.stdin); sys.exit(not(d.get("ok") is True and d.get("version")=="0.4.2"))' <<< "$health"; then
        healthy=1
        break
    fi
    sleep 1
done
(( healthy )) || fail 'A verificação de saúde da versão 0.4.2 falhou.'
status=$(curl "${curl_options[@]}" -o /dev/null -w '%{http_code}' "$endpoint/api/stats")
[[ $status == 401 ]] || fail 'A verificação de autenticação da nova versão falhou.'
systemctl is-active --quiet "$service"
finished=1
printf 'Atualização concluída. Código anterior: %s\nSnapshot privado sem criptografia: %s\n' "$previous" "$backup"
