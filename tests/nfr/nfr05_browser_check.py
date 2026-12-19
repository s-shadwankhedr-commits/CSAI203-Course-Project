"""NFR-05 browser/layout check (automated part).

SRS test method: run the core workflows on supported browsers at 375 px and 1280 px.
Pass: workflows finish without blocking layout/functional errors and with no horizontal scrolling.

This script drives a REAL browser with Playwright through the core workflow
(register, login, budget, expense + alert, group, shared bill, settlement, history,
CSV export, analytics, logout) at both widths and checks, on every page:
  * the page does not scroll horizontally,
  * no JavaScript/page errors and no failed network requests.

It tests only the browsers Playwright has installed on the machine running it
(`--browsers chromium firefox webkit`). Safari/Edge on real devices must still be tried by hand.

Usage:  python tests/nfr/nfr05_browser_check.py [--browsers chromium] [--server-python /path/python]
Needs:  pip install playwright && playwright install chromium  (plus requirements-dev.txt for the server)
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SHOTS = os.path.join(os.path.dirname(__file__), "screenshots")
VIEWPORTS = {"mobile-375": {"width": 375, "height": 812}, "desktop-1280": {"width": 1280, "height": 800}}
PASSWORD = "password123"


class Run:
    def __init__(self, page, base, label, browser_name):
        self.page, self.base, self.label, self.browser_name = page, base, label, browser_name
        self.checks, self.errors = [], []
        page.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        page.on("console", lambda m: self.errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("requestfailed", lambda r: self.errors.append(f"requestfailed: {r.url}"))

    def check(self, name, ok, detail=""):
        self.checks.append({"check": name, "passed": bool(ok), "detail": detail})

    def open(self, path):
        self.page.goto(self.base + path)
        self.page.wait_for_load_state("load")

    def no_horizontal_scroll(self, name):
        overflow = self.page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        detail = f"overflow={overflow}px"
        if overflow > 0:  # name the elements that stick out, to make the failure easy to fix
            wide = self.page.evaluate("""() => [...document.querySelectorAll('body *')]
                .filter(e => e.getBoundingClientRect().right > window.innerWidth + 1).slice(0, 6)
                .map(e => e.tagName.toLowerCase() + '.' + e.className + ' right=' + Math.round(e.getBoundingClientRect().right))""")
            detail += " wide elements: " + "; ".join(wide)
        self.check(f"no horizontal scroll: {name}", overflow <= 0, detail)

    def shot(self, name):
        os.makedirs(SHOTS, exist_ok=True)
        self.page.screenshot(path=os.path.join(SHOTS, f"{self.browser_name}_{self.label}_{name}.png"), full_page=True)

    def click_submit(self, form_selector):
        self.page.click(f"{form_selector} button[type=submit]")
        self.page.wait_for_load_state("load")

    def text(self):
        return self.page.inner_text("body")


def workflow(run, tag):
    page = run.page
    alice, bob = f"alice_{tag}@example.com", f"bob_{tag}@example.com"
    today = date.today()

    # Bob registers first so Alice can add him to a group later
    run.open("/auth/register")
    run.no_horizontal_scroll("register")
    page.fill("input[name=full_name]", "Bob Tester"); page.fill("input[name=email]", bob)
    page.fill("input[name=password]", PASSWORD); run.click_submit("form")
    run.check("register redirects to login", "/auth/login" in page.url)

    # Alice: register + login
    run.open("/auth/register")
    page.fill("input[name=full_name]", "Alice Tester"); page.fill("input[name=email]", alice)
    page.fill("input[name=password]", PASSWORD); run.click_submit("form")
    page.fill("input[name=email]", alice); page.fill("input[name=password]", PASSWORD)
    run.no_horizontal_scroll("login"); run.shot("login"); run.click_submit("form")
    run.check("login lands on dashboard", "/analytics" in page.url, page.url)
    run.no_horizontal_scroll("dashboard (empty)")

    # Budget, then an expense that crosses 80%
    run.open("/budgets/")
    page.select_option("#budget-form select[name=category_id]", label="Food")
    page.fill("#budget-form input[name=budget_amount]", "100")
    page.fill("#budget-form input[name=month]", str(today.month)); page.fill("#budget-form input[name=year]", str(today.year))
    run.click_submit("#budget-form")
    run.check("budget saved", "Budget saved successfully" in run.text())

    run.open("/expenses/")
    run.no_horizontal_scroll("expenses form")
    page.fill("#amount", "90"); page.fill("#description", "Groceries")
    page.select_option("#category_id", label="Food"); page.fill("#expense_date", today.isoformat())
    run.click_submit("#expense-form")
    body = run.text()
    run.check("expense added and listed", "Expense added successfully" in body and "Groceries" in body)
    run.check("80% budget warning shown", "Budget warning" in body)
    run.no_horizontal_scroll("expenses list"); run.shot("expenses")

    run.open("/budgets/"); run.no_horizontal_scroll("budgets"); run.shot("budgets")

    # Group workflow
    run.open("/groups/"); run.no_horizontal_scroll("groups list")
    page.fill("#group_name", "Apartment A"); run.click_submit("form.inline-form")
    run.check("group created", "Apartment A" in run.text())
    page.fill("#member_email", bob); run.click_submit("form[action$='/members/add']")
    run.check("member added", "was added to the group" in run.text())
    form = "#shared-expense-form"
    page.fill(f"{form} input[name=description]", "Rent share"); page.fill(f"{form} input[name=amount]", "600")
    run.click_submit(form)
    run.check("shared bill saved", "Shared expense saved" in run.text())
    run.check("balances +300.00 / -300.00", "300.00" in run.text() and "-300.00" in run.text())
    run.no_horizontal_scroll("group detail"); run.shot("group_detail")
    settle = "form[action$='/settlements/add']"
    page.select_option(f"{settle} select[name=payer_id]", label="Bob Tester")
    page.select_option(f"{settle} select[name=receiver_id]", label="Alice Tester")
    page.fill(f"{settle} input[name=amount]", "300"); run.click_submit(settle)
    run.check("settlement recorded", "Settlement recorded" in run.text())

    # History, CSV export, analytics
    run.open("/history/"); run.no_horizontal_scroll("history"); run.shot("history")
    href = page.get_attribute("a:has-text('Export CSV')", "href")
    response = page.request.get(run.base + href)
    run.check("CSV export downloads with header row",
              response.ok and response.text().splitlines()[0] == "Date,Category,Description,Amount", response.headers.get("content-type", ""))
    run.open("/analytics/"); run.no_horizontal_scroll("analytics")
    run.check("analytics shows category breakdown", "Food" in run.text() and "100.0%" in run.text())
    run.shot("analytics")
    run.open("/profile/"); run.no_horizontal_scroll("profile")

    page.click("button.btn-logout"); page.wait_for_load_state("load")
    run.check("logout returns to login", "/auth/login" in page.url)
    run.check("no JavaScript/page/network errors", not run.errors, "; ".join(run.errors[:3]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browsers", nargs="+", default=["chromium"])
    parser.add_argument("--server-python", default=sys.executable)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "nfr05_results.json"))
    args = parser.parse_args()

    workdir = tempfile.mkdtemp(prefix="nfr05_")
    env = dict(os.environ, DATABASE_URL=f"sqlite:///{workdir}/browser.db", SECRET_KEY="browser-test-secret")
    server = subprocess.Popen([args.server_python, "-m", "gunicorn", "-w", "2", "-b", f"127.0.0.1:{args.port}",
                               "--log-level", "warning", "app:create_app()"], cwd=ROOT, env=env)
    base = f"http://127.0.0.1:{args.port}"
    results = []
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + "/health", timeout=1); break
            except Exception:
                time.sleep(0.3)
        with sync_playwright() as pw:
            for browser_name in args.browsers:
                try:
                    browser = getattr(pw, browser_name).launch()
                except Exception as error:
                    results.append({"browser": browser_name, "viewport": "-", "status": "NOT RUN",
                                    "reason": str(error).splitlines()[0]})
                    continue
                for label, size in VIEWPORTS.items():
                    context = browser.new_context(viewport=size)
                    page = context.new_page()
                    run = Run(page, base, label, browser_name)
                    try:
                        workflow(run, f"{browser_name}{label}")
                    except Exception as error:
                        run.check("workflow completed", False, f"{type(error).__name__}: {str(error)[:200]}")
                    passed = all(c["passed"] for c in run.checks)
                    results.append({"browser": browser_name, "browser_version": browser.version, "viewport": label,
                                    "status": "PASS" if passed else "FAIL", "checks": run.checks})
                    print(f"{browser_name} {browser.version} @ {size['width']}px: {'PASS' if passed else 'FAIL'} "
                          f"({sum(c['passed'] for c in run.checks)}/{len(run.checks)} checks)")
                    for c in run.checks:
                        if not c["passed"]:
                            print("   FAILED:", c["check"], c["detail"])
                    context.close()
                browser.close()
    finally:
        server.terminate(); server.wait(timeout=10)
    with open(args.out, "w") as handle:
        json.dump(results, handle, indent=2)
    print("Saved", args.out)
    return 0 if all(r["status"] in ("PASS", "NOT RUN") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
