from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urljoin


SALARY_PATTERN = re.compile(r"(?P<salary>\d{1,2}-\d{1,2}K(?:·\d+薪)?)", re.IGNORECASE)
JOB_ID_PATTERN = re.compile(r"/job_detail/(?P<job_id>[^/.]+)\.html", re.IGNORECASE)
COMPANY_META_HINTS = (
    "融资",
    "上市",
    "人",
    "天使轮",
    "A轮",
    "B轮",
    "C轮",
    "D轮",
    "未融资",
    "不需要融资",
)


@dataclass(frozen=True)
class JobCandidate:
    external_job_id: str | None
    title: str
    company: str
    city: str
    salary: str
    experience: str
    education: str
    job_url: str
    source_text: str


def collect_job_candidates(page, *, limit: int) -> list[JobCandidate]:
    cards = page.locator("li:has(a.job-info)")
    candidates: list[JobCandidate] = []
    seen_urls: set[str] = set()

    for index in range(cards.count()):
        card = cards.nth(index)
        anchor = card.locator("a.job-info").first
        href = anchor.get_attribute("href")
        if not href:
            continue

        job_url = urljoin(page.url, href)
        if job_url in seen_urls:
            continue

        seen_urls.add(job_url)
        card_text = _extract_card_text(card)
        title = _safe_inner_text(card.locator("a.job-info p.name").first)
        salary = _safe_inner_text(card.locator("a.job-info .salary").first)
        education = _safe_inner_text(card.locator("a.job-info .job-text span").first)
        company = _safe_inner_text(card.locator(".sub-li-bottom a.user-info > p .name").first)
        city = _safe_inner_text(card.locator(".sub-li-bottom-commany-place .name").first)
        experience = _extract_experience(card_text)

        if not title or not salary:
            title, salary = _extract_title_and_salary(card_text, anchor.inner_text())
        if not education:
            _, _, education = _extract_metadata(card_text)
        if not company:
            company = _extract_company(card_text)
        if not city:
            city, _, _ = _extract_metadata(card_text)
        external_job_id = _extract_job_id(job_url)

        candidates.append(
            JobCandidate(
                external_job_id=external_job_id,
                title=title,
                company=company,
                city=city,
                salary=salary,
                experience=experience,
                education=education,
                job_url=job_url,
                source_text=card_text,
            )
        )
        if len(candidates) >= limit:
            break

    return candidates


def _extract_card_text(card) -> str:
    try:
        text = card.inner_text(timeout=1000)
        if text.strip():
            return text
    except Exception:
        pass
    return ""


def _extract_title_and_salary(card_text: str, anchor_text: str) -> tuple[str, str]:
    normalized_anchor = _normalize_space(anchor_text)
    salary_match = SALARY_PATTERN.search(normalized_anchor)
    if salary_match:
        salary = salary_match.group("salary")
        title = normalized_anchor.replace(salary, "").strip(" -")
        return title or normalized_anchor, salary

    first_line = next(iter(_lines(card_text)), normalized_anchor)
    salary_match = SALARY_PATTERN.search(first_line)
    if salary_match:
        salary = salary_match.group("salary")
        title = first_line.replace(salary, "").strip(" -")
        return title or normalized_anchor, salary

    return normalized_anchor or first_line, ""


def _extract_metadata(card_text: str) -> tuple[str, str, str]:
    lines = _lines(card_text)
    if len(lines) < 4:
        return "", "", ""

    city = lines[-1]
    experience = _extract_experience(card_text)
    education = lines[2] if len(lines) >= 3 else ""
    return city, experience, education


def _extract_company(card_text: str) -> str:
    lines = _lines(card_text)
    if len(lines) >= 4:
        return lines[-2]
    for index, line in enumerate(lines):
        if any(hint in line for hint in COMPANY_META_HINTS) and index > 0:
            return lines[index - 1]
    return ""


def _extract_job_id(job_url: str) -> str | None:
    match = JOB_ID_PATTERN.search(job_url)
    return match.group("job_id") if match else None


def _lines(text: str) -> list[str]:
    return [_normalize_space(line) for line in text.splitlines() if _normalize_space(line)]


def _normalize_space(value: str) -> str:
    return " ".join(value.split())


def _safe_inner_text(locator) -> str:
    try:
        return _normalize_space(locator.inner_text(timeout=1000))
    except Exception:
        return ""


def _extract_experience(card_text: str) -> str:
    match = re.search(r"(\d+-\d+年|经验不限|应届生|在校/应届)", card_text)
    return match.group(1) if match else ""
