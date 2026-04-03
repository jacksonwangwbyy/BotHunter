from __future__ import annotations

from pathlib import Path

import typer

from bothunter.automation.browser import (
    BrowserAutomationError,
    LoginSettings,
    build_browser_plan,
    run_login_flow,
)
from bothunter.automation.scanner import run_scan
from bothunter.runtime.bootstrap import bootstrap

app = typer.Typer(
    add_completion=False,
    help="BotHunter command line entrypoint.",
    no_args_is_help=True,
)


def _resolve_root(project_root: Path | None) -> Path:
    return (project_root or Path(__file__).resolve().parents[2]).resolve()


@app.command()
def init(
    project_root: Path | None = typer.Option(
        None,
        "--project-root",
        help="Override the project root path.",
    ),
    verbose: bool = typer.Option(False, "--verbose", help="Enable debug logging."),
) -> None:
    """Initialize runtime directories and the local SQLite database."""

    runtime = bootstrap(_resolve_root(project_root), verbose=verbose)
    typer.echo(f"Initialized {runtime.config.app.project_name} at: {runtime.paths.root}")
    typer.echo(f"Database: {runtime.paths.database_path}")
    typer.echo(f"Log file: {runtime.paths.log_file}")
    typer.echo(f"Default browser mode: {runtime.config.app.browser.profile_mode}")


@app.command()
def doctor(
    project_root: Path | None = typer.Option(None, "--project-root"),
    verbose: bool = typer.Option(False, "--verbose", help="Enable debug logging."),
) -> None:
    """Print the current project layout and configuration summary."""

    runtime = bootstrap(_resolve_root(project_root), verbose=verbose)
    browser_plan = build_browser_plan(runtime.paths.root, runtime.config.app.browser)
    typer.echo(f"Project root: {runtime.paths.root}")
    typer.echo(f"Config dir: {runtime.paths.config_dir}")
    typer.echo(f"Runtime dir: {runtime.paths.runtime_dir}")
    typer.echo(f"Database: {runtime.paths.database_path}")
    typer.echo(f"Log file: {runtime.paths.log_file}")
    typer.echo(f"Browser plan: {browser_plan.describe()}")
    typer.echo(f"Keyword filters: {', '.join(runtime.config.filters.keywords) or '<empty>'}")
    typer.echo(f"Max actions per run: {runtime.config.filters.max_actions_per_run}")


@app.command()
def login(
    project_root: Path | None = typer.Option(None, "--project-root"),
    timeout: int | None = typer.Option(
        None,
        "--timeout",
        min=10,
        help="Seconds to wait for a successful manual login before timing out.",
    ),
    start_url: str | None = typer.Option(
        None,
        "--start-url",
        help="Override the default Boss URL opened for login.",
    ),
    verbose: bool = typer.Option(False, "--verbose", help="Enable debug logging."),
) -> None:
    """Prepare the browser session layer for a manual Boss login."""

    runtime = bootstrap(_resolve_root(project_root), verbose=verbose)
    browser_plan = build_browser_plan(runtime.paths.root, runtime.config.app.browser)
    settings = LoginSettings(
        start_url=start_url or runtime.config.app.boss.jobs_url,
        expected_host=runtime.config.app.boss.expected_host,
        authenticated_path_hint=runtime.config.app.boss.authenticated_path_hint,
        timeout_seconds=timeout or runtime.config.app.boss.login_timeout_seconds,
        poll_interval_seconds=runtime.config.app.boss.login_poll_interval_seconds,
        hold_open_on_success=True,
        manual_confirmation=True,
    )

    typer.echo(f"Browser strategy: {browser_plan.describe()}")
    typer.echo(f"Target URL: {settings.start_url}")
    typer.echo("浏览器将打开 Boss 页面，请在弹出的浏览器中手动完成登录。")
    typer.echo("登录完成后回到当前终端按 Enter，由程序保存登录态。")

    try:
        result = run_login_flow(
            plan=browser_plan,
            settings=settings,
            logger=runtime.logger,
            slow_mo_ms=runtime.config.app.browser.slow_mo_ms,
        )
    except BrowserAutomationError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from exc

    typer.secho("登录态已写入本地浏览器会话。", fg=typer.colors.GREEN)
    typer.echo(f"Detected by: {result.detected_by}")
    typer.echo(f"Current URL: {result.current_url}")
    if result.profile_path is not None:
        typer.echo(f"Profile path: {result.profile_path}")


@app.command()
def scan(
    project_root: Path | None = typer.Option(None, "--project-root"),
    limit: int | None = typer.Option(
        None,
        "--limit",
        min=1,
        help="Limit the number of job cards collected in this run.",
    ),
    current_page: bool = typer.Option(
        False,
        "--current-page",
        help="Use the currently open Boss page instead of navigating to the default jobs URL.",
    ),
    start_url: str | None = typer.Option(
        None,
        "--start-url",
        help="Override the default Boss URL opened for scanning.",
    ),
    verbose: bool = typer.Option(False, "--verbose", help="Enable debug logging."),
) -> None:
    """Collect job cards from the current Boss listing page and filter them."""

    runtime = bootstrap(_resolve_root(project_root), verbose=verbose)
    browser_plan = build_browser_plan(runtime.paths.root, runtime.config.app.browser)
    if limit is not None:
        runtime.config.filters.max_actions_per_run = limit

    target_url = start_url or runtime.config.app.boss.jobs_url
    try:
        result = run_scan(
            plan=browser_plan,
            start_url=target_url,
            filters=runtime.config.filters,
            database_file=runtime.paths.database_path,
            logger=runtime.logger,
            expected_host=runtime.config.app.boss.expected_host,
            authenticated_path_hint=runtime.config.app.boss.authenticated_path_hint,
            use_current_page=current_page,
            slow_mo_ms=runtime.config.app.browser.slow_mo_ms,
        )
    except BrowserAutomationError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from exc

    summary = (
        f"Scan completed: collected={result.total_collected}, "
        f"matched={result.total_matched}, skipped={result.total_skipped}"
    )
    typer.secho(
        summary,
        fg=typer.colors.GREEN,
    )
    for candidate in result.matched_jobs:
        title = candidate.title or "Untitled Job"
        company = candidate.company or "Unknown Company"
        meta = " | ".join(
            part for part in (candidate.city, candidate.salary, candidate.experience) if part
        )
        typer.echo(f"- {title} | {company}")
        if meta:
            typer.echo(f"  {meta}")
        typer.echo(f"  {candidate.job_url}")


@app.command(name="apply")
def apply_command(
    project_root: Path | None = typer.Option(None, "--project-root"),
    verbose: bool = typer.Option(False, "--verbose", help="Enable debug logging."),
) -> None:
    """Placeholder for automated apply / greeting execution."""

    bootstrap(_resolve_root(project_root), verbose=verbose)
    typer.echo("Apply pipeline scaffold created. Executor implementation is pending.")


@app.command()
def review(
    project_root: Path | None = typer.Option(None, "--project-root"),
    verbose: bool = typer.Option(False, "--verbose", help="Enable debug logging."),
) -> None:
    """Placeholder for manual review workflow."""

    bootstrap(_resolve_root(project_root), verbose=verbose)
    typer.echo("Review workflow scaffold created. Interactive review is pending.")
