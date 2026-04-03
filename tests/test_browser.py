from pathlib import Path

import pytest

from bothunter.automation.browser import (
    BrowserAutomationError,
    LoginSettings,
    build_browser_plan,
    run_login_flow,
)
from bothunter.config import BrowserConfig


def test_build_browser_plan_resolves_profile_path_for_dedicated_mode() -> None:
    config = BrowserConfig(
        profile_mode="dedicated",
        user_data_dir="runtime/browser/chrome-profile",
    )

    plan = build_browser_plan(Path("D:/SoftwareProjects/BotHunter"), config)

    assert plan.mode == "dedicated"
    assert plan.profile_path is not None
    assert plan.profile_path.parts[-3:] == ("runtime", "browser", "chrome-profile")


def test_run_login_flow_rejects_default_profile_mode_before_playwright_import() -> None:
    plan = build_browser_plan(
        Path("D:/SoftwareProjects/BotHunter"),
        BrowserConfig(profile_mode="default-profile"),
    )
    settings = LoginSettings(
        start_url="https://www.zhipin.com/web/geek/job",
        expected_host="www.zhipin.com",
        authenticated_path_hint="/web/geek/job",
        timeout_seconds=30,
        poll_interval_seconds=1,
    )

    with pytest.raises(BrowserAutomationError):
        run_login_flow(plan=plan, settings=settings, logger=_FakeLogger())


class _FakeLogger:
    def info(self, *_args, **_kwargs) -> None:
        return None
