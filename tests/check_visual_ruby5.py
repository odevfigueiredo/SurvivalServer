"""Browser integration and evidence using private temporary data and loopback."""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import secrets
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ruby_discovery
import server

PASSWORD = secrets.token_urlsafe(20)


def seed(data, cache):
    server.ensure_db(data)
    server.add_user(data, "admin-demo", PASSWORD, "admin")
    server.add_user(data, "familia-demo", PASSWORD, "leitor")
    rows = (
        ("Biblioteca Kiwix", "Enciclopédias disponíveis sem internet", "knowledge"),
        ("Mapas Offline", "Mapas locais da região", "maps"),
        ("Mídia da família", "Filmes, músicas e séries", "video"),
        ("Arquivos da casa", "Documentos compartilhados", "files"),
        ("Galeria privada", "Álbuns de família", "photos"),
    )
    with contextlib.closing(server.connect(data)) as con, con:
        for index, (name, description, icon) in enumerate(rows):
            ruby_discovery.handle(data, con, "admin-demo", True, "save", {
                "name": name, "description": description, "icon": icon,
                "url": f"https://servico-{index}.example.invalid", "category": "Laboratório",
                "favorite": index < 3,
            })
    now = int(time.time())
    with contextlib.closing(server.connect(data)) as con, con:
        settings, _ = server.portal_settings(con, 512)
        settings["name"] = "Survival Server · Demonstração"
        con.execute("INSERT INTO portal_settings VALUES(1, 1, ?)", (json.dumps(settings),))
    (cache / "status.json").write_text(json.dumps({
        "timestamp": now, "ram": {"total": 8 * 1024**3, "available": 6 * 1024**3},
        "disk": {"free": 3 * 1024**4}, "temperature": 46, "uptime": 65600,
    }), encoding="utf-8")
    (cache / "ops.json").write_text(json.dumps({
        "timestamp": now, "backup": {"status": "ok"},
    }), encoding="utf-8")


def check(browser, origin, directory, width, height, *, full=False, reader=False):
    context = browser.new_context(
        viewport={"width":width,"height":height}, is_mobile=width <= 480, has_touch=width <= 850,
        locale="pt-BR", service_workers="block",
    )
    external, errors = [], []
    def local(route):
        url = route.request.url
        if url.startswith((origin + "/", "blob:" + origin + "/", "data:")):
            route.continue_()
        else:
            external.append(url.split(":", 1)[0])
            route.abort()
    context.route("**/*", local)
    page = context.new_page()
    page.set_default_timeout(10000)
    page.on("pageerror", lambda err: errors.append(str(err)))
    def shot(label):
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), (label,width)
        if directory:
            page.screenshot(path=directory / (label + ".png"), animations="disabled",
                            mask=[page.locator("input[type=password], #network-share-qr, #network-share-url")],
                            mask_color="#151619")
    def go(label):
        small = width <= 850
        name = {"home":"Início", "apps":"Aplicativos","plugins":"Survival Hub",
                "modes":"Modos","settings":"Configurações","backups":"Backups"}[label]
        dock = {"home":"home", "apps":"apps","plugins":"plugins","modes":"modes","settings":"settings"}
        if small and label in dock:
            page.locator("[data-dock=" + dock[label] + "]").click()
        else:
            if small and not page.locator("#sidebar").evaluate("node => node.classList.contains('open')"):
                page.locator("#menuBtn").click()
            page.locator("#sidebar").get_by_role("button", name=name, exact=True).click()
    try:
        page.goto(origin,wait_until="domcontentloaded")
        expect(page.locator("#loginScreen")).to_be_visible()
        if full: shot("login")
        page.locator("#loginUsername").fill("familia-demo" if reader else "admin-demo")
        page.locator("#loginPassword").fill(PASSWORD)
        page.locator("#loginForm button[type=submit]").click()
        expect(page.get_by_role("heading",name="Acesso rápido")).to_be_visible()
        expect(page.locator("#r5ActiveMode")).to_have_text("Equilibrado")
        if reader:
            expect(page.locator("#r5Activity")).to_be_hidden()
            expect(page.locator(".r5-metric")).to_have_count(0)
        shot(f"inicio-{width}" + ("-leitor" if reader else ""))
        go("apps")
        expect(page.get_by_role("heading",name="Aplicativos",exact=True)).to_be_visible()
        expect(page.get_by_role("link",name="Biblioteca Kiwix")).to_be_visible()
        if reader:
            expect(page.get_by_role("button",name="Descobrir serviços")).to_have_count(0)
        shot(f"apps-{width}" + ("-leitor" if reader else ""))
        go("plugins")
        expect(page.get_by_role("heading",name="Plugins instalados")).to_be_visible()
        go("modes")
        expect(page.get_by_role("heading",name="Standby",exact=True)).to_be_visible()
        go("settings")
        expect(page.get_by_role("heading",name="Aparência")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), ("settings",width)
        if not full:
            return
        shot("configuracoes")
        page.get_by_role("combobox",name="Tema",exact=True).select_option("light")
        page.get_by_role("button",name="Salvar aparência").click()
        expect(page.get_by_text("Aparência salva nesta conta.")).to_be_visible()
        assert page.locator("html").get_attribute("data-r5-theme") == "light"
        shot("tema-claro")
        page.get_by_role("combobox",name="Tema",exact=True).select_option("ruby")
        page.get_by_role("button",name="Salvar aparência").click()
        expect(page.locator("html")).to_have_attribute("data-r5-theme","ruby")
        go("apps")
        page.get_by_role("button",name="Novo atalho").click()
        editor = page.get_by_role("dialog")
        editor.get_by_label("Nome",exact=True).fill("Atalho temporário")
        editor.get_by_label("Endereço HTTP ou HTTPS",exact=True).fill("https://teste.example.invalid/")
        editor.get_by_label("Descrição",exact=True).fill("Exemplo de validação local")
        shot("editor-atalho")
        editor.get_by_role("button",name="Salvar atalho").click()
        expect(page.get_by_role("link",name="Atalho temporário")).to_be_visible()
        page.get_by_role("button",name="Opções de Atalho temporário").click()
        page.get_by_role("button",name="Favoritar",exact=True).click()
        expect(page.get_by_role("dialog")).to_have_count(0)
        page.get_by_role("button",name="Favoritos",exact=True).click()
        expect(page.get_by_role("link",name="Atalho temporário")).to_be_visible()
        page.keyboard.press("Control+k")
        expect(page.get_by_role("dialog",name="Busca global")).to_be_visible()
        page.get_by_role("searchbox",name="Pesquisar no Survival Server").fill("Biblioteca")
        expect(page.get_by_role("dialog").get_by_role("button",name="Biblioteca",exact=True)).to_be_visible()
        shot("busca")
        page.keyboard.press("Escape")
        go("modes")
        expect(page.get_by_role("heading",name="Standby",exact=True)).to_be_visible()
        shot("modos")
        page.locator(".r5-card").filter(has=page.get_by_role("heading",name="Standby",exact=True)).get_by_role("button",name="Prévia").click()
        expect(page.get_by_text("Descoberta, verificação e novos backups pausados.")).to_be_visible()
        shot("previa-standby")
        page.get_by_role("button",name="Aplicar modo").click()
        expect(page.locator("#r5Modes").get_by_text("Equilibrado → Standby")).to_be_visible()
        go("apps")
        page.get_by_role("button",name="Descobrir serviços").click()
        expect(page.get_by_text("Descoberta pausada pelo modo ativo")).to_be_visible()
        go("modes")
        page.get_by_role("button",name="Reverter",exact=True).click()
        page.get_by_role("dialog").get_by_role("button",name="Reverter",exact=True).click()
        expect(page.locator("#r5Modes").get_by_text("Standby → Equilibrado")).to_be_visible()
        go("apps")
        page.get_by_role("button",name="Descobrir serviços").click()
        expect(page.get_by_text("Última coleta",exact=False)).to_be_visible()
        shot("descoberta")
        go("backups")
        expect(page.get_by_role("heading",name="Backups",exact=True)).to_be_visible()
        create = page.get_by_role("button", name="Criar ZIP do Core")
        expect(create).to_be_enabled()
        page.once("dialog", lambda prompt: prompt.accept())
        create.click()
        expect(page.get_by_text("Arquivo ZIP criado",exact=True)).to_be_visible()
        page.get_by_role("button",name="Verificar",exact=True).click()
        expect(page.get_by_text("Integridade verificada",exact=True)).to_be_visible()
        shot("backups")
        page.once("dialog",lambda prompt: prompt.accept())
        page.get_by_role("button",name="Restaurar cópia",exact=True).click()
        expect(page.get_by_text("Cópia de recuperação criada em",exact=False)).to_be_visible()
        page.locator("#r5Activity").click()
        expect(page.get_by_role("dialog",name="Atividades administrativas")).to_be_visible()
        page.keyboard.press("Escape")
    finally:
        context.close()
        assert not external, external
        assert not errors, errors


def run(channel, output):
    if output:
        output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ruby5-ui-") as tmp:
        folder = Path(tmp).resolve()
        data = folder / "data"
        seed(data, folder)
        vault = folder / "vault"
        vault.mkdir(mode=0o700)
        with patch.dict(os.environ, {
            "SURVIVAL_CORE_BACKUP_VAULT": str(vault),
            "SURVIVAL_GUARDIAN_CLI": "",
            "SURVIVAL_GUARDIAN_VAULT": "",
            "SURVIVAL_RUBY_STATUS": str(folder / "status.json"),
            "SURVIVAL_RUBY_OPS": str(folder / "ops.json"),
        }), patch.object(server.SurvivalHandler,"log_message"),                 server.SurvivalHTTPServer(("127.0.0.1",0),data) as instance, sync_playwright() as playwright:
            service = threading.Thread(target=instance.serve_forever)
            service.start()
            try:
                url = "http://127.0.0.1:" + str(instance.server_port)
                browser = playwright.chromium.launch(channel=channel,headless=True)
                for width,height in [(1920,1080),(1366,768),(768,1024),(390,844),(320,720)]:
                    check(browser,url,output,width,height,full=width == 1920)
                    print(f"Ruby 5 · {width} × {height} OK", flush=True)
                check(browser,url,output,390,844,reader=True)
                print("Ruby 5 · sessão de leitor OK", flush=True)
                browser.close()
            finally:
                instance.shutdown()
                service.join()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--channel")
    cli.add_argument("--screenshots", type=Path)
    args = cli.parse_args()
    run(args.channel,args.screenshots)
