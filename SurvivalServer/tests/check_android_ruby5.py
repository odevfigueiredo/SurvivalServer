"""Validate the Android client in a disposable Android emulator."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch
import xml.etree.ElementTree as ET

from check_visual_ruby5 import seed, PASSWORD
import server


PACKAGE = "br.dev.odevfigueiredo.survivalserver.ruby5"
ACTIVITY = PACKAGE + "/br.dev.odevfigueiredo.survivalserver.MainActivity"


def check(args):
    if not re.fullmatch(r"emulator-[0-9]+", args.serial):
        raise ValueError("Use somente um emulador descartável")
    def adb(*fields):
        return subprocess.check_output([str(args.adb), "-s", args.serial, *map(str, fields)], timeout=25)

    def snapshot():
        remote = "/data/local/tmp/ruby5-automator.xml"
        try:
            result = adb("shell", "uiautomator", "dump", remote)
        except subprocess.CalledProcessError as error:
            if error.returncode == 137:  # Android encerrou o coletor durante a transição.
                return []
            raise
        if b"dumped" not in result:
            return []
        return list(ET.fromstring(adb("shell", "cat", remote)).iter("node"))

    def touch(node):
        x, y, end_x, end_y = map(int, re.findall(r"\d+", node.get("bounds")))
        adb("shell", "input", "tap", (x + end_x) // 2, (y + end_y) // 2)

    def find(predicate, description):
        for _ in range(8):
            nodes = snapshot()
            for node in nodes:
                if predicate(node):
                    return node
            for node in nodes:
                if node.get("text") == "Close app":
                    touch(node)
            time.sleep(.5)
        raise ValueError(f"Elemento ausente no emulador: {description}")

    def label(name, starts=False):
        expected = name.casefold()
        def matches(node):
            texts = [(node.get(key) or "").casefold() for key in ("text", "content-desc")]
            return any(word.startswith(expected) for word in texts) if starts else expected in texts
        return find(matches, name)

    def edit(password=False):
        return find(lambda node: node.get("class") == "android.widget.EditText" and
            (node.get("password") == "true") == password, "senha" if password else "campo de texto")

    def type_value(value):
        adb("shell", "input", "text", value)

    def shot(name):
        if args.screenshots:
            # Wait for the dock transition before recording the selected tab.
            time.sleep(.45)
            raw = adb("exec-out", "screencap", "-p")
            if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Captura inválida")
            (args.screenshots / (name + ".png")).write_bytes(raw)

    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    print(adb("install", "-r", args.apk.resolve()).decode(errors="replace").strip(), flush=True)
    with tempfile.TemporaryDirectory(prefix="ruby5-android-") as tmp:
        folder = Path(tmp)
        data = folder / "data"
        seed(data, folder)
        android_port = "tcp:18765"
        with patch.dict(os.environ, {
            "SURVIVAL_RUBY_STATUS": str(folder / "status.json"),
            "SURVIVAL_RUBY_OPS": str(folder / "ops.json"),
        }), patch.object(server.SurvivalHandler, "log_message"), \
                server.SurvivalHTTPServer(("127.0.0.1", 0), data) as service:
            thread = threading.Thread(target=service.serve_forever)
            thread.start()
            reverse_active = False
            try:
                adb("reverse", "--no-rebind", android_port, f"tcp:{service.server_port}")
                reverse_active = True
                adb("shell", "pm", "clear", PACKAGE)
                adb("shell", "am", "start", "-W", "-n", ACTIVITY)
                address = edit()
                shot("android-conexao")
                touch(address)
                type_value("127.0.0.1:18765")
                adb("shell", "input", "keyevent", "4")
                touch(label("Conectar e entrar"))
                touch(label("Usar HTTP"))
                print("Conexão local confirmada", flush=True)
                remember = label("Manter conectado neste dispositivo", starts=True)
                shot("android-login")
                touch(remember)
                def fill(node, value):
                    touch(node)
                    adb("shell", "input", "keycombination", "KEYCODE_CTRL_LEFT", "KEYCODE_A")
                    adb("shell", "input", "keyevent", "KEYCODE_DEL")
                    type_value(value)
                fill(edit(), "admin-demo")
                fill(edit(password=True), PASSWORD)
                adb("shell", "input", "keyevent", "4")
                touch(label("Entrar no servidor", starts=True))
                label("Acesso rápido")
                # Persist the opt-in cookie and exercise WebView startup in another process.
                adb("shell", "input", "keyevent", "KEYCODE_HOME")
                time.sleep(1)
                adb("shell", "am", "force-stop", PACKAGE)
                adb("shell", "am", "start", "-W", "-n", ACTIVITY)
                label("Acesso rápido")
                shot("android-inicio")
                for nav, heading, filename in [
                    ("Apps", "Aplicativos", "android-apps"),
                    ("Plugins", "Plugins instalados", "android-hub"),
                    ("Modos", "Modos operacionais", "android-modos"),
                    ("Ajustes", "Aparência", "android-ajustes"),
                ]:
                    touch(label(nav))
                    label(heading)
                    shot(filename)
                print("Android validado: login, Início, Apps, Hub, Modos e Ajustes.", flush=True)
            finally:
                if reverse_active:
                    adb("reverse", "--remove", android_port)
                service.shutdown()
                thread.join()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--serial", required=True)
    cli.add_argument("--adb", type=Path, default=Path("adb"))
    cli.add_argument("--apk", type=Path, required=True)
    cli.add_argument("--screenshots", type=Path)
    cli.add_argument("--disposable-emulator", action="store_true",
                     help="confirma que os dados do APK de teste podem ser reinicializados")
    options = cli.parse_args()
    if not options.disposable_emulator:
        cli.error("Informe --disposable-emulator em um AVD reservado para testes")
    check(options)
