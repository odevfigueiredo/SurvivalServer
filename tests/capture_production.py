"""Regenerate screenshots of the recovered portal with offline HTTP fixtures."""
import argparse
import io
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from check_visual_ruby import FAKE_IP, MASK, READER, USER, go, login, seed, server
from check_visual_servidor import sample_png, visual_renderer
from test_preview import pdf_fixture


def captures(browser, origin, output, mobile=False):
    folder = output / ("mobile" if mobile else "desktop")
    folder.mkdir(parents=True, exist_ok=True)
    viewport = {"width": 390, "height": 844} if mobile else {"width": 1920, "height": 1080}
    with browser.new_context(
        viewport=viewport, is_mobile=mobile, has_touch=mobile, locale="pt-BR", service_workers="block",
    ) as context:
        issues = []
        def request(route):
            url = urlsplit(route.request.url)
            if url.scheme in {"data", "blob"} or f"{url.scheme}://{url.netloc}" == origin:
                route.continue_()
            else:
                issues.append("Requisição externa bloqueada")
                route.abort()
        context.route("**/*", request)
        context.route_web_socket("**/*", lambda route: route.close())
        page = context.new_page()
        page.on("pageerror", lambda err: issues.append(type(err).__name__))
        page.route("**/api/access", lambda route: route.fulfill(json={
            "access_urls": [{"url": f"http://{FAKE_IP}:8765", "kind": "lan"}],
            "lan_enabled": True, "scheme": "http", "port": 8765,
        }))

        def shot(name, target=None):
            if target is None:
                page.evaluate("window.scrollTo(0, 0)")
            else:
                target.evaluate("node => node.scrollIntoView({block: 'start'})")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            page.screenshot(path=folder / f"{name}.png", animations="disabled",
                            mask=[page.locator(MASK)], mask_color="#211821")

        page.goto(origin)
        expect(page.locator("#loginScreen")).to_be_visible()
        # Ruby 5 captures the shared login screen once for both galleries.
        expect(page.locator("#loginPassword")).to_have_value("")
        login(page, origin, READER if mobile else USER)
        page.evaluate("showPage('ruby-legacy')")
        if not mobile:
            expect(page.locator("#rubyMetrics")).to_contain_text(FAKE_IP)
        shot("02-dashboard")
        if not mobile:
            go(page, "services", mobile)
            expect(page.locator(".nas-service-card:visible").get_by_text("ntfy", exact=True)).to_be_visible()
            shot("03-servicos-servidor")
        go(page, "library", mobile)
        expect(page.locator(".rg-zim-summary")).to_contain_text("3 arquivo(s)")
        if not mobile:
            shot("04-catalogo-zim")
        picture = page.locator(".file-card").filter(has_text="Paisagem de exemplo.png")
        pdf = page.locator(".file-card").filter(has_text="Manual de exemplo.pdf")
        media = page.locator("#filesList")
        media.scroll_into_view_if_needed()
        expect(picture.locator(".nas-preview img")).to_be_visible()
        if not mobile:
            expect(pdf.locator(".nas-preview img")).to_be_visible()
        shot("05-biblioteca-grade", page.locator(".library-head"))
        if not mobile:
            page.locator("#viewList").click()
            expect(page.locator("#viewList")).to_have_attribute("aria-pressed", "true")
            shot("06-biblioteca-lista", page.locator(".library-head"))
            page.locator("#uploadButton").click()
            expect(page.locator("#uploadModal")).to_be_visible()
            shot("07-gerenciar-arquivos")
            page.keyboard.press("Escape")
            if page.locator("#uploadModal").is_visible():
                page.locator("#closeUpload").click()
            go(page, "health", mobile)
            expect(page.get_by_text("SMART aprovado", exact=True)).to_be_visible()
            shot("08-operacoes")
            target = page.get_by_role("heading", name="Backups criptografados").locator("..")
            shot("09-backups-e-inventario", target)
            go(page, "accounts", mobile)
            expect(page.get_by_text(READER, exact=True)).to_be_visible()
            shot("10-contas")
        go(page, "emergency", mobile)
        expect(page.get_by_role("heading", name="Comunicação familiar")).to_be_visible()
        if mobile:
            expect(page.get_by_role("checkbox", name="Contatos salvos")).to_be_disabled()
        shot("11-central-familiar")
        go(page, "guide", mobile)
        expect(page.locator("#network-share-qr")).to_be_visible()
        shot("12-acesso-local")
        assert not issues, issues


def run(channel, output):
    with TemporaryDirectory(prefix="survival-production-demo-") as temp:
        temporary = Path(temp)
        data = temporary / "data"
        server.ensure_db(data)
        env = seed(data, temporary)
        pdf = pdf_fixture()
        for name, category, contents in (
            ("Manual de exemplo.pdf", "Manuais", pdf),
            ("Paisagem de exemplo.png", "Mapas", sample_png()),
        ):
            server.add_stream(data, name, io.BytesIO(contents), len(contents), category, "Material de demonstração")
        with patch.dict("os.environ", env), patch.object(server.SurvivalHandler, "log_message"):
            with server.SurvivalHTTPServer(("127.0.0.1", 0), data) as service:
                worker = threading.Thread(target=service.serve_forever, daemon=True)
                worker.start()
                origin = f"http://127.0.0.1:{service.server_port}"
                try:
                    with visual_renderer(service, pdf), sync_playwright() as playwright:
                        with playwright.chromium.launch(channel=channel, args=["--disable-background-networking"]) as browser:
                            captures(browser, origin, output)
                            captures(browser, origin, output, mobile=True)
                finally:
                    service.shutdown()
                    worker.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--channel", default="msedge")
    args = parser.parse_args()
    run(args.channel, args.output)
