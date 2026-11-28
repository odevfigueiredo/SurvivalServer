"""Validação visual local com Playwright 1.48+ e dados descartáveis.

    python tests/check_visual_nas.py --channel msedge
    python tests/check_visual_nas.py --channel msedge --screenshots CAMINHO
"""
from __future__ import annotations

import argparse
import contextlib
import io
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import zlib
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server as core
from test_browser_smoke import ADMIN_PASSWORD, READER_PASSWORD, go_to_page, login
from test_preview import pdf_fixture


PNG_HEADER = b"\x89PNG\r\n\x1a\n"
SCREEN_MASK = (
    ".network-address-value, #network-session-url, #network-share-url, #network-lan-interface, "
    ".network-qr, #network-share-qr, canvas, "
    ".nas-service-card a, a[href^='http:'], a[href^='https:'], input[type='password']"
)
PRINTED_ADDRESS = re.compile(r"https?://|(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)")
FAKE_ACCESS = {
    "access_urls": [
        {"url": "http://192.0.2.10:8765", "kind": "lan"},
        {"url": "http://198.51.100.20:8765", "kind": "lan"},
    ],
    "lan_enabled": True,
    "scheme": "http",
    "port": 8765,
}


def png_chunk(name, payload):
    return struct.pack(">I", len(payload)) + name + payload + struct.pack(">I", zlib.crc32(name + payload))


def sample_png(*, large=False):
    width, height = 360, 240
    rows = []
    for y in range(height):
        row = bytearray(b"\x00")
        for x in range(width):
            ridge = height * 0.76 - max(0, 95 - abs(x - 208), 54 - abs(x - 90))
            sun = (x - 75) ** 2 + (y - 54) ** 2 < 19**2
            if y > height * 0.80 + (x % 25) / 5:
                color = (51, 98, 115)
            elif y > ridge:
                color = (27, 70, 77)
            elif sun:
                color = (255, 208, 119)
            else:
                color = (149 + y // 4, 192 + y // 7, 196)
            row.extend(color)
        rows.append(row)
    image = PNG_HEADER + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    if large:
        image += png_chunk(b"tEXt", b"Comment\x00" + b"a" * (8 * 1024**2))
    return image + png_chunk(b"IDAT", zlib.compress(b"".join(rows))) + png_chunk(b"IEND", b"")


def seed(data, pdf):
    core.ensure_db(data)
    core.add_user(data, "admin", ADMIN_PASSWORD, "admin")
    core.add_user(data, "familia", READER_PASSWORD, "leitor")
    fixtures = (
        ("Manual de exemplo.pdf", pdf, "Manuais", "Documento sintético para verificar a capa em grade"),
        ("Paisagem de exemplo.png", sample_png(), "Mapas", "Ilustração sintética para verificar a prévia de imagem"),
        ("Imagem acima de 8 MB.png", sample_png(large=True), "Outros", "Disponível para abrir ou baixar"),
    )
    first_file = None
    for filename, contents, category, description in fixtures:
        file_id = core.add_stream(data, filename, io.BytesIO(contents), len(contents), category, description)
        if first_file is None:
            first_file = file_id
    return first_file, len(fixtures)


@contextlib.contextmanager
def visual_renderer(server, pdf):
    pdftoppm = shutil.which("pdftoppm")
    if sys.platform == "linux" and pdftoppm and shutil.which("prlimit"):
        print("PDF visual com o renderizador Linux usado pelo servidor.")
        yield
        return

    if pdftoppm:
        rendered = subprocess.run(
            [pdftoppm, "-f", "1", "-l", "1", "-scale-to", "320", "-singlefile", "-png", "-"],
            input=pdf, capture_output=True, timeout=10, check=True,
        ).stdout
        assert rendered.startswith(PNG_HEADER), "Poppler não retornou a miniatura da fixture."
        print("PDF visual com miniatura do Poppler nativo. A camada de renderização do servidor foi substituída neste teste.")
    else:
        rendered = sample_png()
        print("PDF visual com miniatura simulada. O Poppler está indisponível e o teste cobre a interface.")
    with mock.patch.object(server.pdf_previews, "render", return_value=rendered):
        yield


@contextlib.contextmanager
def local_page(browser, origin, mobile):
    viewport = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 950}
    context = browser.new_context(viewport=viewport, is_mobile=mobile, has_touch=mobile, service_workers="block")
    requests, blocked, errors = [], [], []

    def enforce_loopback(route):
        target = route.request.url
        if target.startswith(("blob:" + origin + "/", "data:")):
            route.continue_()
            return
        if not target.startswith(origin + "/"):
            blocked.append(route.request.resource_type)
            route.abort()
            return
        path = urlsplit(target).path
        requests.append(path)
        if path == "/api/access":
            route.fulfill(json=FAKE_ACCESS)
        else:
            route.continue_()

    def block_websocket(route):
        blocked.append("WebSocket")
        route.close()

    context.route("**/*", enforce_loopback)
    context.route_web_socket("**/*", block_websocket)
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(type(error).__name__))
    try:
        yield page, requests
    finally:
        context.close()
        assert not blocked, f"A página tentou {len(blocked)} solicitação(ões) fora do fluxo HTTP local."
        assert not errors, f"A página registrou {len(errors)} erro(s) de JavaScript."


def capture(page, directory, name):
    if directory is None:
        return
    page.evaluate("window.scrollTo(0, 0)")
    page.screenshot(
        path=directory / (name + ".png"),
        animations="disabled",
        full_page=True,
        mask=[page.locator(SCREEN_MASK), page.get_by_text(PRINTED_ADDRESS)],
        mask_color="#15191e",
    )


def check_services(page, expect, directory, prefix, mobile):
    home = page.locator("#homeServices")
    for service in ("Jellyfin", "SurvivalServer"):
        expect(home.get_by_role("heading", name=service)).to_be_visible()
    expect(home.get_by_role("heading", name="Kiwix")).to_have_count(0)
    expect(home.get_by_role("heading", name="Cockpit")).to_have_count(0 if mobile else 1)

    go_to_page(page, "services", mobile=mobile)
    all_services = page.locator("#allServices")
    kiwix = all_services.locator(".nas-service-card").filter(has=page.get_by_role("heading", name="Kiwix"))
    expect(kiwix).to_contain_text("Planejado")
    expect(kiwix.get_by_role("link")).to_have_count(0)
    expect(all_services.get_by_role("heading", name="Cockpit")).to_have_count(0 if mobile else 1)
    links = all_services.get_by_role("link")
    assert links.count() > 0, "Os atalhos dos serviços instalados não foram mostrados."
    for link in links.all():
        target = urlsplit(link.get_attribute("href"))
        assert target.scheme == "https" and target.hostname == "127.0.0.1", "Atalho não usa o mesmo host local por HTTPS."
        expect(link).not_to_have_text(PRINTED_ADDRESS)
    capture(page, directory, prefix + "-servicos")


def check_library(page, expect, directory, prefix, mobile, count):
    go_to_page(page, "library", mobile=mobile)
    listing = page.locator("#filesList")
    expect(listing.locator(".file-card")).to_have_count(count)
    expect(listing).to_have_class(re.compile(r"\bnas-grid\b"))
    expect(page.locator("#viewGrid")).to_have_attribute("aria-pressed", "true")
    assert listing.locator(".file-info").evaluate_all(
        "items => items.every(item => item.getBoundingClientRect().right <= "
        "item.closest('.file-card').getBoundingClientRect().right)"
    ), "Os textos da grade ultrapassaram a largura dos cartões."
    upload = page.locator("#uploadButton")
    if mobile:
        expect(upload).to_be_hidden()
    else:
        expect(upload).to_be_visible()

    for filename in ("Manual de exemplo.pdf", "Paisagem de exemplo.png"):
        cover = listing.get_by_role("button", name="Visualizar " + filename, exact=True)
        cover.scroll_into_view_if_needed()
        expect(cover.locator("img")).to_be_visible(timeout=15_000)
        assert cover.locator("img").evaluate("(img) => img.complete && img.naturalWidth > 1"), "A prévia não foi decodificada."
    large = listing.get_by_role("button", name="Visualizar Imagem acima de 8 MB.png", exact=True)
    assert large.get_attribute("data-preview-url") is None, "A imagem grande recebeu uma prévia automática."
    expect(large.locator("img")).to_have_count(0)
    capture(page, directory, prefix + "-biblioteca-grade")

    page.locator("#viewList").click()
    expect(page.locator("#viewList")).to_have_attribute("aria-pressed", "true")
    expect(listing).not_to_have_class(re.compile(r"\bnas-grid\b"))
    expect(listing.locator(".file-card")).to_have_count(count)
    capture(page, directory, prefix + "-biblioteca-lista")
    page.locator("#viewGrid").click()
    expect(page.locator("#viewGrid")).to_have_attribute("aria-pressed", "true")


def check_persona(browser, origin, pdf_id, count, expect, directory, *, mobile=False):
    with local_page(browser, origin, mobile) as (page, requests):
        page.goto(origin, wait_until="domcontentloaded")
        status = page.evaluate("(path) => fetch(path).then(response => response.status)", f"/api/files/{pdf_id}/preview")
        assert status == 401, "A prévia de PDF deveria exigir autenticação."
        username, password = ("familia", READER_PASSWORD) if mobile else ("admin", ADMIN_PASSWORD)
        login(page, origin, username, password, expect, count)
        prefix = "mobile-leitor" if mobile else "desktop-admin"
        check_services(page, expect, directory, prefix, mobile)
        assert not any(path.endswith(("/health", "/diagnostics")) for path in requests), (
            "Exibir os serviços disparou uma consulta de integridade."
        )
        check_library(page, expect, directory, prefix, mobile, count)
        go_to_page(page, "guide", mobile=mobile)
        expect(page.locator("#network-session-url")).to_be_visible()
        expect(page.locator("#network-share-url")).to_be_visible()
        expect(page.locator("#network-share-qr")).to_be_visible()
        capture(page, directory, prefix + "-acesso-na-rede")
        print(prefix + " OK: permissões, serviços, biblioteca e rede.")


def run(channel, screenshots):
    from playwright.sync_api import expect, sync_playwright

    if screenshots is not None:
        screenshots.mkdir(parents=True, exist_ok=True)
    pdf = pdf_fixture()
    with tempfile.TemporaryDirectory() as temporary:
        data = Path(temporary) / "dados-teste"
        pdf_id, count = seed(data, pdf)
        with core.SurvivalHTTPServer(("127.0.0.1", 0), data) as server:
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
            thread.start()
            try:
                with visual_renderer(server, pdf), sync_playwright() as playwright:
                    browser = playwright.chromium.launch(
                        channel=channel, args=["--dns-prefetch-disable", "--no-proxy-server"]
                    )
                    try:
                        origin = f"http://127.0.0.1:{server.server_port}"
                        check_persona(browser, origin, pdf_id, count, expect, screenshots)
                        check_persona(browser, origin, pdf_id, count, expect, screenshots, mobile=True)
                    finally:
                        browser.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Canal Chromium instalado, como msedge ou chrome.")
    parser.add_argument("--screenshots", type=Path, metavar="DIR", help="Salva capturas com máscara opaca de endereços e QR.")
    args = parser.parse_args()
    run(args.channel, args.screenshots)
