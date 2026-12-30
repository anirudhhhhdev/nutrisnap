"""Record the screen recording on the landing page and in the README: photo -> dish -> portion -> logged.

    E2E_SCRIPT=e2e/record_demo.py e2e/run_e2e.sh

Everything shown is the real app with a real photo (Wikimedia Commons, see DEMO_PHOTO in the test-set manifest).
Needs ffmpeg and `python -m ml.fetch_testset`.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get("E2E_BASE_URL", "http://127.0.0.1:5176")
DEMO_PHOTO = ROOT / "backend/ml/testset/images" / os.environ.get("DEMO_PHOTO", "poha/poha_6.jpg")
DISH = os.environ.get("DEMO_DISH", "Poha")
OUT = ROOT / "frontend/public/demo.gif"


def main() -> None:
    frames: list[tuple[Path, float]] = []
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("E2E_CHROMIUM") or None)
        page = browser.new_context(viewport={"width": 360, "height": 640}, device_scale_factor=2,
                                   reduced_motion="reduce").new_page()

        def frame(seconds: float) -> None:
            f = Path(tmp) / f"{len(frames):03}.png"
            page.screenshot(path=str(f))
            frames.append((f, seconds))

        def tap(target, after: float = 0.5) -> None:
            """Show where the tap lands, then tap."""
            target.evaluate("e => e.scrollIntoView({block: 'center'})")
            page.wait_for_timeout(150)
            b = target.bounding_box()
            page.evaluate("""([x, y]) => { const d = document.createElement('div'); d.id = 'tap';
                d.style.cssText = `position:fixed;left:${x - 17}px;top:${y - 17}px;width:34px;height:34px;border-radius:50%;
                background:rgba(30,26,20,.35);border:2px solid #fff;z-index:9999;pointer-events:none`;
                document.body.append(d); }""", [b["x"] + b["width"] / 2, b["y"] + b["height"] / 2])
            frame(0.5)
            page.evaluate("document.getElementById('tap').remove()")
            target.click()
            page.wait_for_timeout(350)
            frame(after)

        r = page.request.post(f"{BASE}/api/auth/register", data={
            "name": "Rohan Mehta", "email": f"demo_{uuid.uuid4().hex[:8]}@example.com", "password": uuid.uuid4().hex})
        token = r.json()["token"]
        year = datetime.now(UTC).year
        r = page.request.put(f"{BASE}/api/profile", headers={"Authorization": f"Bearer {token}"}, data={
            "sex": "male", "age": 21, "height_cm": 172, "weight_kg": 66, "activity": "light", "goal": "maintain"})
        assert r.ok, (year, r.text())
        page.goto(f"{BASE}/login")
        page.evaluate("t => localStorage.setItem('nutrisnap.token', t)", token)
        page.goto(BASE)
        expect(page.get_by_role("heading", name="What’s on your plate?")).to_be_visible()
        page.wait_for_timeout(400)
        frame(1.2)

        page.get_by_test_id("file-input").set_input_files(str(DEMO_PHOTO))
        expect(page.get_by_test_id("picked-food")).to_have_text(DISH, timeout=30000)
        page.wait_for_timeout(500)
        page.evaluate("window.scrollTo(0, 0)")
        frame(1.6)
        page.get_by_test_id("picked-food").evaluate("e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 90)")
        page.wait_for_timeout(200)
        frame(2.0)
        tap(page.get_by_role("group", name="Small, medium or large").get_by_role("button", name="Large"), 1.6)
        tap(page.get_by_test_id("save-meal"), 1.6)
        expect(page.get_by_test_id("saved")).to_be_visible()
        tap(page.get_by_role("link", name="View diary"), 0.3)
        expect(page.get_by_test_id("meal-row")).to_be_visible()
        expect(page.locator(".toast")).to_have_count(0, timeout=8000)
        page.wait_for_timeout(500)
        frame(1.4)
        page.get_by_test_id("meal-row").evaluate("e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 300)")
        page.wait_for_timeout(200)
        frame(2.4)
        browser.close()

        listing = Path(tmp) / "list.txt"
        listing.write_text("".join(f"file '{f}'\nduration {d}\n" for f, d in frames) + f"file '{frames[-1][0]}'\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-vf",
                        "fps=10,scale=540:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];"
                        "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", str(OUT)], check=True)
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.2f} MB, {sum(d for _, d in frames):.0f} s")


if __name__ == "__main__":
    main()
