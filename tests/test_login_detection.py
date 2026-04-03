from types import SimpleNamespace

from bothunter.automation.browser import _detect_login_state


def test_detect_login_state_ignores_passport_redirect_page() -> None:
    context = SimpleNamespace(
        cookies=lambda: [{"domain": ".zhipin.com", "name": "stub", "value": "1"}]
    )
    page = SimpleNamespace(
        url=(
            "https://www.zhipin.com/web/user/"
            "?from=passport-zp&fromUrl=https%3A%2F%2Fwww.zhipin.com%2Fweb%2Fgeek%2Fjobs"
        )
    )

    detection = _detect_login_state(
        context=context,
        page=page,
        expected_host="www.zhipin.com",
        authenticated_path_hint="/web/geek/job",
    )

    assert detection is None


def test_detect_login_state_ignores_security_check_page() -> None:
    context = SimpleNamespace(
        cookies=lambda: [{"domain": ".zhipin.com", "name": "stub", "value": "1"}]
    )
    page = SimpleNamespace(url="https://www.zhipin.com/web/geek/jobs?_security_check=1_1775220125419")

    detection = _detect_login_state(
        context=context,
        page=page,
        expected_host="www.zhipin.com",
        authenticated_path_hint="/web/geek/job",
    )

    assert detection is None


def test_detect_login_state_accepts_authenticated_jobs_page() -> None:
    context = SimpleNamespace(
        cookies=lambda: [{"domain": ".zhipin.com", "name": "stub", "value": "1"}]
    )
    page = SimpleNamespace(url="https://www.zhipin.com/web/geek/job?query=python")

    detection = _detect_login_state(
        context=context,
        page=page,
        expected_host="www.zhipin.com",
        authenticated_path_hint="/web/geek/job",
    )

    assert detection == "url"
