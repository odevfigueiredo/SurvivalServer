#!/bin/bash
set -euo pipefail
umask 022
[[ $(id -u) != 0 ]] || { echo 'Execute como admin'; exit 1; }
BASE='@NAS_ROOT@/04 - Biblioteca Offline/Mapas Offline/Cartas Topográficas'
URL='https://geoftp.ibge.gov.br/cartas_e_mapas/bases_cartograficas_continuas/bc25/rj/versao2018_edgv_3.0/geopackage/bc25_rj_2018_edgv3.0_2023-06-12.gpkg.zip'
NAME='bc25_rj_2018_edgv3.0_2023-06-12.gpkg.zip'
guard(){ sudo -n /usr/local/sbin/survival-storage check; [[ $(realpath -e "$BASE") == "$BASE" ]]; [[ $(df -B1 --output=avail "$BASE" | tail -1) -gt 59055800320 ]]; }
guard
DEST="$BASE/IBGE BC25 RJ"; mkdir -p "$DEST"; [[ $(realpath -e "$DEST") == "$DEST" ]]
exec 9>"$DEST/.download.lock"; flock -n 9 || exit 1
[[ ! -L "$DEST/$NAME" && ! -L "$DEST/$NAME.part" ]]
if [[ -f "$DEST/$NAME" ]];then echo 'Arquivo existente preservado';exit 0;fi
curl --proto '=https' --proto-redir '=https' --fail --location --retry 4 --retry-delay 10 --connect-timeout 20 --limit-rate 2M --continue-at - --output "$DEST/$NAME.part" "$URL"
guard
unzip -tq "$DEST/$NAME.part"
ln "$DEST/$NAME.part" "$DEST/$NAME"; rm "$DEST/$NAME.part"
sha256sum "$DEST/$NAME" > "$DEST/$NAME.sha256"
echo 'BC25 concluído. ZIP original para QGIS; ainda não é camada MapLibre.'
