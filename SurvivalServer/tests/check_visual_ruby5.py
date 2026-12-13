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
from survival import ruby_discovery
from survival import ruby_media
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
            page.mouse.move(0, 0)
            page.wait_for_function("""() => [...document.images].filter(i=>i.getClientRects().length > 0)
                .every(i => i.complete && i.naturalWidth > 0)""")
            mask = "#network-share-qr, #network-share-url, .r5-ip"
            if label.startswith("login"):
                assert not page.locator("#loginPassword").input_value()
                assert not page.locator("#loginUsername").input_value()
            else:
                mask += ", input[type=password], #loginPassword"
            page.screenshot(path=directory / (label + ".png"), animations="disabled",
                            mask=[page.locator(mask)],
                            mask_color="#151619")
    def go(label):
        small = width <= 850
        name = {"home":"Início", "apps":"Aplicativos","plugins":"Survival Hub",
                "modes":"Modos","settings":"Configurações","backups":"Backups","timers":"Timers"}[label]
        dock = {"home":"home", "apps":"apps","plugins":"plugins","modes":"modes","settings":"settings"}
        if label in dock:
            page.locator("[data-dock=" + dock[label] + "]").click()
        else:
            if small and not page.locator("#sidebar").evaluate("node => node.classList.contains('open')"):
                page.locator("#menuBtn").click()
            page.locator("#sidebar").get_by_role("button", name=name, exact=True).click()
    try:
        page.goto(origin,wait_until="domcontentloaded")
        expect(page.locator("#loginScreen")).to_be_visible()
        ruby = "rgb(117, 3, 39)"
        expect(page.locator(".login-submit")).to_have_css("background-color", ruby)
        expect(page.locator("meta[name=theme-color]")).to_have_attribute("content", "#750327")
        if full: shot("login")
        if width == 390 and not reader: shot("login-390")
        expect(page.locator("#loginRemember")).not_to_be_checked()
        if full:
            page.locator("#loginRemember").check()
            page.get_by_role("button",name="Mostrar senha").click()
            expect(page.locator("#loginPassword")).to_have_attribute("type", "text")
            page.get_by_role("button",name="Ocultar senha").click()
        page.locator("#loginUsername").fill("familia-demo" if reader else "admin-demo")
        page.locator("#loginPassword").fill(PASSWORD)
        page.locator("#loginForm button[type=submit]").click()
        expect(page.get_by_role("heading",name="Acesso rápido")).to_be_visible()
        expect(page.locator("[data-dock=home] img")).to_have_attribute("src","/ruby-icons/cabin.svg")
        cookie = next(c for c in page.context.cookies() if c["name"] == "survival_session")
        assert cookie["httpOnly"] and (cookie["expires"] > 0) == full
        if reader:
            expect(page.locator("#sidebar [data-page=timers]")).to_be_hidden()
        expect(page.locator(".r5-dock img")).to_have_count(5)
        page.wait_for_function("""() => [...document.querySelectorAll(".r5-dock img")]
            .every(image => image.complete && image.naturalWidth > 0)""")
        expect(page.locator("#r5ActiveMode")).to_have_text("Equilibrado")
        if reader:
            expect(page.locator("#r5Activity")).to_be_hidden()
            expect(page.locator(".r5-metric")).to_have_count(0)
        expect(page.locator("#sidebar .nav-link.active")).to_have_css("background-color", ruby)
        assert page.locator(".r5-dock").evaluate("e => getComputedStyle(e, '::before').backgroundColor") == ruby
        shot(f"inicio-{width}" + ("-leitor" if reader else ""))
        if width == 390 and not reader:
            page.locator("#menuBtn").click()
            expect(page.locator("#sidebar")).to_be_visible()
            expect(page.locator(".main-area")).to_have_attribute("inert","")
            shot("menu-390")
            page.keyboard.press("Escape")
            expect(page.locator("#menuBtn")).to_be_focused()
        if full:
            page.locator('#r5Sidebar').click()
            expect(page.locator("html")).to_have_attribute("data-r5-sidebar","expanded")
            shot("menu-desktop")
            page.locator('#r5Sidebar').click()
            expect(page.locator("html")).to_have_attribute("data-r5-sidebar","collapsed")
            page.locator("[data-dock=home]").focus()
            page.keyboard.press("ArrowRight")
            expect(page.locator("[data-dock=apps]")).to_be_focused()
            page.emulate_media(reduced_motion="reduce")
            assert page.locator('.r5-dock').evaluate("e=>getComputedStyle(e,'::before').transitionDuration") == "0s"
            page.emulate_media(reduced_motion="no-preference")
        go("apps")
        expect(page.get_by_role("heading",name="Aplicativos",exact=True)).to_be_visible()
        expect(page.get_by_role("link",name="Biblioteca Kiwix")).to_be_visible()
        expect(page.locator("[data-dock=apps]")).to_have_attribute("aria-current", "page")
        category = page.get_by_role("combobox", name="Categoria dos aplicativos")
        if width <= 850:
            expect(category).to_be_hidden()
            page.get_by_role("button",name="Filtros e opções").click()
            if width == 390 and not reader: shot("filtros-390")
        category.select_option("Laboratório")
        expect(page.locator(".r5-catalog .r5-tile")).to_have_count(5)
        category.select_option("")
        if width <= 850:
            page.get_by_role("button",name="Filtros e opções").click()
            expect(category).to_be_hidden()
        if reader:
            expect(page.get_by_role("button",name="Descobrir serviços")).to_have_count(0)
        expect(page.get_by_role("link",name="Jellyfin").locator("img")).to_have_attribute("src","/ruby-icons/services/jellyfin.svg")
        shot(f"apps-{width}" + ("-leitor" if reader else ""))
        if (width in (390,1366) and not reader) or full:
            page.get_by_role("button",name="Opções de Biblioteca Kiwix").click()
            menu = page.get_by_role("dialog", name="Biblioteca Kiwix")
            expect(menu.get_by_role("group",name="Minha conta")).to_be_visible()
            shot(f"acoes-{width}")
            menu.get_by_role("button", name="Personalizar para mim").click()
            dialog = page.get_by_role("dialog",name="Personalizar atalho")
            dialog.get_by_role("button",name="Ruby",exact=True).click()
            expect(dialog.locator(".r5-icon-gallery button")).to_have_count(52)
            shot(f"icones-{width}")
            dialog.get_by_role("button",name="Originais",exact=True).click()
            expect(dialog.locator(".r5-icon-gallery button")).to_have_count(40)
            dialog.get_by_label("Buscar ícone").fill("Jellyfin")
            dialog.get_by_role("button",name="Jellyfin",exact=True).click()
            expect(dialog.locator(".r5-personal-preview img")).to_have_attribute("src","/ruby-icons/services/jellyfin.webp")
            dialog.get_by_role("button",name="Ruby",exact=True).click()
            dialog.get_by_label("Buscar ícone").fill("kiwix")
            dialog.get_by_role("button",name="Kiwix",exact=True).click()
            expect(dialog.locator(".r5-personal-preview img")).to_have_attribute("src","/ruby-icons/services/kiwix.svg")
            page.keyboard.press("Escape")
            expect(dialog).to_have_count(0)
        if width in (390,1366) and not reader:
            go("timers")
            expect(page.get_by_role("heading",name="Timers",exact=True)).to_be_visible()
            timer = page.locator(".r5-timer").first
            expect(timer).to_be_visible()
            shot(f"timers-{width}")
            timer.get_by_role("button", name="Editar").click()
            dialog = page.get_by_role("dialog", name="Editar timer")
            expect(dialog.get_by_label("Nome do timer")).to_be_visible()
            shot(f"timer-editar-{width}")
            dialog.get_by_label("Nome do timer").fill("Rotina de demonstração")
            dialog.get_by_role("combobox",name="Agendamento").select_option("calendar")
            dialog.get_by_label("Horário do servidor").fill("06:10")
            dialog.get_by_role("button",name="Salvar alterações").click()
            expect(timer.get_by_text("Rotina de demonstração")).to_be_visible()
            expect(timer.get_by_text("Todos os dias às 06:10")).to_be_visible()
            timer.get_by_role("button",name="Pausar").click()
            page.get_by_role("button",name="Confirmar",exact=True).click()
            expect(timer.get_by_role("button",name="Retomar")).to_be_visible()
            timer.get_by_role("button",name="Retomar").click()
            page.get_by_role("button",name="Confirmar",exact=True).click()
            expect(timer.get_by_role("button",name="Pausar")).to_be_visible()
            go("settings")
            panel = page.locator("#r5Appearance")
            for option in ("expanded","minimal","summary"):
                panel.get_by_label("Aplicativos no celular").select_option(option)
                panel.get_by_role("button",name="Salvar aparência").click()
                expect(page.locator("html")).to_have_attribute("data-r5-mobile-apps",option)
                go("apps")
                expect(page.get_by_role("link",name="Jellyfin")).to_be_visible()
                if width == 390:
                    assert page.locator("#appFilters").is_visible() == (option == "expanded")
                    assert page.locator(".r5-mobile-info").is_visible() == (option == "summary")
                go("settings")
                expect(panel.get_by_label("Aplicativos no celular")).to_have_value(option)
        go("plugins")
        expect(page.get_by_role("heading",name="Plugins instalados")).to_be_visible()
        go("modes")
        expect(page.get_by_role("heading",name="Standby",exact=True)).to_be_visible()
        go("settings")
        expect(page.get_by_role("heading",name="Aparência")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), ("settings",width)
        if full or reader:
            check_personal(page, go, shot, reader)
        if not full:
            return
        shot("configuracoes")
        page.get_by_role("combobox",name="Tema",exact=True).select_option("light")
        page.get_by_role("button",name="Salvar aparência").click()
        expect(page.get_by_text("Aparência salva nesta conta.")).to_be_visible()
        assert page.locator("html").get_attribute("data-r5-theme") == "light"
        expect(page.get_by_role("button", name="Salvar aparência")).to_have_css("background-color", ruby)
        shot("tema-claro")
        page.get_by_role("combobox",name="Tema",exact=True).select_option("ruby")
        page.get_by_role("button",name="Salvar aparência").click()
        expect(page.locator("html")).to_have_attribute("data-r5-theme","ruby")
        go("apps")
        page.get_by_role("button",name="Novo atalho").click()
        editor = page.get_by_role("dialog")
        editor.get_by_label("Nome",exact=True).fill("Immich")
        expect(editor.locator(".r5-selected-icon img")).to_have_attribute("src","/ruby-icons/services/immich.svg")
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
        page.get_by_role("button", name="Opções de Atalho temporário").click()
        page.get_by_role("dialog").get_by_role("button", name="Remover atalho").click()
        page.get_by_role("dialog", name="Remover atalho").get_by_role("button", name="Remover atalho").click()
        expect(page.get_by_role("link",name="Atalho temporário")).to_have_count(0)
        page.get_by_role("button", name="Todos", exact=True).click()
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
        expect(page.locator("#toastContainer .toast")).to_have_count(0,timeout=8000)
        page.locator(".r5-schedule").evaluate("n=>n.scrollIntoView({block:'center'})")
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


def check_personal(page, go, shot, reader):
    """Use the real upload endpoints, including on the narrow reader layout."""
    assets = Path(__file__).resolve().parents[1] / "static"
    suffix = "-390" if reader else ""
    settings = page.locator("#r5Appearance")
    gallery = settings.get_by_role("group", name="Fundo do painel")
    expect(gallery.locator("button")).to_have_count(5)
    gallery.get_by_role("button", name="Floresta").click()
    settings.get_by_role("button", name="Salvar aparência").click()
    expect(page.locator("html")).to_have_attribute("data-r5-wallpaper", "pine")
    gallery.evaluate("n=>n.scrollIntoView({block:'center'})")
    if reader:
        page.evaluate("window.scrollBy(0,90)")
    shot("fundos" + suffix)
    wallpaper = settings.get_by_label("Imagem da sua conta", exact=False)
    wallpaper.set_input_files(assets / "images/ruby-wallpaper-nocturne.webp")
    settings.get_by_role("button", name="Enviar e aplicar").click()
    expect(page.locator("html")).to_have_attribute("data-r5-wallpaper", "personal")
    expect(gallery.get_by_role("button", name="Minha imagem")).to_have_attribute("aria-pressed", "true")
    go("apps")
    page.get_by_role("button", name="Opções de Biblioteca Kiwix").click()
    page.get_by_role("button", name="Personalizar para mim").click()
    dialog = page.get_by_role("dialog", name="Personalizar atalho")
    dialog.get_by_label("Nome do atalho").fill("Minha enciclopédia")
    dialog.get_by_role("button", name="Internet", exact=True).click()
    expect(dialog.get_by_role("button", name="Internet", exact=True)).to_have_attribute("aria-pressed", "true")
    page.wait_for_function("""() => [...document.querySelectorAll('.r5-icon-gallery img')]
        .every(i => i.complete && i.naturalWidth > 0)""")
    shot("personalizar" + suffix)
    dialog.get_by_label("Enviar ícone", exact=False).set_input_files(assets / "ruby-icons/globe.webp")
    dialog.get_by_role("button", name="Salvar para mim").click()
    expect(page.get_by_role("link", name="Minha enciclopédia")).to_be_visible()
    page.reload()
    expect(page.locator("#r5Dashboard").get_by_role("link", name="Minha enciclopédia")).to_be_visible()
    page.wait_for_function("""() => [...document.querySelectorAll('#r5Wallpaper,#r5Dashboard img')]
        .every(i => i.complete && i.naturalWidth > 0)""")
    expect(page.locator("#r5Wallpaper")).to_be_visible()
    expect(page.locator('#r5Dashboard img[src^="/api/v1/media/image/"]')).to_have_count(1)
    shot("personalizado" + suffix)
    if reader and page.viewport_size["width"] == 320:
        # A shared browser must forget the previous account's private artwork.
        for account, label in (("admin-demo", "Biblioteca Kiwix"), ("familia-demo", "Minha enciclopédia")):
            page.locator("#menuBtn").click()
            page.locator("#logout").click()
            expect(page.locator("#loginScreen")).to_be_visible()
            expect(page.locator('img[src^="/api/v1/media/image/"]')).to_have_count(0)
            page.locator("#loginUsername").fill(account)
            page.locator("#loginPassword").fill(PASSWORD)
            page.locator("#loginForm button[type=submit]").click()
            expect(page.locator("#r5Dashboard").get_by_role("link", name=label)).to_be_visible()
            expect(page.locator("#r5Wallpaper")).to_have_count(int(account == "familia-demo"))
    go("apps")
    query = page.get_by_role("searchbox", name="Buscar aplicativos")
    query.fill("minha enciclopedia")
    expect(page.locator(".r5-catalog .r5-tile")).to_have_count(1)
    query.fill("Kiwix")
    page.get_by_role("button", name="Opções de Minha enciclopédia").click()
    page.get_by_role("button", name="Personalizar para mim").click()
    dialog.get_by_role("button", name="Restaurar original").click()
    dialog.get_by_role("button", name="Salvar para mim").click()
    expect(page.get_by_role("link", name="Biblioteca Kiwix")).to_be_visible()
    query.fill("")
    page.get_by_role("button", name="Opções de Jellyfin").click()
    page.get_by_role("button", name="Personalizar para mim").click()
    dialog.get_by_role("button", name="Câmera", exact=True).click()
    dialog.get_by_role("button", name="Salvar para mim").click()
    expect(page.get_by_role("link", name="Jellyfin").locator("img")).to_have_attribute("src","/ruby-icons/camera.webp")
    page.get_by_role("button", name="Opções de Jellyfin").click()
    page.get_by_role("button", name="Personalizar para mim").click()
    dialog.get_by_role("button", name="Restaurar original").click()
    dialog.get_by_role("button", name="Salvar para mim").click()
    expect(dialog).to_have_count(0)
    if not reader:
        scheduler = page.locator(".r5-schedule")
        scheduler.get_by_role("checkbox").check()
        scheduler.get_by_role("combobox").select_option("120")
        scheduler.get_by_role("button", name="Salvar frequência").click()
        expect(page.get_by_text("Última coleta", exact=False)).to_be_visible(timeout=10000)
        scheduler.evaluate("n=>n.scrollIntoView({block:'center'})")
        expect(page.locator("#toastContainer .toast")).to_have_count(0,timeout=8000)
        shot("agendamento")
        probe = page.get_by_role("searchbox",name="Filtrar inventário e sugestões")
        probe.fill("porta-inexistente")
        expect(page.get_by_text("Nenhum serviço encontrado.")).to_be_visible()
        probe.fill("8096")
        expect(page.get_by_role("heading",name="midia-demo")).to_be_visible()
        probe.fill("")
        scheduler.get_by_role("checkbox").uncheck()
        scheduler.get_by_role("button", name="Salvar frequência").click()
        expect(page.get_by_text("Coleta manual.", exact=True)).to_be_visible()
    go("settings")
    settings.get_by_role("button", name="Excluir minha imagem").click()
    page.get_by_role("dialog").get_by_role("button", name="Excluir imagem").click()
    expect(page.locator("html")).to_have_attribute("data-r5-wallpaper", "plain")
    expect(page.locator("#r5Wallpaper")).to_have_count(0)
    expect(gallery.locator("button")).to_have_count(5)
    page.evaluate("window.scrollTo(0,0)")


def check_without_decoder(browser, url):
    context = browser.new_context(viewport={"width": 320, "height": 720}, is_mobile=True, has_touch=True)
    try:
        page = context.new_page()
        page.goto(url)
        page.locator("#loginUsername").fill("familia-demo")
        page.locator("#loginPassword").fill(PASSWORD)
        page.locator("#loginForm button[type=submit]").click()
        expect(page.get_by_role("heading", name="Acesso rápido")).to_be_visible()
        page.get_by_role("button", name="Personalizar Biblioteca", exact=True).click()
        dialog = page.get_by_role("dialog", name="Personalizar atalho")
        expect(dialog.locator("input[type=file]")).to_have_count(0)
        dialog.get_by_label("Nome do atalho").fill("Minha estante")
        dialog.get_by_role("button",name="Livros",exact=True).click()
        dialog.get_by_role("button", name="Salvar para mim").click()
        expect(page.get_by_role("button",name="Personalizar Minha estante")).to_be_visible()
        page.locator("[data-dock=settings]").click()
        settings = page.locator("#r5Appearance")
        expect(settings.get_by_role("group",name="Fundo do painel").locator("button")).to_have_count(5)
        expect(settings.locator("input[type=file]")).to_have_count(0)
        expect(settings.get_by_text("O administrador pode ativar o envio",exact=False)).to_be_visible()
    finally:
        context.close()


def demo_inventory(host):
    """Use only synthetic listeners in screenshots, including on real servers."""
    return (ruby_discovery.parse_sockets('tcp LISTEN 0 4 0.0.0.0:8096 *:* users:(("midia-demo",pid=1))'),
            [{"name": "socket", "status": "available"}])


def demo_timers():
    """Only the visual tests use these sample rows. No host timers are contacted."""
    entries = []
    base = Path(__file__).resolve().parents[1] / "deployment/production/rootfs/etc/systemd/system"
    for ident, name in [("ruby4-ops","Monitoramento"),("backup","Backup semanal"),("kiwix-refresh","Atualizar biblioteca")]:
        unit = "survival-" + ident + ".timer"
        schedule = server.ruby_timers.parse_schedule((base / unit).read_text(encoding="utf-8"))
        entries.append(dict(name=name,unit=unit,schedule=schedule,state="active",enabled=True,editable=True,
                            minimum=server.ruby_timers.LIMITS[unit],revision="a"*64,custom=False))
    def change(action, data):
        server.ruby_timers.validate(action, data)
        item = next(row for row in entries if row["unit"] == data["unit"])
        if action == "save":
            item.update(name=data["name"],schedule=data["schedule"],custom=True)
        elif action in ("start","stop"):
            item["state"] = "active" if action == "start" else "inactive"
    return dict(items=entries,zone="UTC",writable=True,notice="Ambiente de demonstração"), change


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
        }), patch.object(ruby_discovery, "interface_addresses", return_value=["192.0.2.47"]), \
                patch.object(ruby_discovery, "collect", side_effect=demo_inventory), \
                patch.object(server.SurvivalHandler,"log_message"), \
                server.SurvivalHTTPServer(("127.0.0.1",0),data) as instance, sync_playwright() as playwright:
            service = threading.Thread(target=instance.serve_forever)
            service.start()
            try:
                url = "http://127.0.0.1:" + str(instance.server_port)
                browser = playwright.chromium.launch(channel=channel,headless=True)
                for width,height in [(1920,1080),(1366,768),(768,1024),(390,844),(320,720)]:
                    model, change = demo_timers()
                    with patch.object(server.ruby_timers,"snapshot",return_value=model), patch.object(
                            server.ruby_timers,"request_change",side_effect=change):
                        check(browser,url,output,width,height,full=width == 1920)
                    print(f"Ruby 5 · {width} × {height} OK", flush=True)
                check(browser,url,output,390,844,reader=True)
                check(browser,url,None,320,720,reader=True)
                print("Ruby 5 · sessão de leitor e troca de conta OK", flush=True)
                with patch.object(ruby_media, "_pillow", return_value=None):
                    check_without_decoder(browser, url)
                print("Ruby 5 · catálogo sem Pillow OK", flush=True)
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
