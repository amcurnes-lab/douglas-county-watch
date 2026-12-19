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
            # Open the visible public setup flow using the rendered button text.
            try:
                create_feed = page.locator("button").filter(has_text="Create New Feed").first
                if await create_feed.count() == 0:
                    create_feed = page.get_by_text("Create New Feed", exact=True).first
                report["agencyFinder"] = {"buttonFound": bool(await create_feed.count())}
                if await create_feed.count():
                    await create_feed.click(timeout=10000, force=False)
                    await page.wait_for_timeout(5000)
                    report["agencyFinder"].update({
                        "opened": True,
                        "url": page.url,
                        "bodyText": (await page.locator("body").inner_text())[:16000],
                        "inputs": await page.locator("input, select, textarea").evaluate_all(
                            "(els) => els.slice(0,100).map(e => ({tag:e.tagName, type:e.getAttribute('type'), placeholder:e.getAttribute('placeholder'), aria:e.getAttribute('aria-label'), name:e.getAttribute('name')}))"
                        ),
                        "buttons": await page.locator("button, [role=button]").evaluate_all(
                            "(els) => els.slice(0,100).map(e => ({text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,200), aria:e.getAttribute('aria-label')}))"
                        ),
                        "links": await page.locator("a").evaluate_all(
                            "(els) => els.slice(0,100).map(e => ({text:(e.innerText||'').trim().slice(0,150), href:e.href}))"
                        )
                    })
                else:
                    report["agencyFinder"]["opened"] = False
                    report["agencyFinder"]["reason"] = "Create New Feed button not found in rendered page"
            except Exception as exc:
                report["agencyFinder"] = {"opened": False, "error": str(exc)[:1000],
                    "bodyText": (await page.locator("body").inner_text())[:8000]}
            # Follow the visible Find Agencies flow and inspect its public search UI.
            if report.get("agencyFinder", {}).get("opened"):
                try:
                    find_btn = page.get_by_role("button", name="Find Agencies")
                    await find_btn.click(timeout=8000)
                    await page.wait_for_timeout(2500)
                    report["agencyFinder"]["findAgencies"] = {
                        "bodyText": (await page.locator("body").inner_text())[:16000],
                        "inputs": await page.locator("input, select, textarea").evaluate_all(
                            "(els) => els.slice(0,100).map(e => ({tag:e.tagName, type:e.getAttribute('type'), placeholder:e.getAttribute('placeholder'), aria:e.getAttribute('aria-label'), name:e.getAttribute('name'), value:e.value||'', options:e.tagName==='SELECT'?Array.from(e.options).map(o=>({text:o.text,value:o.value})):[]}))"
                        ),
                        "buttons": await page.locator("button, [role=button]").evaluate_all(
                            "(els) => els.slice(0,100).map(e => ({text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,200), aria:e.getAttribute('aria-label')}))"
                        )
                    }
                    search_box = page.get_by_placeholder("Search agency, city or zip code")
                    searches = {}
                    for term in ["Consolidated Fire 1", "Eudora Fire EMS", "Lawrence-Douglas Co."]:
                        await search_box.fill(term)
                        await page.wait_for_timeout(1800)
                        await search_box.press("Enter")
                        await page.wait_for_timeout(2500)
                        searches[term] = {
                            "searchValue": await search_box.input_value(),
                            "dialogs": await page.locator('[role=dialog], .modal, [class*=modal]').evaluate_all(
                                "(els) => els.filter(e => e.getBoundingClientRect().width>0).map(e => (e.innerText||'').trim().slice(0,5000))"
                            ),
                            "bodyText": (await page.locator("body").inner_text())[-9000:],
                            "visibleTextMatches": await page.get_by_text(term, exact=False).all_text_contents(),
                            "checkboxes": await page.locator("input[type=checkbox]").evaluate_all(
                                "(els) => els.map(e => ({checked:e.checked, label:(e.closest('label')?.innerText || e.parentElement?.innerText || '').trim().slice(0,300)}))"
                            )
                        }
                    report["agencyFinder"]["agencySearches"] = searches
                except Exception as exc:
                    report["agencyFinder"]["findAgencies"] = {"error": str(exc)[:1000]}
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
