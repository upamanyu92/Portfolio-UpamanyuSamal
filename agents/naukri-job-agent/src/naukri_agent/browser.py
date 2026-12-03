"""Playwright driver for Naukri.

Design choices:
  * Persistent, HEADED browser profile (state/chrome-profile): you log in once by hand; cookies persist.
    Headless and fresh profiles get blocked far more often by Naukri's bot protection.
  * Uses real Chrome when installed (channel="chrome"), else bundled Chromium.
  * Human-ish random pauses; we stop immediately on a block page instead of retrying.
  * Never answers screening questions: if the chatbot/questionnaire appears we return needs_manual.
"""
from __future__ import annotations

import asyncio
import os
import random
import re
from pathlib import Path
from typing import Any

from playwright.async_api import BrowserContext, Page, async_playwright

from . import selectors as S


class Blocked(Exception):
    """Naukri served an access-denied page. Stop; hammering makes it worse."""


class LoginRequired(Exception):
    pass


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


async def pause(lo: float = 2.0, hi: float = 5.5) -> None:
    await asyncio.sleep(random.uniform(lo, hi))


_EXTRACT_JS = """
([sel, t, c, l, s, e]) => [...document.querySelectorAll(sel)].map(el => {
  const q = (x) => el.querySelector(x);
  const a = q(t);
  return {
    job_id: el.getAttribute('data-job-id') || (a && a.href.match(/-(\\d{8,})/)?.[1]) || '',
    title: a ? a.textContent.trim() : '',
    url: a ? a.href : '',
    company: (q(c) || {}).textContent?.trim() || '',
    location: (q(l) || {}).textContent?.trim() || '',
    salary: (q(s) || {}).textContent?.trim() || '',
    experience: (q(e) || {}).textContent?.trim() || '',
  };
}).filter(j => j.job_id && j.url)
"""


class Naukri:
    def __init__(self, profile_dir: Path):
        self.profile_dir = profile_dir

    async def __aenter__(self) -> "Naukri":
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._pw = await async_playwright().start()
        kw: dict[str, Any] = dict(
            user_data_dir=str(self.profile_dir),
            headless=False,
            viewport={"width": 1366, "height": 850},
            args=["--disable-blink-features=AutomationControlled"],
        )
        channel = os.environ.get("NAUKRI_BROWSER_CHANNEL", "chrome")
        try:
            self.ctx: BrowserContext = await self._pw.chromium.launch_persistent_context(channel=channel, **kw)
        except Exception:
            self.ctx = await self._pw.chromium.launch_persistent_context(**kw)
        self.page: Page = self.ctx.pages[0] if self.ctx.pages else await self.ctx.new_page()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.ctx.close()
        await self._pw.stop()

    # navigation / auth ------------------------------------------------------
    async def _go(self, url: str) -> None:
        resp = await self.page.goto(url, wait_until="domcontentloaded", timeout=45000)
        await pause(1.5, 3.5)
        title = (await self.page.title()) or ""
        if (resp and resp.status in (403, 406)) or "access denied" in title.lower():
            raise Blocked(f"blocked at {url} (status {resp.status if resp else '?'})")

    async def logged_in(self) -> bool:
        cookies = await self.ctx.cookies("https://www.naukri.com")
        return any(c["name"] == S.AUTH_COOKIE for c in cookies)

    async def login_interactive(self, timeout_s: int = 300) -> bool:
        """Open the login page; YOU sign in (Google SSO/email/OTP) in the visible window."""
        await self._go(S.LOGIN_URL)
        for _ in range(timeout_s // 2):
            if await self.logged_in():
                return True
            await asyncio.sleep(2)
        return False

    async def ensure_login(self) -> None:
        await self._go(S.HOME_URL)
        if not await self.logged_in():
            raise LoginRequired("Not logged in to Naukri. Run `naukri-agent login`.")

    # search / detail --------------------------------------------------------
    async def search(self, keyword: str, location: str, pages: int = 1) -> list[dict]:
        out: list[dict] = []
        for p in range(1, pages + 1):
            url = f"https://www.naukri.com/{slug(keyword)}-jobs-in-{slug(location)}" + (f"-{p}" if p > 1 else "")
            await self._go(url)
            try:
                await self.page.wait_for_selector(S.CARD, timeout=15000)
            except Exception:
                break
            out += await self.page.evaluate(
                _EXTRACT_JS,
                [S.CARD, S.CARD_TITLE, S.CARD_COMPANY, S.CARD_LOCATION, S.CARD_SALARY, S.CARD_EXPERIENCE],
            )
            await pause()
        return out

    async def job_detail(self, url: str) -> str:
        await self._go(url)
        for sel in S.DESCRIPTION:
            loc = self.page.locator(sel).first
            if await loc.count():
                return (await loc.inner_text())[:6000]
        return (await self.page.inner_text("body"))[:4000]

    # apply -------------------------------------------------------------------
    async def apply(self, url: str) -> str:
        """Returns: applied | already_applied | external | needs_manual | error"""
        await self._go(url)
        if await self.page.locator(S.ALREADY_APPLIED).count():
            return "already_applied"
        btn = self.page.locator(S.APPLY_BTN).first
        if not await btn.count():
            return "external" if await self.page.locator(S.EXTERNAL_BTN).count() else "error"
        await btn.click()
        await asyncio.sleep(3)
        if await self.page.locator(S.CHATBOT).count():
            return "needs_manual"  # screening questions: a human answers these (tab stays open)
        body = await self.page.inner_text("body")
        if re.search(S.SUCCESS_TEXT, body, re.I) or await self.page.locator(S.ALREADY_APPLIED).count():
            return "applied"
        return "needs_manual"  # click happened but success unconfirmed: verify by hand

    # diagnostics -------------------------------------------------------------
    async def probe(self, keyword: str, location: str, out_dir: Path) -> dict:
        out_dir.mkdir(parents=True, exist_ok=True)
        await self._go(f"https://www.naukri.com/{slug(keyword)}-jobs-in-{slug(location)}")
        await asyncio.sleep(4)
        counts = {}
        for name in ("CARD", "CARD_TITLE", "CARD_COMPANY", "CARD_LOCATION", "CARD_SALARY", "CARD_EXPERIENCE"):
            counts[name] = await self.page.locator(getattr(S, name)).count()
        await self.page.screenshot(path=str(out_dir / "search.png"), full_page=False)
        (out_dir / "search.html").write_text(await self.page.content())
        jobs = await self.page.evaluate(
            _EXTRACT_JS,
            [S.CARD, S.CARD_TITLE, S.CARD_COMPANY, S.CARD_LOCATION, S.CARD_SALARY, S.CARD_EXPERIENCE],
        )
        return {"selector_match_counts": counts, "extracted": len(jobs), "sample": jobs[:2]}
