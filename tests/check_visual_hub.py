"""Valida o Survival Hub em laboratório local e captura um plugin de exemplo."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import secrets
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright

from test_browser_smoke import local_page, core
from sdk import plugin
from survival import ruby_hub as hub


EXAMPLE = Path(__file__).resolve().parents[1] / "sdk" / "example"
NAME = "Checklist da biblioteca"
CAPTURE_USER = "demo"
READER = "leitor-demo"


def login(page, url, username, password):
    page.set_default_timeout(7000)
    page.goto(url + "/#plugins", wait_until="networkidle")
    page.locator("#loginUsername").fill(username)
    page.locator("#loginPassword").fill(password)
    page.locator("#loginForm button[type=submit]").click()
    expect(page.locator("#shell")).to_be_visible(timeout=12_000)
    expect(page.locator("#page-plugins h1")).to_have_text("Survival Hub")
    if not page.locator("#page-plugins").is_visible():
        dock = page.locator("[data-dock=plugins]")
        (dock if dock.is_visible() else page.locator("#sidebar [data-page=plugins]")).click()
    expect(page.locator("#page-plugins")).to_be_visible()


def screenshot(page, destination):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert not page.locator("body").evaluate(
        r"el => /\b(?:\d{1,3}\.){3}\d{1,3}\b/.test(el.innerText)"
    )
    page.mouse.move(0, 0)
    page.screenshot(path=destination, animations="disabled", mask=[page.locator("img[src^='blob:'], canvas")])


def review(page, bundle):
    page.get_by_label("Pacote .survivalplugin").set_input_files(bundle)
    page.get_by_role("button", name="Analisar pacote").click()
    dialog = page.get_by_role("dialog", name="Revisar " + NAME)
    expect(dialog).to_be_visible()
    expect(dialog.get_by_text("page.publish", exact=False)).to_be_visible()
    expect(dialog.get_by_role("button", name="Instalar plugin")).to_be_disabled()
    return dialog


def install(dialog):
    dialog.get_by_label("Autorizar instalação desta versão e deste hash").check()
    dialog.get_by_role("button", name="Instalar plugin").click()
    expect(dialog).to_have_count(0)


def check(browser, origin, temp, out, password):
    files, first = plugin.build(EXAMPLE)
    first_file = temp / "checklist-1.survivalplugin"
    first_file.write_bytes(first)
    meta = json.loads(files[hub.MANIFEST])
    files[hub.MANIFEST] = json.dumps(meta | {"version": "1.0.1"}).encode()
    second_file = temp / "checklist-2.survivalplugin"
    second_file.write_bytes(hub.pack(files))
    bad_file = temp / "invalid.survivalplugin"
    bad_file.write_text("Pacote de teste inválido", encoding="utf-8")
    with local_page(browser, origin) as page:
        page.set_viewport_size({"width": 1440, "height": 960})
        login(page, origin, CAPTURE_USER, password)
        page.get_by_label("Pacote .survivalplugin").set_input_files(bad_file)
        page.get_by_role("button", name="Analisar pacote").click()
        expect(page.get_by_text("Pacote inválido", exact=False)).to_be_visible()
        install(review(page, first_file))
        expect(page.get_by_role("heading", name=NAME, exact=True)).to_be_visible()
        if out:
            screenshot(page, out / "hub-desktop.png")
        page.get_by_role("button", name="Abrir " + NAME).click()
        content = page.get_by_role("dialog", name="Checklist da biblioteca offline")
        expect(content.get_by_role("heading", name="Valide sem internet")).to_be_visible()
        content.press("Escape")
        expect(content).to_have_count(0)
        manager = page.get_by_role("button", name="Gerenciar " + NAME)
        manager.click()
        dialog = page.get_by_role("dialog", name=NAME)
        with page.expect_download() as event:
            dialog.get_by_role("button", name="Exportar pacote").click()
        assert event.value.suggested_filename.endswith(".survivalplugin")
        assert Path(event.value.path()).read_bytes() == first
        dialog.get_by_role("button", name="Desativar", exact=True).click()
        expect(page.get_by_role("button", name="Abrir " + NAME)).to_have_count(0)
        manager.click()
        dialog.get_by_role("button", name="Ativar", exact=True).click()
        expect(page.get_by_role("button", name="Abrir " + NAME)).to_be_visible()
        install(review(page, second_file))
        expect(page.get_by_text("v1.0.1", exact=True)).to_be_visible()
        manager.click()
        dialog.get_by_label("Quem pode abrir").select_option("admin")
        dialog.get_by_role("button", name="Salvar acesso").click()
        expect(dialog).to_have_count(0)
        with local_page(browser, origin, mobile=True) as reader:
            login(reader, origin, READER, password)
            expect(reader.get_by_text("Nenhum plugin disponível para a sua conta.")).to_be_visible()
            expect(reader.get_by_label("Pacote .survivalplugin")).to_have_count(0)
        manager.click()
        dialog.get_by_role("button", name="Restaurar versão anterior").click()
        page.get_by_role("dialog", name="Restaurar plugin").get_by_role("button", name="Restaurar", exact=True).click()
        expect(page.get_by_text("v1.0.0", exact=True)).to_be_visible()
        with local_page(browser, origin, mobile=True) as mobile:
            login(mobile, origin, CAPTURE_USER, password)
            dialog_mobile = review(mobile, second_file)
            for width in (320, 390):
                mobile.set_viewport_size({"width": width, "height": 844})
                assert dialog_mobile.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), width
            if out:
                screenshot(mobile, out / "plugin-review.png")
            dialog_mobile.get_by_role("button", name="Fechar", exact=True).click()
            expect(dialog_mobile).to_have_count(0)
        manager.click()
        dialog.get_by_role("button", name="Remover plugin").click()
        page.get_by_role("dialog", name="Remover plugin").get_by_role("button", name="Remover plugin", exact=True).click()
        expect(page.get_by_text("Nenhum plugin instalado.", exact=False)).to_be_visible()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="msedge")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    password = secrets.token_urlsafe(24)
    with tempfile.TemporaryDirectory() as path:
        folder = Path(path)
        data = folder / "data"
        core.ensure_db(data)
        with closing(core.connect(data)) as con, con:
            settings, _ = core.portal_settings(con, 4)
            settings["name"] = "Demonstração Ruby 5"
            con.execute("INSERT INTO portal_settings VALUES (1,0,?)", (json.dumps(settings),))
        core.add_user(data, CAPTURE_USER, password, "admin")
        core.add_user(data, READER, password, "leitor")
        with core.SurvivalHTTPServer(("127.0.0.1", 0), data, 4) as httpd:
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(channel=args.channel, headless=True)
                    check(browser, f"http://127.0.0.1:{httpd.server_port}", folder, args.screenshots, password)
                    browser.close()
            finally:
                httpd.shutdown()
                thread.join(timeout=3)


if __name__ == "__main__":
    main()
