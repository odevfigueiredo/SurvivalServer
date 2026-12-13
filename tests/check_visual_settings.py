"""Exercita e fotografa as configurações com contas e acervo de demonstração."""
import secrets
import argparse
import re
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from check_visual_ruby import MASK, READER, USER, PASSWORD, seed, server
from test_browser_smoke import local_page


UPDATED_PASSWORD = secrets.token_urlsafe(20)


def login(page, origin, username, *, password=PASSWORD, fragment=""):
    page.goto(origin + "/" + fragment, wait_until="domcontentloaded")
    expect(page.locator("#loginScreen")).to_be_visible()
    page.locator("#loginUsername").fill(username)
    page.locator("#loginPassword").fill(password)
    page.locator("#loginForm button[type=submit]").click()
    expect(page.locator("#shell")).to_be_visible()


def heading(page):
    return page.locator("#page-settings").get_by_role("heading", level=1)


def open_settings(page, *, keyboard=False):
    gear = page.locator("#settingsButton")
    if page.evaluate("window.matchMedia('(max-width: 850px)').matches"):
        gear = page.locator('[data-dock=settings]')
        expect(gear).to_have_accessible_name("Ajustes")
    else:
        expect(gear).to_have_accessible_name("Abrir configurações")
    if keyboard:
        gear.focus()
        gear.press("Enter")
    else:
        gear.click()
    expect(heading(page)).to_be_visible()
    expect(heading(page)).to_be_focused()


def assert_layout(page):
    width = page.evaluate("({view: innerWidth, page: document.documentElement.scrollWidth})")
    assert width["page"] <= width["view"] + 1, f"Rolagem horizontal: {width}"
    assert page.locator("#page-settings input:visible, #page-settings select:visible").evaluate_all(
        "(fields) => fields.every(field => field.labels.length || field.hasAttribute('aria-label'))"
    ), "Campo de configuração sem rótulo"


def capture(page, output, name, *, section=None):
    assert_layout(page)
    if output is None:
        return
    target = output / name
    target.parent.mkdir(parents=True, exist_ok=True)
    password_fields = page.locator("#page-settings input[type=password]:visible")
    assert all(not field.input_value() for field in password_fields.all())
    mask = page.locator(MASK.replace("input[type=password], ", "") + ", [data-private-address], #settingsDeployment dd")
    page.mouse.move(0, 0)
    if section is None:
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=target, animations="disabled", mask=[mask], mask_color="#211821")
    else:
        section.screenshot(path=target, animations="disabled", mask=[mask], mask_color="#211821")


def submit(page, selector):
    page.locator(selector).locator("button[type=submit]").click()


def check_admin(browser, origin, output):
    with local_page(browser, origin) as page:
        page.set_viewport_size({"width": 1440, "height": 1100})
        login(page, origin, USER)
        open_settings(page, keyboard=True)
        form = page.locator("#serverSettingsForm")
        expect(form).to_be_visible()
        expect(page.locator("#settingsName")).to_be_enabled()
        assert_layout(page)
        capture(page, output, "desktop/13-configuracoes.png")

        page.locator("#settingsName").fill("Survival da Família")
        page.locator("#settingsPageSize").select_option("20")
        page.locator("#settingsSessionHours").fill("6")
        page.locator("#settingsUploadLimit").fill("128")
        previews = page.locator("#settingsPreviews")
        previews.uncheck()
        service_controls = page.locator(".settings-services summary")
        service_controls.click()
        page.locator("#settingsPort-8445").fill("9445")
        page.locator("#settingsVisible-8452").uncheck()
        service_controls.click()
        with page.expect_response(lambda response: response.url.endswith("/api/settings") and
                                  response.request.method == "PUT") as event:
            submit(page, "#serverSettingsForm")
        assert event.value.ok, event.value.json()
        expect(page.locator("#settingsStatus")).to_have_text("Configurações salvas.")
        page.reload()
        expect(page.locator("#settingsButton")).to_be_visible()
        if not heading(page).is_visible():
            open_settings(page)
        expect(page.locator("#settingsName")).to_have_value("Survival da Família")
        expect(page.locator("#settingsPageSize")).to_have_value("20")
        expect(page.locator("#settingsSessionHours")).to_have_value("6")
        expect(page.locator("#settingsUploadLimit")).to_have_value("128")
        expect(previews).not_to_be_checked()
        service_controls.click()
        expect(page.locator("#settingsPort-8445")).to_have_value("9445")
        expect(page.locator("#settingsVisible-8452")).not_to_be_checked()
        page.locator("button[data-page=services]").click()
        services = page.locator("#page-services .nas-service-card")
        jellyfin = services.filter(has=page.get_by_role("heading", name="Jellyfin", exact=True))
        expect(jellyfin.get_by_role("link")).to_have_attribute("href", re.compile(r":9445/$"))
        expect(services.get_by_role("heading", name="Navidrome", exact=True)).to_have_count(0)

    with local_page(browser, origin, mobile=True) as admin_mobile:
        login(admin_mobile, origin, USER, fragment="#settings")
        expect(heading(admin_mobile)).to_be_visible()
        expect(admin_mobile.locator("#settingsName")).to_have_value("Survival da Família")
        capture(admin_mobile, output, "mobile/14-configuracoes-servidor.png",
                section=admin_mobile.get_by_role("region", name="Portal e biblioteca"))


def check_reader(browser, origin, output):
    with local_page(browser, origin, mobile=True) as page:
        login(page, origin, READER)
        open_settings(page)
        expect(page.locator("#serverSettingsForm")).to_be_hidden()
        expect(page.locator("#preferencesForm")).to_be_visible()
        capture(page, output, "mobile/13-configuracoes.png")
        page.set_viewport_size({"width": 320, "height": 720})
        assert_layout(page)
        page.locator("#prefStartPage").select_option("library")
        page.locator("#prefLibraryView").select_option("list")
        submit(page, "#preferencesForm")
        expect(page.locator("#prefStartPage")).to_have_value("library")
        expect(page.locator("#prefLibraryView")).to_have_value("list")
        page.evaluate("history.replaceState(null, '', '/')")
        page.reload()
        expect(page.locator("#page-library")).to_be_visible()
        expect(page.locator("#viewList")).to_have_attribute("aria-pressed", "true")
        open_settings(page)
        expect(page.locator("#prefStartPage")).to_have_value("library")
        expect(page.locator("#prefLibraryView")).to_have_value("list")

        password = page.locator("#changeOwnPassword")
        password.locator("#currentPassword").fill("Senha atual inválida de teste")
        password.locator("#newOwnPassword").fill(UPDATED_PASSWORD)
        submit(page, "#changeOwnPassword")
        expect(page.locator("#passwordStatus")).to_contain_text(re.compile("senha atual", re.I))
        password.locator("#currentPassword").fill(PASSWORD)
        password.locator("#newOwnPassword").fill(UPDATED_PASSWORD)
        submit(page, "#changeOwnPassword")
        expect(page.locator("#loginScreen")).to_be_visible()
        expect(page.locator("#loginNotice")).to_be_visible()
        login(page, origin, READER, password=UPDATED_PASSWORD)
        expect(page.locator("#page-library")).to_be_visible()


def run(channel, output):
    with TemporaryDirectory(prefix="survival-settings-demo-") as temp:
        folder = Path(temp)
        data = folder / "data"
        server.ensure_db(data)
        env = seed(data, folder)
        with patch.dict("os.environ", env), patch.object(server.SurvivalHandler, "log_message"):
            with server.SurvivalHTTPServer(("127.0.0.1", 0), data) as service, sync_playwright() as playwright:
                worker = threading.Thread(target=service.serve_forever, daemon=True)
                worker.start()
                origin = f"http://127.0.0.1:{service.server_port}"
                try:
                    with playwright.chromium.launch(channel=channel, args=["--disable-background-networking"]) as browser:
                        check_admin(browser, origin, output)
                        check_reader(browser, origin, output)
                finally:
                    service.shutdown()
                    worker.join()
    print("Configurações: desktop, celular, foco, permissões, persistência e capturas verificados.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="msedge")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    run(args.channel, args.screenshots)
