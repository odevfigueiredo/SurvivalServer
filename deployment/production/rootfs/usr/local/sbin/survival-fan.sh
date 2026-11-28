#!/bin/bash
set -e

LAST=-1

fan_speed() {
    local T=$1

    if (( T >= 65000 )); then
        echo 100
    elif (( T >= 60000 )); then
        echo 90
    elif (( T >= 55000 )); then
        echo 70
    elif (( T >= 50000 )); then
        echo 55
    elif (( T >= 45000 )); then
        echo 40
    elif (( T >= 40000 )); then
        echo 30
    else
        echo 0
    fi
}

while true; do
    TEMP=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo invalid)

    if ! [[ "$TEMP" =~ ^[0-9]+$ ]]; then
        SPEED=100
    else
        SPEED=$(fan_speed "$TEMP")

        # Histerese de 2 graus
        if (( SPEED < LAST )); then
            SPEED=$(fan_speed "$((TEMP + 2000))")
        fi
    fi

    if (( SPEED != LAST )); then
        if (( SPEED > 0 && LAST <= 0 )); then
            /usr/sbin/i2cset -y 1 0x1a 0x64
            sleep 1
        fi

        /usr/sbin/i2cset -y 1 0x1a "$SPEED"
        echo "Temperatura: $TEMP mC | Ventoinha: $SPEED%"
        LAST=$SPEED
    fi

    sleep 3
done
