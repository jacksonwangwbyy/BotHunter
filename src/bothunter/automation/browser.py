from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from bothunter.config import BrowserConfig

if TYPE_CHECKING:
    import logging


class BrowserAutomationError(RuntimeError):
    """Raised when the browser automation layer cannot continue."""


@dataclass(frozen=True)
class BrowserPlan:
    mode: str
    engine: str
    profile_path: Path | None
    remote_debugging_url: str | None
    headless: bool

    def describe(self) -> str:
        if self.mode == "remote-debugging":
            return (
                f"Connect to existing {self.engine} instance via "
                f"{self.remote_debugging_url or 'missing remote_debugging_url'}."
            )
        if self.mode == "default-profile":
            return (
                f"Attempt to reuse the default {self.engine} profile. "
                "This mode is intentionally not implemented in phase 1."
            )
        return f"Launch dedicated {self.engine} profile at {self.profile_path}."


def build_browser_plan(project_root: Path, config: BrowserConfig) -> BrowserPlan:
    profile_path = None
    if config.profile_mode in {"dedicated", "default-profile"}:
        profile_path = (project_root / config.user_data_dir).resolve()

    return BrowserPlan(
        mode=config.profile_mode,
        engine=config.engine,
        profile_path=profile_path,
        remote_debugging_url=config.remote_debugging_url,
        headless=config.headless,
    )


@dataclass(frozen=True)
class LoginSettings:
    start_url: str
    expected_host: str
    authenticated_path_hint: str
    timeout_seconds: int
    poll_interval_seconds: int
    hold_open_on_success: bool = False
    manual_confirmation: bool = True


@dataclass(frozen=True)
class LoginResult:
    success: bool
    current_url: str
    detected_by: str
    mode: str
    profile_path: Path | None


def select_existing_page(pages, *, expected_host: str | None = None):
    for page in pages:
        url = getattr(page, "url", "") or ""
        if expected_host and expected_host in url:
            return page
    return pages[0] if pages else None


def run_login_flow(
    *,
    plan: BrowserPlan,
    settings: LoginSettings,
    logger: "logging.Logger",
    slow_mo_ms: int = 0,
) -> LoginResult:
    if plan.mode == "default-profile":
        raise BrowserAutomationError(
            "default-profile mode is intentionally disabled in phase 1. "
            "Use dedicated or remote-debugging mode instead."
        )

    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise BrowserAutomationError(
            "Playwright is not installed. Run 'pip install -e .[dev]' first."
        ) from exc

    logger.info("Starting login flow with mode=%s engine=%s", plan.mode, plan.engine)
    logger.info("Navigating to: %s", settings.start_url)

    try:
        with sync_playwright() as playwright:
            if plan.mode == "remote-debugging":
                return _run_remote_debugging_login(
                    playwright=playwright,
                    plan=plan,
                    settings=settings,
                    logger=logger,
                )
            return _run_persistent_profile_login(
                playwright=playwright,
                plan=plan,
                settings=settings,
                logger=logger,
                slow_mo_ms=slow_mo_ms,
            )
    except PlaywrightError as exc:
        raise BrowserAutomationError(f"Playwright failed to start the login flow: {exc}") from exc


def _run_persistent_profile_login(
    *,
    playwright,
    plan: BrowserPlan,
    settings: LoginSettings,
    logger: "logging.Logger",
    slow_mo_ms: int,
) -> LoginResult:
    if plan.profile_path is None:
        raise BrowserAutomationError("Dedicated mode requires a resolved profile path.")

    channel = "chrome" if plan.engine == "chrome" else None
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(plan.profile_path),
        channel=channel,
        headless=plan.headless,
        slow_mo=slow_mo_ms,
    )
    try:
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(settings.start_url, wait_until="domcontentloaded")
        logger.info("Browser launched with persistent profile: %s", plan.profile_path)
        result = _complete_login_flow(
            context=context,
            page=page,
            settings=settings,
            logger=logger,
            mode=plan.mode,
            profile_path=plan.profile_path,
        )
        _hold_browser_open_if_needed(settings, logger)
        return result
    finally:
        context.close()


def _run_remote_debugging_login(
    *,
    playwright,
    plan: BrowserPlan,
    settings: LoginSettings,
    logger: "logging.Logger",
) -> LoginResult:
    if not plan.remote_debugging_url:
        raise BrowserAutomationError(
            "remote-debugging mode requires browser.remote_debugging_url in config/app.toml."
        )

    browser = playwright.chromium.connect_over_cdp(plan.remote_debugging_url)
    context = browser.contexts[0] if browser.contexts else browser.new_context()
    page = context.pages[0] if context.pages else context.new_page()
    page.goto(settings.start_url, wait_until="domcontentloaded")
    logger.info("Connected to existing Chrome via CDP: %s", plan.remote_debugging_url)
    result = _complete_login_flow(
        context=context,
        page=page,
        settings=settings,
        logger=logger,
        mode=plan.mode,
        profile_path=None,
    )
    _hold_browser_open_if_needed(settings, logger)
    return result


def _complete_login_flow(
    *,
    context,
    page,
    settings: LoginSettings,
    logger: "logging.Logger",
    mode: str,
    profile_path: Path | None,
) -> LoginResult:
    if settings.manual_confirmation:
        return _wait_for_manual_confirmation(
            context=context,
            page=page,
            settings=settings,
            logger=logger,
            mode=mode,
            profile_path=profile_path,
        )
    return _wait_for_login(
        context=context,
        page=page,
        settings=settings,
        logger=logger,
        mode=mode,
        profile_path=profile_path,
    )


def _wait_for_login(
    *,
    context,
    page,
    settings: LoginSettings,
    logger: "logging.Logger",
    mode: str,
    profile_path: Path | None,
) -> LoginResult:
    deadline = time.monotonic() + settings.timeout_seconds
    logger.info(
        "Waiting for Boss login confirmation for up to %s seconds.",
        settings.timeout_seconds,
    )

    last_seen_url = page.url
    while time.monotonic() < deadline:
        page.wait_for_timeout(settings.poll_interval_seconds * 1000)
        last_seen_url = page.url
        detection = _detect_login_state(
            context=context,
            page=page,
            expected_host=settings.expected_host,
            authenticated_path_hint=settings.authenticated_path_hint,
        )
        if detection is not None:
            logger.info("Login detected by %s at %s", detection, last_seen_url)
            return LoginResult(
                success=True,
                current_url=last_seen_url,
                detected_by=detection,
                mode=mode,
                profile_path=profile_path,
            )

    raise BrowserAutomationError(
        "Timed out waiting for a logged-in Boss page. "
        "Log in manually in the opened browser, then rerun if needed."
    )


def _wait_for_manual_confirmation(
    *,
    context,
    page,
    settings: LoginSettings,
    logger: "logging.Logger",
    mode: str,
    profile_path: Path | None,
) -> LoginResult:
    if not sys.stdin or not sys.stdin.isatty():
        logger.info("Manual confirmation is unavailable; falling back to automatic detection.")
        return _wait_for_login(
            context=context,
            page=page,
            settings=settings,
            logger=logger,
            mode=mode,
            profile_path=profile_path,
        )

    print("请在浏览器里完成登录，并尽量停留在 Boss 职位列表页。完成后回到终端按 Enter。")
    logger.info("Waiting for manual terminal confirmation to finish login flow.")
    try:
        input()
    except EOFError as exc:
        raise BrowserAutomationError("Manual confirmation was unavailable in the terminal.") from exc

    current_url = page.url
    cookies = context.cookies()
    has_boss_cookie = any("zhipin.com" in cookie.get("domain", "") for cookie in cookies)
    if not has_boss_cookie:
        raise BrowserAutomationError(
            "No Boss session cookie was detected after manual confirmation. "
            "Please verify that you actually completed login."
        )

    detected_by = "manual+url" if settings.authenticated_path_hint in current_url else "manual+cookie"
    logger.info("Manual confirmation accepted at %s", current_url)
    return LoginResult(
        success=True,
        current_url=current_url,
        detected_by=detected_by,
        mode=mode,
        profile_path=profile_path,
    )


def _detect_login_state(
    *,
    context,
    page,
    expected_host: str,
    authenticated_path_hint: str,
) -> str | None:
    current_url = page.url
    is_intermediate_page = any(
        marker in current_url
        for marker in (
            "/web/user/",
            "from=passport-zp",
            "fromUrl=",
            "_security_check",
        )
    )

    if (
        expected_host in current_url
        and authenticated_path_hint in current_url
        and not is_intermediate_page
    ):
        return "url"

    cookies = context.cookies()
    has_boss_cookie = any("zhipin.com" in cookie.get("domain", "") for cookie in cookies)
    if (
        has_boss_cookie
        and expected_host in current_url
        and authenticated_path_hint in current_url
        and not is_intermediate_page
    ):
        return "cookie+url"

    return None


def _hold_browser_open_if_needed(settings: LoginSettings, logger: "logging.Logger") -> None:
    if not settings.hold_open_on_success:
        return
    if not sys.stdin or not sys.stdin.isatty():
        return

    logger.info("Login appears successful. Waiting for terminal confirmation before closing browser.")
    print("已检测到疑似登录成功。确认页面状态没问题后，回到终端按 Enter 保存并关闭浏览器。")
    try:
        input()
    except EOFError:
        logger.warning("Terminal confirmation was unavailable; closing browser immediately.")
