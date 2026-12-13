#!/bin/bash
set -euo pipefail

for FW in /usr/sbin/iptables /usr/sbin/ip6tables; do
    for IN in @WIFI_INTERFACE@ @ETH_INTERFACE@; do
        for OUT in docker0 br+; do
            if ! "$FW" -w -C DOCKER-USER \
                -i "$IN" -o "$OUT" \
                -m conntrack ! --ctstate ESTABLISHED,RELATED \
                -j DROP 2>/dev/null; then

                "$FW" -w -I DOCKER-USER 1 \
                    -i "$IN" -o "$OUT" \
                    -m conntrack ! --ctstate ESTABLISHED,RELATED \
                    -j DROP
            fi
        done
    done
done

echo "Survival Server - Docker Firewall aplicado"
