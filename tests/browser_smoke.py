"""Optional end-to-end check. Use PYTHONPATH=. python tests/browser_smoke.py."""
import json
from pathlib import Path
from shutil import which
from threading import Thread

from playwright.sync_api import sync_playwright, expect
from workflow_composer import Engine
from workflow_composer.server import make_server

ROOT = Path(__file__).resolve().parents[1]


def exercise(browser, server):
    page = browser.new_page()
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda e: errors.append(e))
    page.on("dialog", lambda d: d.accept())
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    expect(page.locator(".node")).to_have_count(5)
    for width in [320, 390, 700, 1024, 1280]:
        page.set_viewport_size({"width": width, "height": 860})
        assert page.evaluate("document.documentElement.scrollWidth") == width
    page.click("#validate")
    expect(page.locator("#notice")).to_contain_text("Valid workflow")
    page.click("#run")
    expect(page.locator("#activity")).to_contain_text("Approval required")
    with page.expect_download() as download:
        page.click("#checkpoint")
    state = json.loads(download.value.path().read_text())
    assert Engine().resume(state, approve="review")["status"] == "completed"
    page.get_by_role("button", name="Approve", exact=True).click()
    expect(page.locator("#activity")).to_contain_text("Completed")
    page.click('[data-node="export_batch"]')
    expect(page.locator("#outputJSON")).to_contain_text("INV-144")
    page.click("#add")
    expect(page.locator(".node")).to_have_count(6)
    page.fill("#nodeId", "final")
    page.locator('#edges [value="export_batch"]').uncheck()
    page.locator('#edges [value="balance"]').check()
    page.fill("#args", '{"total":{"$ref":"nodes.balance"}}')
    page.click("#apply")
    expect(page.locator("#notice")).to_contain_text("Node saved")
    with page.expect_download() as download:
        page.click("#export")
    flow = json.loads(download.value.path().read_text())
    assert flow["nodes"][-1]["needs"] == ["balance"]
    page.click("#remove")
    expect(page.locator(".node")).to_have_count(5)
    page.click("#inputTab")
    page.fill("#data", '{"invoices":[],"limit":1000}')
    page.click("#run")
    expect(page.locator("#activity")).to_contain_text("Completed")
    with page.expect_file_chooser() as chooser:
        page.click("#import")
    chooser.value.set_files(str(ROOT / "examples" / "triage.json"))
    expect(page.locator(".node")).to_have_count(3)
    page.click("#inputTab")
    with page.expect_file_chooser() as chooser:
        page.click("#loadData")
    chooser.value.set_files(str(ROOT / "examples" / "ticket.json"))
    expect(page.locator("#data")).to_have_value(json.dumps(
        json.loads((ROOT / "examples" / "ticket.json").read_text()), indent=2))
    page.click("#run")
    expect(page.locator("#activity")).to_contain_text("Completed")
    page.click('[data-node="handoff"]')
    expect(page.locator("#outputJSON")).to_contain_text("billing")
    page.set_viewport_size({"width": 390, "height": 850})
    page.click("#reset")
    expect(page.locator(".node")).to_have_count(5)
    page.click("#run")
    page.get_by_role("button", name="Reject", exact=True).click()
    expect(page.locator("#activity")).to_contain_text("Rejected")
    assert not errors, errors


if __name__ == "__main__":
    with make_server(0) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=which("chromium"))
                exercise(browser, server)
                browser.close()
        finally:
            server.shutdown()
    print("Browser checks passed")
