from types import SimpleNamespace

from bothunter.automation.browser import select_existing_page


def test_select_existing_page_prefers_matching_host() -> None:
    pages = [
        SimpleNamespace(url="https://example.com"),
        SimpleNamespace(url="https://www.zhipin.com/web/geek/job"),
    ]

    selected = select_existing_page(pages, expected_host="www.zhipin.com")

    assert selected is pages[1]


def test_select_existing_page_falls_back_to_first_page() -> None:
    pages = [
        SimpleNamespace(url="https://example.com"),
        SimpleNamespace(url="https://another.example.com"),
    ]

    selected = select_existing_page(pages, expected_host="www.zhipin.com")

    assert selected is pages[0]
