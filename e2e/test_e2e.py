"""Full user journey through the real UI (headless Chromium, python Playwright).

Run via ./run_e2e.sh, which starts the backend (port 8004) and a production build of the
frontend (port 5176). Screenshots land in docs/screenshots/.
"""
from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get("E2E_BASE_URL", "http://127.0.0.1:5176")
SHOTS = ROOT / "docs" / "screenshots"
TESTSET = ROOT / "backend" / "ml" / "testset" / "images"
AXE = (ROOT / "frontend/node_modules/axe-core/axe.min.js").read_text(encoding="utf-8")
FIXTURES = ROOT / "backend" / "tests" / "fixtures"


def photo(name: str, fixture: str) -> Path:
    p = TESTSET / name
    return p if p.exists() else FIXTURES / fixture


def shot(page: Page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    expect(page.locator(".toast")).to_have_count(0, timeout=8000)  # no stale toasts in screenshots
    page.wait_for_timeout(350)  # let bar transitions finish
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=False)


def fits(page: Page, where: str) -> None:
    """Nothing scrolls sideways and no button, link or field is cut off at the edge of a phone screen."""
    out = page.evaluate("""() => {
        const W = document.documentElement.clientWidth, bad = [];
        if (document.documentElement.scrollWidth > W) bad.push('page scrolls sideways');
        for (const e of document.querySelectorAll('button, a, input, select')) {
            const r = e.getBoundingClientRect();
            if (!r.width || e.closest('.skip-link, .sr-only') || getComputedStyle(e).position === 'absolute') continue;
            if (r.left < -1 || r.right > W + 1) bad.push(e.outerHTML.slice(0, 90));
        }
        return bad; }""")
    assert not out, (where, out)


def accessible(page: Page, where: str) -> None:
    """axe-core: labels, names, roles, contrast. Fails on anything 'serious' or 'critical'."""
    page.evaluate(AXE)
    found = page.evaluate("""async () => (await axe.run(document, {resultTypes: ['violations']})).violations
        .filter(v => ['serious', 'critical'].includes(v.impact))
        .map(v => [v.id, v.help, v.nodes.slice(0, 4).map(n => n.target.join(' ') + ' ' + (n.any[0]?.message ?? ''))])""")
    assert not found, (where, found)


def login(page: Page, email: str, password: str) -> None:
    page.goto(f"{BASE}/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="What’s on your plate?")).to_be_visible()


def test_full_journey():
    email = f"e2e_{uuid.uuid4().hex[:8]}@example.com"
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("E2E_CHROMIUM") or None)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        # 1. register -> lands on profile setup
        page.goto(f"{BASE}/register")
        expect(page.get_by_role("heading", name="Create your account")).to_be_visible()
        page.get_by_label("Name").fill("Priya")
        page.get_by_label("Email").fill(email)
        page.get_by_label("Password").fill("secret123")
        page.get_by_role("button", name="Create account").click()
        expect(page.get_by_role("heading", name="Set your daily target")).to_be_visible()

        # 2. complete profile -> targets with the formula
        page.get_by_label("Age").fill("21")
        page.get_by_label("Height").fill("165")
        page.get_by_label("Weight").fill("58")
        page.get_by_role("button", name="Female").click()
        page.get_by_label("Activity").select_option("moderate")
        page.get_by_role("button", name="Maintain").click()
        # Mifflin-St Jeor: 10*58 + 6.25*165 - 5*21 - 161 = 1345.25; x1.55 = 2085 -> 2090
        expect(page.get_by_test_id("target-kcal")).to_have_text("2,090")
        expect(page.get_by_test_id("targets")).to_contain_text("10 x 58 kg + 6.25 x 165 cm - 5 x 21 y - 161")
        page.get_by_test_id("save-profile").click()
        expect(page.get_by_test_id("save-profile")).to_contain_text("Saved")

        # 3. first save redirects to Snap; upload a real pizza photo
        expect(page.get_by_role("heading", name="What’s on your plate?")).to_be_visible(timeout=5000)
        page.get_by_test_id("file-input").set_input_files(str(photo("pizza/pizza_1.jpg", "pizza.jpg")))
        matches = page.get_by_role("group", name="Top matches")
        expect(matches).to_be_visible(timeout=30000)
        expect(matches.get_by_role("button")).to_have_count(5)
        pizza_chip = matches.get_by_role("button", name=re.compile(r"^Margherita Pizza"))
        expect(pizza_chip).to_be_visible()
        pizza_chip.click()
        expect(page.get_by_test_id("picked-food")).to_have_text("Margherita Pizza")

        # the result explains itself: provenance + a decision/confidence line
        expect(page.get_by_test_id("nutrition-source")).to_contain_text("USDA verified")

        # 4. choose portion: 2 slices (86 g each, 266 kcal/100 g from USDA FDC 2708616)
        page.get_by_label("Serving").select_option("1 slice")
        page.get_by_role("button", name="More").click()  # steps are half servings
        page.get_by_role("button", name="More").click()
        expect(page.get_by_test_id("qty")).to_have_value("2")
        expect(page.get_by_test_id("portion-kcal")).to_have_text("458")
        expect(page.get_by_test_id("extra-sugar")).to_contain_text(" g")
        expect(page.get_by_test_id("extra-satfat")).to_contain_text(" g")
        page.get_by_role("group", name="Meal").get_by_role("button", name="Dinner").click()
        page.get_by_test_id("save-meal").click()
        expect(page.get_by_test_id("saved")).to_contain_text("Logged Margherita Pizza")

        # 5. diary shows the meal; edit the portion
        page.get_by_role("link", name="View diary").click()
        row = page.get_by_test_id("meal-row").filter(has_text="Margherita Pizza")
        expect(row).to_be_visible()
        expect(row.get_by_test_id("meal-kcal")).to_have_text("458")
        expect(page.get_by_test_id("day-kcal")).to_have_text("458")
        row.click()
        page.get_by_role("button", name="More").click()
        expect(page.get_by_test_id("update-meal")).to_contain_text("572")
        page.get_by_test_id("update-meal").click()
        expect(row.get_by_test_id("meal-kcal")).to_have_text("572")
        expect(row).to_contain_text("2.5 × 1 slice · 215 g")

        # 5b. a second dish from the same photo, by drawing a box
        page.get_by_role("link", name="Snap").first.click()
        page.get_by_test_id("file-input").set_input_files(str(photo("pizza/pizza_1.jpg", "pizza.jpg")))
        page.get_by_role("button", name="Add another item from this photo").click(timeout=30000)
        area = page.locator(".region-area").bounding_box()
        page.mouse.move(area["x"] + 20, area["y"] + 20)
        page.mouse.down()
        page.mouse.move(area["x"] + area["width"] * 0.6, area["y"] + area["height"] * 0.6, steps=5)
        page.mouse.up()
        page.get_by_role("button", name="Recognise this part").click()
        expect(page.get_by_role("group", name="Top matches")).to_be_visible(timeout=30000)

        # 5c. a food that isn't in the list, with typed calories; size changes the numbers
        page.get_by_label("Search foods").fill("Nani's special")
        page.get_by_role("button", name=re.compile("with my own calories")).click()
        page.get_by_label("Calories (kcal)").fill("200")
        page.get_by_role("button", name="Save food").click()
        expect(page.get_by_test_id("picked-food")).to_have_text("Nani's special")
        expect(page.get_by_test_id("portion-kcal")).to_have_text("200")
        page.get_by_label("Search foods").fill("roti")
        page.get_by_role("option", name=re.compile("Roti")).first.click()
        expect(page.get_by_test_id("kcal-range")).to_be_visible()
        medium = page.get_by_test_id("portion-kcal").inner_text()
        page.get_by_role("button", name="Small").click()
        expect(page.get_by_test_id("portion-kcal")).not_to_have_text(medium)

        # 6. trends renders with that day
        page.get_by_role("link", name="Trends").first.click()
        expect(page.get_by_test_id("avg-kcal")).to_contain_text("572")
        expect(page.get_by_role("img", name=re.compile("Calories per day"))).to_be_visible()
        expect(page.get_by_text("Margherita Pizza", exact=True)).to_be_visible()

        # 6b. delete goes through a confirm dialog
        page.get_by_role("link", name="Diary").first.click()
        row = page.get_by_test_id("meal-row").filter(has_text="Margherita Pizza")
        row.click()
        page.get_by_role("button", name="Remove").click()
        dialog = page.get_by_role("alertdialog")
        expect(dialog).to_be_visible()
        dialog.get_by_role("button", name="Cancel").click()
        expect(dialog).to_have_count(0)
        expect(row).to_be_visible()

        # 6c. model card page
        page.get_by_role("link", name="Model", exact=True).first.click()
        expect(page.get_by_role("heading", name="How recognition works")).to_be_visible()
        expect(page.get_by_text("not trained by this project")).to_be_visible()
        expect(page.get_by_text("Measured quality")).to_be_visible()
        shot(page, "model-desktop")

        # 7. screenshots with the seeded demo account (a month of data)
        page.get_by_role("button", name="Sign out").click()
        expect(page.get_by_role("heading", name="Photograph your meal.")).to_be_visible()  # landing page
        shot(page, "landing-desktop")
        page.get_by_role("button", name="Try the demo").click()
        expect(page.get_by_role("heading", name="What’s on your plate?")).to_be_visible()
        expect(page.get_by_role("note")).to_contain_text("resets automatically")
        if (TESTSET / "palak-paneer/palak-paneer_2.jpg").exists():
            page.get_by_test_id("file-input").set_input_files(str(photo("palak-paneer/palak-paneer_2.jpg", "pizza.jpg")))
            expect(page.get_by_test_id("picked-food")).to_have_text("Palak Paneer", timeout=30000)
            shot(page, "snap-desktop")
            page.get_by_role("link", name="Diary").first.click()
            page.get_by_role("link", name="Snap").first.click()
        # a Commons butter-chicken photo the model is unsure about (confidence ~0.2, below the threshold)
        if (TESTSET / "butter-chicken/butter-chicken_2.jpg").exists():  # fetched by `python -m ml.fetch_testset`
            page.get_by_test_id("file-input").set_input_files(str(photo("butter-chicken/butter-chicken_2.jpg", "pizza.jpg")))
            expect(page.get_by_role("group", name="Top matches")).to_be_visible(timeout=30000)
            expect(page.get_by_test_id("result-state")).to_be_visible()
            shot(page, "snap-uncertain-desktop")
        page.get_by_role("link", name="Diary").first.click()
        page.get_by_role("button", name="Previous day").click()
        expect(page.get_by_test_id("meal-row").first).to_be_visible()
        shot(page, "diary-desktop")
        page.get_by_role("link", name="Trends").first.click()
        page.get_by_role("button", name="30 days").click()
        expect(page.get_by_test_id("avg-kcal")).to_be_visible()
        shot(page, "trends-desktop")
        assert not errors, errors
        ctx.close()

        # 7b. a guest can try one photo without an account, and the public pages fit a phone
        g = browser.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=2, is_mobile=True, has_touch=True)
        gp = g.new_page()
        for path in ("/privacy", "/login", "/register", "/model", "/"):
            gp.goto(BASE + path)
            gp.wait_for_load_state("networkidle")
            fits(gp, path)
            accessible(gp, path)
        shot(gp, "landing-mobile")
        gp.get_by_test_id("guest-input").set_input_files(str(FIXTURES / "dosa.jpg"))
        expect(gp.locator(".guest-list li")).to_have_count(5, timeout=30000)
        g.close()

        # 7c. tablet, upright and sideways
        for w, hgt in ((768, 1024), (1024, 768)):
            t = browser.new_context(viewport={"width": w, "height": hgt}, has_touch=True)
            tp = t.new_page()
            login(tp, "demo@nutrisnap.app", "demo1234")
            for path in ("/diary", "/trends", "/profile", "/model", "/"):
                tp.goto(BASE + path)
                tp.wait_for_load_state("networkidle")
                fits(tp, f"{path} at {w}px")
            t.close()

        # 8. mobile (375 px): snap result, diary, trends
        m = browser.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = m.new_page()
        login(mp, "demo@nutrisnap.app", "demo1234")
        for path in ("/profile", "/model", "/diary", "/trends", "/"):
            mp.goto(BASE + path)
            mp.wait_for_load_state("networkidle")
            fits(mp, path)
            accessible(mp, path)
        mp.get_by_test_id("file-input").set_input_files(str(photo("pani-puri/pani-puri_6.jpg", "pizza.jpg")))
        expect(mp.get_by_role("group", name="Top matches")).to_be_visible(timeout=30000)
        expect(mp.get_by_test_id("portion-kcal")).to_be_visible()
        mp.evaluate("window.scrollTo(0, 170)")
        shot(mp, "snap-mobile")
        fits(mp, "result")
        accessible(mp, "result")
        mp.get_by_test_id("save-meal").click()
        expect(mp.get_by_test_id("saved")).to_be_visible()
        fits(mp, "saved")
        mp.get_by_role("navigation", name="Main").get_by_role("link", name="Diary").click()
        mp.get_by_role("button", name="Previous day").click()
        expect(mp.get_by_test_id("meal-row").first).to_be_visible()
        shot(mp, "diary-mobile")
        mp.get_by_role("navigation", name="Main").get_by_role("link", name="Trends").click()
        expect(mp.get_by_test_id("avg-kcal")).to_be_visible()
        shot(mp, "trends-mobile")
        fits(mp, "trends")
        m.close()
        browser.close()
