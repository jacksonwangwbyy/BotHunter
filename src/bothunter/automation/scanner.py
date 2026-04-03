from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from bothunter.automation.browser import BrowserAutomationError, BrowserPlan, select_existing_page
from bothunter.automation.collector import JobCandidate, collect_job_candidates
from bothunter.config import FilterConfig
from bothunter.matcher import evaluate_job
from bothunter.runtime.storage import create_run, finish_run, record_job_action, upsert_job


@dataclass(frozen=True)
class ScanResult:
    total_collected: int
    total_matched: int
    total_skipped: int
    matched_jobs: list[JobCandidate]


def run_scan(
    *,
    plan: BrowserPlan,
    start_url: str,
    filters: FilterConfig,
    database_file,
    logger,
    expected_host: str | None = None,
    authenticated_path_hint: str | None = None,
    use_current_page: bool = False,
    slow_mo_ms: int = 0,
) -> ScanResult:
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise BrowserAutomationError(
            "Playwright is not installed. Run 'pip install -e .[dev]' first."
        ) from exc

    run_id = create_run(database_file, mode="scan")
    logger.info("Starting scan run %s on %s", run_id, start_url)

    try:
        with sync_playwright() as playwright:
            if plan.mode == "default-profile":
                raise BrowserAutomationError(
                    "default-profile mode is intentionally disabled in phase 1."
                )

            if plan.mode == "remote-debugging":
                browser = playwright.chromium.connect_over_cdp(plan.remote_debugging_url or "")
                context = browser.contexts[0] if browser.contexts else browser.new_context()
                page = (
                    select_existing_page(context.pages, expected_host=expected_host)
                    if use_current_page
                    else None
                )
                page = page or context.new_page()
                close_page_only = True
            else:
                if plan.profile_path is None:
                    raise BrowserAutomationError("Dedicated mode requires a resolved profile path.")
                channel = "chrome" if plan.engine == "chrome" else None
                context = playwright.chromium.launch_persistent_context(
                    user_data_dir=str(plan.profile_path),
                    channel=channel,
                    headless=plan.headless,
                    slow_mo=slow_mo_ms,
                )
                page = context.pages[0] if context.pages else context.new_page()
                close_page_only = False

            try:
                should_navigate = not (use_current_page and page.url)
                if should_navigate:
                    page.goto(start_url, wait_until="domcontentloaded")
                page.wait_for_load_state("networkidle", timeout=30000)
                current_url = page.url
                has_job_cards = _page_has_job_cards(page)
                _ensure_scan_page(
                    current_url=current_url,
                    expected_host=expected_host,
                    authenticated_path_hint=authenticated_path_hint,
                    has_job_cards=has_job_cards,
                )
                page.locator("li:has(a.job-info)").first.wait_for(timeout=15000)
                candidates = collect_job_candidates(page, limit=filters.max_actions_per_run)
            finally:
                if close_page_only:
                    page.close()
                else:
                    context.close()

        if not candidates:
            reason = f"No job cards were collected from {current_url}."
            if expected_host and expected_host not in current_url:
                reason += " The browser is not on the expected Boss host."
            if authenticated_path_hint and authenticated_path_hint not in current_url:
                reason += " The browser does not appear to be on the authenticated jobs page."
            raise BrowserAutomationError(
                reason + " Run 'bothunter login' first, then retry scan from the jobs page."
            )

        matched_jobs: list[JobCandidate] = []
        skipped = 0
        for candidate in candidates:
            job_id = upsert_job(
                database_file,
                external_job_id=candidate.external_job_id,
                title=candidate.title or "Untitled Job",
                company=candidate.company,
                city=candidate.city,
                salary=candidate.salary,
                experience=candidate.experience,
                education=candidate.education,
                job_url=candidate.job_url,
            )
            decision = evaluate_job(candidate, filters)
            if decision.matched:
                matched_jobs.append(candidate)
                record_job_action(
                    database_file,
                    job_id=job_id,
                    run_id=run_id,
                    action_type="scan",
                    status="matched",
                    reason=None,
                )
            else:
                skipped += 1
                record_job_action(
                    database_file,
                    job_id=job_id,
                    run_id=run_id,
                    action_type="scan",
                    status="skipped",
                    reason=", ".join(decision.reasons),
                )

        finish_run(
            database_file,
            run_id,
            status="completed",
            note=f"collected={len(candidates)}, matched={len(matched_jobs)}",
        )
        return ScanResult(
            total_collected=len(candidates),
            total_matched=len(matched_jobs),
            total_skipped=skipped,
            matched_jobs=matched_jobs,
        )
    except (BrowserAutomationError, PlaywrightError) as exc:
        finish_run(database_file, run_id, status="failed", note=str(exc))
        if isinstance(exc, BrowserAutomationError):
            raise
        raise BrowserAutomationError(f"Playwright failed during scan: {exc}") from exc


def _ensure_scan_page(
    *,
    current_url: str,
    expected_host: str | None,
    authenticated_path_hint: str | None,
    has_job_cards: bool,
) -> None:
    parsed = urlparse(current_url)
    if "security-check" in current_url or "_security_check" in current_url:
        raise BrowserAutomationError(
            "Boss redirected the browser to a security check page. "
            "Pause automation, complete any manual verification, then retry."
        )

    if expected_host and expected_host not in (parsed.netloc or current_url):
        raise BrowserAutomationError(
            f"Unexpected host during scan: {current_url}. "
            "Please make sure the browser is still on Boss."
        )

    if authenticated_path_hint and authenticated_path_hint not in current_url and not has_job_cards:
        raise BrowserAutomationError(
            f"The browser is not on the Boss jobs page: {current_url}. "
            "Open the jobs list page first, then rerun scan."
        )


def _page_has_job_cards(page) -> bool:
    try:
        return page.locator("li:has(a.job-info)").count() > 0
    except Exception:
        return False
