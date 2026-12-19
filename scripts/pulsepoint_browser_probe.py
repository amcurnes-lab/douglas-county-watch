#!/usr/bin/env python3
"""Inspect PulsePoint's public Respond for Web UI with a normal headless browser.

This only loads and observes the public interface. It does not sign in, evade
controls, call hidden APIs, decrypt responses, or collect incident data.
"""
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from playwright.async_api import async_playwright

OUT = Path("pulsepoint-browser-report.json")
SHOT = Path("pulsepoint-browser.png")
URL = "https://web.pulsepoint.org/"

async def main():
    report = {
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "url": URL,
        "status": "unknown",
        "pageTitle": None,
        "finalUrl": None,
        "bodyText": "",
        "buttons": [],
        "inputs": [],
        "links": [],
        "consoleErrors": [],
        "pageErrors": [],
        "responses": [],
        "agencyFinder": None,
    }
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1440, "height": 1000})
        page.on("console", lambda msg: report["consoleErrors"].append(msg.text[:500]) if msg.type == "error" else None)
        page.on("pageerror", lambda err: report["pageErrors"].append(str(err)[:500]))
        page.on("response", lambda res: report["responses"].append({
            "status": res.status, "url": res.url[:500]
        }) if len(report["responses"]) < 80 else None)
        try:
            response = await page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            report["httpStatus"] = response.status if response else None
            try:
                await page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                pass
            await page.wait_for_timeout(8000)
            report["pageTitle"] = await page.title()
            report["finalUrl"] = page.url
            report["bodyText"] = (await page.locator("body").inner_text(timeout=10000))[:12000]
            report["buttons"] = await page.locator("button, [role=button]").evaluate_all(
                "(els) => els.slice(0,100).map(e => ({text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,200), aria:e.getAttribute('aria-label'), title:e.getAttribute('title')}))"
            )
            report["inputs"] = await page.locator("input, select, textarea").evaluate_all(
                "(els) => els.slice(0,100).map(e => ({tag:e.tagName, type:e.getAttribute('type'), placeholder:e.getAttribute('placeholder'), aria:e.getAttribute('aria-label'), name:e.getAttribute('name')}))"
            )
            report["links"] = await page.locator("a").evaluate_all(
                "(els) => els.slice(0,100).map(e => ({text:(e.innerText||'').trim().slice(0,150), href:e.href}))"
            )
            # Open the visible public setup flow and inspect its controls.
            create_feed = page.get_by_role("button", name="Create New Feed")
            if await create_feed.count() and await create_feed.is_visible():
                try:
                    await create_feed.click(timeout=5000)
                    await page.wait_for_timeout(3000)
                    report["agencyFinder"] = {
                        "opened": True,
                        "bodyText": (await page.locator("body").inner_text())[:12000],
                        "inputs": await page.locator("input, select, textarea").evaluate_all(
                            "(els) => els.slice(0,100).map(e => ({tag:e.tagName, type:e.getAttribute('type'), placeholder:e.getAttribute('placeholder'), aria:e.getAttribute('aria-label'), name:e.getAttribute('name')}))"
                        ),
                        "buttons": await page.locator("button, [role=button]").evaluate_all(
                            "(els) => els.slice(0,100).map(e => ({text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,200), aria:e.getAttribute('aria-label')}))"
                        ),
                        "links": await page.locator("a").evaluate_all(
                            "(els) => els.slice(0,100).map(e => ({text:(e.innerText||'').trim().slice(0,150), href:e.href}))"
                        )
                    }
                except Exception as exc:
                    report["agencyFinder"] = {"opened": False, "error": str(exc)[:500]}
            await page.screenshot(path=str(SHOT), full_page=True)
            report["status"] = "loaded" if report["bodyText"].strip() else "blank"
        except Exception as exc:
            report["status"] = "navigation_error"
            report["error"] = f"{type(exc).__name__}: {exc}"
            try:
                await page.screenshot(path=str(SHOT), full_page=True)
            except Exception:
                pass
        finally:
            await browser.close()
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    asyncio.run(main())

# Browser inspection is intentionally read-only and does not collect protected data.
