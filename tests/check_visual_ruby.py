"""Visual test and privacy-safe screenshots of the Ruby 4.0 portal."""
import argparse
import io
import json
import sys
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ruby_family
import server

GIB = 1024**3
USER = "admin-demo"
READER = "familia-demo"
PASSWORD = "R4 teste descartavel 27"
FAKE_IP = "192.0.2.44"
MASK = (
    ".network-address-value, .network-qr-image, .network-qr, "
    "#network-session-url, #network-share-url, #network-lan-interface, "
    "input[type=password], #rubyMetrics .r-metric:last-child b, "
    "#rubyMetrics .r-metric:last-child small"
)


def seed(data, folder):
    now = int(time.time())
    status = {
        "timestamp": now,
        "disk": {"total": 931 * GIB, "used": 394 * GIB, "free": 537 * GIB},
        "ram": {"total": 8 * GIB, "used": 3 * GIB, "available": 5 * GIB},
        "temperature": 48.5,
        "network": {"ip": FAKE_IP, "interface": "interface-demo"},
        "services": dict.fromkeys(("jellyfin", "kiwix", "navidrome", "files", "maps", "cockpit"), "listening"),
        "downloads": [
            {"name": "Enciclopedia-demo.zim.part", "bytes": 2 * GIB},
            {"name": "Topografia de demonstração", "bytes": GIB, "done": 84, "total": 100},
        ],
        "zim": {
            "state": "ok", "bytes": 18 * GIB, "truncated": False,
            "items": [
                {"name": "Enciclopédia geral.zim", "folder": "Português", "bytes": 15 * GIB},
                {"name": "Dicionário ilustrado.zim", "folder": "Português", "bytes": 2 * GIB},
                {"name": "Manual de primeiros socorros.zim", "folder": "Guias", "bytes": GIB},
            ],
        },
    }
    ops = {
        "timestamp": now, "disk_ok": True, "energy": "Equilibrado", "throttled": "Sem restrições",
        "smart": {"passed": True, "temperature": 34, "timestamp": now, "pending": 0, "reallocated": 0, "uncorrectable": 0},
        "backup": {"state": "ok", "timestamp": now},
        "restore_test": "Verificação da demonstração concluída",
        "alerts": [],
        "units": {"survival-server": {"ActiveState": "active", "Result": "success"}},
        "inventory": {
            "timestamp": now, "complete": True,
            "rows": [{"name": "Biblioteca Offline", "files": 68, "bytes": 24 * GIB}],
        },
        "cartography": [{"name": "Exemplo-cartografia.gpkg.zip", "bytes": GIB, "partial": False}],
    }
    paths = {}
    for key, content in {"STATUS": status, "OPS": ops}.items():
        path = folder / (key.lower() + ".json")
        path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        paths["SURVIVAL_RUBY_" + key] = str(path)
    server.add_user(data, USER, PASSWORD, "admin")
    server.add_user(data, READER, PASSWORD, "leitor")
    server.add_user(data, "convidado-demo", PASSWORD, "leitor")
    for name, category in (("Guia de primeiros socorros.txt", "Guias"), ("Lista para a mochila 72h.txt", "Documentos"),
                           ("Manual de água potável.txt", "Manuais"), ("Guia de orientação.txt", "Mapas")):
        content = b"Conteudo sintetico de demonstracao.\n"
        server.add_stream(data, name, io.BytesIO(content), len(content), category)
    admin = {"username": USER, "role": "admin"}
    reader = {"username": READER, "role": "leitor"}
    ruby_family.apply(data, admin, {"action": "message", "text": "Ponto de encontro conferido para o exercício."})
    ruby_family.apply(data, reader, {"action": "message", "text": "Estou em segurança."})
    ruby_family.apply(data, admin, {"action": "check", "id": 0, "done": True})
    ruby_family.apply(data, admin, {"action": "check", "id": 1, "done": True})
    ruby_family.apply(data, admin, {"action": "supply_add", "name": "Água potável", "quantity": "12 L"})
    return paths


def login(page, origin, username):
    page.goto(origin, wait_until="domcontentloaded")
    page.locator("#loginUsername").fill(username)
    page.locator("#loginPassword").fill(PASSWORD)
    page.locator("#loginForm button[type=submit]").click()
    expect(page.locator("#ruby h1")).to_have_text("Survival Server")


def go(page, name, mobile):
    if mobile:
        page.locator("#menuBtn").click()
    page.locator(f"button[data-page={name}]").click()
    expect(page.locator("#page-" + name + ".active")).to_be_visible()


def check_viewport(page):
    size = page.evaluate("({width: innerWidth, content: document.documentElement.scrollWidth})")
    assert size["content"] <= size["width"] + 1, f"Rolagem horizontal inesperada: {size}"
    assert page.locator("img").evaluate_all(
        "(items) => items.filter(x => x.getClientRects().length).every(x => x.complete && x.naturalWidth > 0)"
    ), "Ícone visível indisponível"


def capture(page, directory, name):
    check_viewport(page)
    if directory is None:
        return
    path = directory / (name + ".png")
    path.parent.mkdir(parents=True, exist_ok=True)
    page.evaluate("window.scrollTo(0, 0)")
    page.screenshot(
        path=path, full_page=not name.startswith("mobile/") and name != "dashboard",
        animations="disabled", mask=[page.locator(MASK)], mask_color="#211821",
    )


def check(browser, origin, directory, *, mobile=False, reader=False):
    viewport = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 1024}
    context = browser.new_context(
        viewport=viewport, is_mobile=mobile, has_touch=mobile, locale="pt-BR", timezone_id="America/Sao_Paulo",
        service_workers="block",
    )
    blocked, errors = [], []
    def route_local(route):
        url = urlsplit(route.request.url)
        if url.scheme in {"data", "blob"} or f"{url.scheme}://{url.netloc}" == origin:
            route.continue_()
        else:
            blocked.append(True)
            route.abort()
    context.route("**/*", route_local)
    context.route_web_socket("**/*", lambda route: route.close())
    page = context.new_page()
    page.on("pageerror", lambda err: errors.append(str(err).replace(origin, "[servidor]")))
    def fake_access(route):
        route.fulfill(json={
            "access_urls": [{"url": f"http://{FAKE_IP}:8765", "kind": "lan"}],
            "lan_enabled": True, "scheme": "http", "port": 8765,
        })
    page.route("**/api/access", fake_access)
    try:
        login(page, origin, READER if reader else USER)
        expect(page.get_by_role("button", name="Portal clássico")).to_have_count(0)
        expect(page.locator("#ruby .r-footer")).to_contain_text("Ruby 4.0")
        search = page.get_by_role("searchbox", name="Buscar serviços", exact=True)
        if reader:
            expect(page.locator("#rubyMetrics")).to_have_count(0)
            expect(page.locator("button[data-page=health]")).to_be_hidden()
            go(page, "library", mobile)
            expect(page.locator(".rg-zim-summary")).to_contain_text("3 arquivo(s)")
            page.get_by_role("searchbox", name="Pesquisar enciclopédias ZIM").fill("dicionario")
            expect(page.locator(".rg-zim-row")).to_have_count(1)
            go(page, "emergency", mobile)
            expect(page.get_by_role("heading", name="Comunicação familiar")).to_be_visible()
            expect(page.get_by_text("Estou em segurança.", exact=True)).to_be_visible()
            expect(page.get_by_role("checkbox", name="Contatos salvos")).to_be_disabled()
            expect(page.get_by_role("button", name="Limpar mensagens")).to_have_count(0)
            if mobile:
                capture(page, directory, "mobile/familia")
            page.get_by_role("button", name="Estou em segurança").click()
            expect(page.locator("#r4Notice")).to_contain_text("Atualizado")
            expect(page.get_by_text("Estou em segurança.", exact=True)).to_have_count(2)
            return

        expect(page.locator("#rubyMetrics")).to_contain_text(FAKE_IP)
        search.fill("jellyfin")
        expect(page.locator("#ruby a").filter(has_text="Jellyfin").first).to_be_visible()
        search.fill("")
        if not mobile:
            capture(page, directory, "dashboard")
        go(page, "health", mobile)
        expect(page.get_by_text("SMART aprovado", exact=True)).to_be_visible()
        expect(page.get_by_role("heading", name="Inventário do acervo")).to_be_visible()
        if not mobile:
            capture(page, directory, "operacoes")
        go(page, "library", mobile)
        expect(page.locator(".rg-zim-summary")).to_contain_text("3 arquivo(s)")
        expect(page.locator(".file-card").first).to_be_visible()
        if not mobile:
            capture(page, directory, "biblioteca-zim")
        go(page, "accounts", mobile)
        expect(page.get_by_text("familia-demo", exact=True)).to_be_visible()
        capture(page, directory, "mobile/contas" if mobile else "contas")
        go(page, "guide", mobile)
        expect(page.locator("#network-share-qr")).to_be_visible()
        assert FAKE_IP in page.locator("#network-share-url").input_value()
        capture(page, directory, "mobile/acesso-rede" if mobile else "acesso-rede")
    finally:
        context.close()
        assert not blocked, "O navegador tentou acessar uma origem externa"
        assert not errors, errors


def run(channel, directory):
    with TemporaryDirectory(prefix="survival-ruby-visual-") as temporary:
        folder = Path(temporary)
        data = folder / "data"
        server.ensure_db(data)
        variables = seed(data, folder)
        with mock.patch.dict("os.environ", variables), mock.patch.object(server.SurvivalHandler, "log_message"):
            with server.SurvivalHTTPServer(("127.0.0.1", 0), data) as service, sync_playwright() as playwright:
                origin = f"http://127.0.0.1:{service.server_port}"
                worker = threading.Thread(target=service.serve_forever, daemon=True)
                worker.start()
                try:
                    with playwright.chromium.launch(channel=channel, args=["--disable-background-networking"]) as browser:
                        check(browser, origin, directory)
                        check(browser, origin, directory, mobile=True)
                        check(browser, origin, directory, mobile=True, reader=True)
                finally:
                    service.shutdown()
                    worker.join()
    print("Ruby 4.0: desktop, celular, papéis, ZIM, painel e máscaras verificados.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="msedge")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    run(args.channel, args.screenshots)

