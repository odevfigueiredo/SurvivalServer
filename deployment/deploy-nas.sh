#!/usr/bin/env bash
set -euo pipefail
umask 077

fail() { printf '%s\n' "$*" >&2; exit 1; }

if (( $# < 4 )); then
    fail 'Uso: deploy-nas.sh SOURCE_DIR APP_DIR DATA_DIR BACKUP_DIR [HTTPS_PUBLIC_URL ...]'
fi
(( EUID == 0 )) || fail 'Execute com sudo após revisar a configuração da instalação.'

source_dir=$(realpath -e -- "$1")
app_dir=$(realpath -e -- "$2")
data_dir=$(realpath -e -- "$3")
backup_dir=$(realpath -e -- "$4")
shift 4
service=${SURVIVAL_SERVICE:-survival-server.service}
service_user=${SURVIVAL_SERVICE_USER:-survivalserver}
config=${SURVIVAL_EXTERNAL_CONFIG:-/etc/survival-server-external.json}
bind=${SURVIVAL_BIND:-127.0.0.1}
port=${SURVIVAL_PORT:-8765}
upload=${SURVIVAL_MAX_UPLOAD_MB:-512}
tls_ca=${SURVIVAL_TLS_CA:-}
storage_check=${SURVIVAL_STORAGE_CHECK:-}
python=/usr/bin/python3

[[ $service =~ ^[A-Za-z0-9_.@-]+\.service$ ]] || fail 'Unidade systemd inválida.'
[[ $service_user =~ ^[A-Za-z_][A-Za-z0-9_.-]*$ ]] || fail 'Usuário de serviço inválido.'
service_uid=$(id -u -- "$service_user") || fail 'Usuário de serviço inexistente.'
(( service_uid != 0 )) || fail 'Informe um usuário de serviço sem privilégios de root.'
[[ $bind == 127.0.0.1 || $bind == 0.0.0.0 ]] || fail 'Use SURVIVAL_BIND=127.0.0.1 para acesso local ou SURVIVAL_BIND=0.0.0.0 para HTTP na LAN.'
[[ $port =~ ^[1-9][0-9]{3,4}$ && $upload =~ ^[1-9][0-9]*$ ]] || fail 'Porta ou limite de upload inválido.'
(( port >= 1024 && port <= 65535 )) || fail 'A porta deve estar entre 1024 e 65535.'
for directory in "$source_dir" "$app_dir" "$data_dir" "$backup_dir"; do
    [[ $directory != / && -d $directory && $directory != *[[:cntrl:]]* ]] || fail 'Informe diretórios existentes e válidos.'
done
[[ $app_dir != "$data_dir" && $app_dir != "$data_dir/"* && $data_dir != "$app_dir/"* ]] || fail 'Código e dados devem ficar em árvores separadas.'
[[ $backup_dir != "$data_dir" && $backup_dir != "$data_dir/"* && $backup_dir != "$app_dir" && $backup_dir != "$app_dir/"* ]] || fail 'A pasta de backup deve ficar fora do código e dos dados.'
config_dir=$(dirname -- "$config")
[[ $config == /* && $config != *[[:cntrl:]]* && -d $config_dir && $config == "$(realpath -m -- "$config")" ]] || fail 'Use um caminho absoluto e canônico de configuração, com pasta pai existente.'
[[ $(stat -c %u -- "$config_dir") == 0 ]] || fail 'A pasta de configuração deve pertencer a root.'
mode=$(stat -c %a -- "$config_dir")
(( (8#$mode & 022) == 0 )) || fail 'A pasta de configuração não pode dar escrita para grupo ou outros.'
[[ $(stat -c %u -- "$backup_dir") == 0 ]] || fail 'A pasta de backup deve pertencer a root.'
mode=$(stat -c %a -- "$backup_dir")
(( (8#$mode & 077) == 0 )) || fail 'A pasta de backup precisa ser privada, por exemplo modo 0700.'

for tool in curl flock systemctl systemd-analyze runuser; do
    command -v "$tool" >/dev/null || fail "Dependência ausente: $tool"
done
[[ -x $python ]] || fail "Dependência ausente: $python"
if [[ -n $storage_check ]]; then
    [[ $storage_check == /* && -x $storage_check && -f $storage_check ]] || fail 'Informe o caminho absoluto do verificador de armazenamento.'
    "$storage_check" check
fi

curl_options=(--fail --silent --show-error --noproxy '*' --connect-timeout 3 --max-time 5)
server_options=()
health_url="http://127.0.0.1:$port/api/health"
if (( $# )); then
    [[ $bind == 127.0.0.1 ]] || fail 'O proxy HTTPS exige SURVIVAL_BIND=127.0.0.1.'
    # URL em formato de origem canônica, sem caminho nem credenciais. O primeiro
    # endereço é usado na checagem e o proxy local deve preservar Host e porta.
    proxy_endpoint=$("$python" - "$@" <<'PY'
import re
import sys
from urllib.parse import urlsplit

for value in sys.argv[1:]:
    if not re.fullmatch(r'https://[a-z0-9.-]+(?::[1-9][0-9]{0,4})?', value):
        raise SystemExit('Use origens HTTPS canônicas com hostname ou IPv4.')
    url = urlsplit(value)
    if not url.hostname or url.port == 443:
        raise SystemExit('Informe hostname e omita a porta HTTPS padrão.')
first = urlsplit(sys.argv[1])
print(f'{first.hostname}:{first.port or 443}')
PY
    )
    for url in "$@"; do server_options+=(--public-url "$url"); done
    health_url="$1/api/health"
    curl_options+=(--proto '=https' --resolve "$proxy_endpoint:127.0.0.1")
    if [[ -n $tls_ca ]]; then
        [[ -r $tls_ca && -f $tls_ca ]] || fail 'Arquivo da CA TLS ilegível.'
        curl_options+=(--cacert "$tls_ca")
    fi
else
    [[ -z $tls_ca ]] || fail 'A CA TLS requer ao menos uma origem HTTPS.'
    curl_options+=(--proto '=http')
fi

lock_dir=/run/survivalserver-maintenance
[[ ! -L $lock_dir ]] || fail 'Diretório de bloqueio inválido.'
install -d -m 700 -o root -g root -- "$lock_dir"
exec 9>"$lock_dir/$service.lock"
flock -n 9 || fail 'Outra manutenção do SurvivalServer está em andamento.'

systemctl is-active --quiet "$service"
[[ $(systemctl show --property=User --value "$service") == "$service_user" ]] || fail 'O usuário configurado na unidade difere de SURVIVAL_SERVICE_USER.'
unit=$(systemctl show --property=FragmentPath --value "$service")
[[ -f $unit && -f $app_dir/server.py && -f $data_dir/server.sqlite3 ]] || fail 'Unidade, instalação ou banco existente não encontrado.'
grep -q '^APP_VERSION = "0.4.0"$' "$app_dir/server.py" || fail 'A instalação existente deve estar na versão 0.4.0.'
grep -q '^APP_VERSION = "0.4.1"$' "$source_dir/server.py" || fail 'A fonte deve conter a versão 0.4.1.'
drop_dir="/etc/systemd/system/$service.d"
drop="$drop_dir/50-external-library.conf"
[[ ! -L $drop_dir && ! -e $drop && ! -L $drop && ! -e $config && ! -L $config ]] || fail 'Já existe um drop-in ou configuração externa. Revise a instalação antes de prosseguir.'

# O pacote histórico altera estes arquivos de código. Os demais vêm da instalação atual.
payload=(server.py external_library.py static/app.js static/index.html)
[[ -d $app_dir/static && ! -L $app_dir/static && -d $source_dir/static && ! -L $source_dir/static ]] || fail 'Pasta estática inexistente ou simbólica.'
for entry in "${payload[@]}"; do
    [[ -f $source_dir/$entry && ! -L $source_dir/$entry && ! -L $app_dir/$entry ]] || fail "Arquivo de instalação inválido: $entry"
done

managed_size=$(du -sb -- "$data_dir" | cut -f1)
app_size=$(du -sb -- "$app_dir" | cut -f1)
available_bytes() { df -B1 --output=avail -- "$1" | tail -n 1 | tr -d ' '; }
(( $(available_bytes "$backup_dir") >= managed_size + 1073741824 )) || fail 'Espaço insuficiente para o backup com reserva de 1 GiB.'
(( $(available_bytes "$(dirname -- "$data_dir")") >= managed_size )) || fail 'Espaço insuficiente para gerar o backup temporário no volume de dados.'
(( $(available_bytes "$(dirname -- "$app_dir")") >= app_size )) || fail 'Espaço insuficiente para preparar a cópia de código.'

backup=$(mktemp -d -- "$backup_dir/survivalserver-deploy.XXXXXXXX")
suffix=${backup##*.}
previous="$app_dir.before-$suffix"
failed_app="$app_dir.failed-$suffix"
stage=$(mktemp -d -- "$app_dir.stage.XXXXXXXX")
[[ ! -e $previous && ! -L $previous && ! -e $failed_app && ! -L $failed_app ]] || fail 'Caminho de reversão já existe.'
temp_backup=$(mktemp -d -- "$(dirname -- "$data_dir")/.survivalserver-backup.XXXXXXXX")
chown -- "$service_user" "$temp_backup"
service_touched=0
config_created=0
drop_created=0
finished=0

on_exit() {
    local status=$? recovered=1
    trap - EXIT INT TERM
    set +e
    if (( !finished )); then
        if (( service_touched )); then
            printf 'Falha na atualização. Tentando restaurar a unidade e o código anteriores.\n' >&2
            if systemctl stop "$service"; then
                if (( drop_created )); then rm -f -- "$drop" || recovered=0; fi
                if (( config_created )); then rm -f -- "$config" || recovered=0; fi
                if [[ -d $previous ]]; then
                    if [[ -d $app_dir ]]; then mv -T -- "$app_dir" "$failed_app" || recovered=0; fi
                    if (( recovered )); then mv -T -- "$previous" "$app_dir" || recovered=0; fi
                fi
                systemctl daemon-reload || recovered=0
                if (( recovered )); then
                    systemctl start "$service" && systemctl is-active --quiet "$service" || recovered=0
                fi
            else
                recovered=0
            fi
            if (( !recovered )); then printf 'Reversão incompleta. Verifique a unidade e as cópias preservadas antes de iniciar o serviço.\n' >&2; fi
        fi
        printf 'Artefatos de manutenção: %s, %s, %s\n' "$backup" "$stage" "$temp_backup" >&2
    fi
    exit "$status"
}
trap on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

cp -a -- "$app_dir/." "$stage/"
chown --reference="$app_dir" -- "$stage"
chmod --reference="$app_dir" -- "$stage"
for entry in "${payload[@]}"; do
    install -m 644 -o root -g root -- "$source_dir/$entry" "$stage/$entry"
done
"$python" - "$stage/server.py" "$stage/external_library.py" <<'PY'
import ast
import sys
from pathlib import Path

for filename in sys.argv[1:]:
    ast.parse(Path(filename).read_bytes(), filename=filename)
PY
systemctl cat "$service" > "$backup/service.txt"

service_touched=1
systemctl stop "$service"
runuser -u "$service_user" -- "$python" "$app_dir/server.py" --data "$data_dir" backup "$temp_backup/data.zip"
test -s "$temp_backup/data.zip"
mv -T -- "$temp_backup/data.zip" "$backup/data.zip"
chown root:root -- "$backup/data.zip"
chmod 600 -- "$backup/data.zip"
rmdir -- "$temp_backup"
mv -T -- "$app_dir" "$previous"
mv -T -- "$stage" "$app_dir"

config_created=1
printf '{"roots": []}\n' > "$config"
chmod 644 -- "$config"
if [[ ! -d $drop_dir ]]; then install -d -m 755 -- "$drop_dir"; fi
drop_created=1
{
    printf '[Service]\nExecStart=\nExecStart='
    # Escape systemd specifiers, variable expansion, and quoted command arguments.
    for argument in "$python" -u "$app_dir/server.py" --data "$data_dir" --external-config "$config" run --host "$bind" --port "$port" --max-upload-mb "$upload" "${server_options[@]}"; do
        argument=${argument//\\/\\\\}
        argument=${argument//\"/\\\"}
        argument=${argument//%/%%}
        argument=${argument//\$/\$\$}
        printf ' "%s"' "$argument"
    done
    printf '\n'
} > "$drop"
chmod 644 -- "$drop"
systemctl daemon-reload
systemd-analyze verify "$unit"
systemctl start "$service"

healthy=0
for (( attempt=0; attempt<15; attempt++ )); do
    if health=$(curl "${curl_options[@]}" "$health_url" 2>/dev/null) &&
        "$python" -c 'import json,sys; d=json.load(sys.stdin); sys.exit(not(d.get("ok") is True and d.get("version")=="0.4.1"))' <<< "$health"; then
        healthy=1
        break
    fi
    sleep 1
done
(( healthy )) || fail 'A verificação de saúde da versão 0.4.1 falhou.'
systemctl is-active --quiet "$service"
finished=1
printf 'Atualização concluída. Código anterior: %s\nBackup privado sem criptografia: %s\n' "$previous" "$backup"
