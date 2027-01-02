"""Test a production web build with synthetic data. All HTTP traffic is intercepted."""
import json
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1] / "aiops-frontend"
DIST = ROOT / "dist"
fixture = json.loads(subprocess.check_output([
    "node", "--input-type=module", "-e",
    "import {example} from './src/investigate/model.js';console.log(JSON.stringify(example))"
], cwd=ROOT))
key = "00000000-0000-4000-8000-000000000001"
fixture["incident"].update(id=key, simulated=False)
fixture["team"] = dict(phase="investigating", owner=None, version=0, members=[], events=[])
cases = [dict(incident_id=key, root_cause_service="payment-service", root_cause_type="db_connection_exhaustion")]
base = "https://aiops-investigation.onrender.com"
errors, writes = [], []
state = dict(error=True, role="viewer")


def serve(route):
    req = route.request
    path = urlsplit(req.url).path
    if not req.url.startswith(base + "/"):
        return route.abort()
    if req.method != "GET" and path != "/api/v1/copilot/ask":
        writes.append(path)
        return route.abort()
    if path == "/api/v1/auth/session":
        if state["error"]:
            return route.fulfill(status=503, json={})
        return route.fulfill(json=dict(enabled=True, mode="sso", user=dict(username="unit",role=state["role"])))
    if path == "/ready":
        return route.fulfill(json=dict(ready=True))
    if path == "/api/v1/incidents":
        return route.fulfill(json=cases)
    if path == "/api/v1/investigations/"+key:
        return route.fulfill(json=fixture)
    if path == "/api/v1/copilot/status":
        return route.fulfill(json=dict(configured=True, provider="semantic"))
    if path == "/api/v1/copilot/ask":
        obs = fixture["incident"]["anomalies"][1]
        return route.fulfill(json=dict(incident=key,answer="Order latency rose [2].",citations=[2],
            claims=[dict(text="Order latency rose",source=2)],sources=[
                dict(id=2,title="Alert timeline",text="Order latency",signals=[
                    dict(id=obs["id"],at=obs["detected_at"]+"Z")])]))
    file = (DIST / ("index.html" if path=="/demo" else path.lstrip("/"))).resolve()
    if file.is_relative_to(DIST) and file.is_file():
        return route.fulfill(path=file)
    return route.abort()


with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport=dict(width=375,height=780),reduced_motion="reduce",service_workers="block")
    page.set_default_timeout(5000)
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.route("**/*",serve)
    page.goto(base+"/demo#investigate")
    expect(page.get_by_text("Connection interrupted")).to_be_visible()
    expect(page.get_by_text("Open training data",exact=False)).to_be_visible()
    state["error"]=False
    page.get_by_text("Workspace unavailable",exact=False).click()
    expect(page.locator("[data-observation]")).to_have_count(3)
    for width in [320,375,640]:
        page.set_viewport_size(dict(width=width,height=740))
        page.keyboard.press("Control+k")
        field=page.get_by_label("Search incident library")
        expect(field).to_be_focused()
        expect(page.get_by_text("Write handoff")).to_have_count(0)
        field.fill("payment")
        page.get_by_text("Save search in this tab").click()
        page.keyboard.press("Escape")
        page.keyboard.press("Control+k")
        page.get_by_role("button",name="payment",exact=True).click()
        expect(field).to_have_value("payment")
        page.get_by_label("Forget search payment").click()
        field.focus()
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        expect(page.locator("dialog[open]")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),width
    page.keyboard.press("Control+k")
    page.get_by_label("Search incident library").fill("Copilot")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    page.get_by_label("Ask about incident").fill("Which signal followed?")
    page.get_by_label("Ask about incident").press("Enter")
    page.locator(".co-claim summary").click()
    page.locator(".co-observations button").click()
    target=page.locator('[data-observation="1"]')
    expect(target).to_be_focused()
    expect(target).to_have_attribute("aria-pressed","true")
    state.update(role="operator")
    page.reload()
    expect(page.locator("[data-observation]")).to_have_count(3)
    page.keyboard.press("Control+k")
    page.get_by_text("Write handoff").click()
    expect(page.get_by_label("Handoff note")).to_be_focused()
    assert not writes and not errors,(writes,errors)
    browser.close()
    print("Verified retry, training link, viewer and operator shortcuts, saved views, reflow and timeline focus")
