#!/usr/bin/python3

import lgpio
import subprocess
import queue

GPIO = 4
CHIP = 0

events = queue.Queue()
start = None

def button_event(chip, gpio, level, timestamp):
    global start

    if level == 1:
        start = timestamp

    elif level == 0 and start is not None:
        duration = (timestamp - start) / 1_000_000
        start = None
        events.put(duration)

handle = lgpio.gpiochip_open(CHIP)

lgpio.gpio_claim_alert(
    handle,
    GPIO,
    lgpio.BOTH_EDGES,
    lgpio.SET_PULL_DOWN
)

callback = lgpio.callback(
    handle,
    GPIO,
    lgpio.BOTH_EDGES,
    button_event
)

print("Survival server - Power Controller iniciado", flush=True)

try:
    while True:
        duration = events.get()

        print(f"Pulso GPIO4: {duration:.2f} ms", flush=True)

        if 15 <= duration <= 30:
            print("Reinicializacao segura solicitada", flush=True)
            subprocess.run(
                ["/usr/bin/systemctl", "reboot"],
                check=True
            )

        elif 35 <= duration <= 55:
            print("Desligamento seguro solicitado", flush=True)
            subprocess.run(
                ["/usr/bin/systemctl", "poweroff"],
                check=True
            )

        else:
            print("Pulso ignorado", flush=True)

finally:
    callback.cancel()
    lgpio.gpiochip_close(handle)
