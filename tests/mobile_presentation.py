"""Portable mobile presentation smoke test.

Run: pip install playwright && python -m playwright install chromium
     python tests/mobile_presentation.py
Set DD_CHROMIUM to an installed Chromium executable if needed.
Screenshots are written to test-results/mobile/ (no account or save data required).
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "test-results" / "mobile"
OUT.mkdir(parents=True, exist_ok=True)
URL = (ROOT / "index.html").as_uri() + "?test=1&fast=1&nocloud=1&noads=1"

def state(page):
    return page.evaluate("window.__test.state()")

def wait_status(page, name):
    page.wait_for_function("(name) => window.__test && window.__test.state().status === name", arg=name)

def screenshot(page, size, name):
    page.wait_for_timeout(350)
    page.screenshot(path=str(OUT / f"{size}-{name}.png"), full_page=True)

def inside_viewport(page, selector, *, vertical=False):
    box = page.locator(selector).first.bounding_box()
    assert box, f"{selector} not visible"
    vp = page.viewport_size
    assert box["x"] >= -1 and box["x"] + box["width"] <= vp["width"] + 1, (selector, box, vp)
    if vertical:
        assert box["y"] >= -1 and box["y"] + box["height"] <= vp["height"] + 2, (selector, box, vp)

with sync_playwright() as p:
    exe = os.environ.get("DD_CHROMIUM")
    browser = p.chromium.launch(**({"executable_path": exe} if exe else {}))
    for width, height in [(320, 568), (390, 844), (430, 932)]:
        size = f"{width}x{height}"
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1,
                                is_mobile=True, has_touch=True)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(URL)
        page.wait_for_function("!!window.__test")
        page.locator(".dd-start").wait_for()
        screenshot(page, size, "01-title")
        page.locator(".dd-start").tap()
        page.locator("[data-character-start]").wait_for()
        inside_viewport(page, ".dd-classic-showcase")
        inside_viewport(page, ".dd-classic-portrait")
        inside_viewport(page, ".dd-classic-record")
        inside_viewport(page, "[data-character-start]", vertical=True)
        screenshot(page, size, "02-character")
        page.locator("[data-character-start]").tap()
        wait_status(page, "map")
        page.locator("[data-mapcard]").first.wait_for()
        page.locator("[data-actintro]").wait_for(state="hidden", timeout=8000)
        screenshot(page, size, "03-route")
        page.locator("[data-mapcard]").first.tap()
        wait_status(page, "battle")
        page.locator(".dd-drop").first.wait_for()
        page.wait_for_timeout(400)
        assert page.locator(".dd-drop").count() == 36
        inside_viewport(page, ".dd-board", vertical=True)
        inside_viewport(page, ".dd-action-row")
        # Normal stones have no central icon; a forced special must have one.
        page.evaluate("() => {window.__test.setCellType(0, 0);window.__test.setCellType(1, 0);window.__test.setCellSpecial(1,'star',false,false)}")
        page.wait_for_function("document.querySelector('[data-idx=\"0\"]').dataset.dropKind === 'normal' && document.querySelector('[data-idx=\"1\"]').dataset.dropKind === 'special'")
        assert page.locator("[data-idx='0'] img").count() == 0
        assert page.locator("[data-idx='1'] .mark-img").count() == 1
        screenshot(page, size, "04-battle")
        # Mouse-down/up separately is intentional: capture the actual preview before committing.
        box = page.locator("[data-idx='0']").bounding_box()
        x, y = box["x"]+box["width"]/2, box["y"]+box["height"]/2
        page.mouse.move(x,y)
        page.mouse.down()
        page.wait_for_function("document.querySelector('.dd-board-status').dataset.preview === '1'")
        assert page.locator(".dd-board-status-count").inner_text().endswith("個") or "個" in page.locator(".dd-board-status-count").inner_text()
        screenshot(page, size, "05-preview")
        page.mouse.up()
        page.wait_for_function("window.__test.state().used.length === 1")
        assert state(page)["tv"]["atk"] > 0
        page.wait_for_function("!window.__test.state().locked")
        # Win deterministically, without altering the published game rules.
        page.evaluate("() => {window.__test.weaken();window.__test.addAtk(5000);window.__test.setPierce(true);window.__test.resolve()}")
        wait_status(page, "reward")
        page.locator(".dd-reward-panel").wait_for()
        page.wait_for_timeout(450)
        screenshot(page, size, "06-reward")
        page.locator(".dd-reward-option").first.tap()
        wait_status(page, "map")
        page.locator("[data-mapcard]").first.wait_for()
        screenshot(page, size, "07-route-after-reward")
        assert page.locator("[data-mapcard]").count() >= 1
        cards = [card.bounding_box() for card in page.locator("[data-mapcard]").all()]
        assert all(b and b["width"] >= 42 and b["x"] >= -1 and b["x"] + b["width"] <= width + 1 for b in cards), cards
        assert all(abs(b["y"] - cards[0]["y"]) < 3 for b in cards), "routes should be side by side"
        assert page.locator(".dd-classic-route-cards").count() == 1
        assert not errors, (size, errors)
        print(f"PASS {size}: title, character, route, normal/special, preview, attack, victory, reward")
        page.close()
    browser.close()
