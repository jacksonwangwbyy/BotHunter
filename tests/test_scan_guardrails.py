import pytest

from bothunter.automation.browser import BrowserAutomationError
from bothunter.automation.scanner import _ensure_scan_page


def test_ensure_scan_page_rejects_security_check_url() -> None:
    with pytest.raises(BrowserAutomationError):
        _ensure_scan_page(
            current_url="https://www.zhipin.com/web/common/security-check.html?seed=abc",
            expected_host="www.zhipin.com",
            authenticated_path_hint="/web/geek/job",
            has_job_cards=False,
        )


def test_ensure_scan_page_rejects_homepage() -> None:
    with pytest.raises(BrowserAutomationError):
        _ensure_scan_page(
            current_url="https://www.zhipin.com/",
            expected_host="www.zhipin.com",
            authenticated_path_hint="/web/geek/job",
            has_job_cards=False,
        )


def test_ensure_scan_page_allows_homepage_when_job_cards_exist() -> None:
    _ensure_scan_page(
        current_url="https://www.zhipin.com/",
        expected_host="www.zhipin.com",
        authenticated_path_hint="/web/geek/job",
        has_job_cards=True,
    )
