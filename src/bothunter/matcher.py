from __future__ import annotations

import re
from dataclasses import dataclass

from bothunter.collector import JobCandidate
from bothunter.config import FilterConfig


@dataclass(frozen=True)
class MatchDecision:
    matched: bool
    reasons: list[str]


def evaluate_job(candidate: JobCandidate, filters: FilterConfig) -> MatchDecision:
    reasons: list[str] = []
    haystack = " ".join(
        part for part in (candidate.title, candidate.company, candidate.source_text) if part
    ).lower()

    if filters.keywords and not any(keyword.lower() in haystack for keyword in filters.keywords):
        reasons.append("missing keyword")

    if any(keyword.lower() in haystack for keyword in filters.exclude_keywords):
        reasons.append("contains excluded keyword")

    if (
        filters.cities
        and candidate.city
        and not any(city in candidate.city for city in filters.cities)
    ):
        reasons.append("city not allowed")

    if filters.experience_levels and candidate.experience:
        if not any(level in candidate.experience for level in filters.experience_levels):
            reasons.append("experience mismatch")

    if filters.education_levels and candidate.education:
        if not any(level in candidate.education for level in filters.education_levels):
            reasons.append("education mismatch")

    salary_floor, salary_ceiling = _parse_salary_range(candidate.salary)
    if (
        filters.salary_min_k is not None
        and salary_ceiling is not None
        and salary_ceiling < filters.salary_min_k
    ):
        reasons.append("salary below minimum")
    if (
        filters.salary_max_k is not None
        and salary_floor is not None
        and salary_floor > filters.salary_max_k
    ):
        reasons.append("salary above maximum")

    if filters.company_blacklist and candidate.company:
        if any(
            company.lower() in candidate.company.lower()
            for company in filters.company_blacklist
        ):
            reasons.append("company blacklisted")

    return MatchDecision(matched=not reasons, reasons=reasons)


def _parse_salary_range(value: str) -> tuple[int | None, int | None]:
    match = re.search(r"(?P<min>\d{1,2})-(?P<max>\d{1,2})K", value, re.IGNORECASE)
    if not match:
        return None, None
    return int(match.group("min")), int(match.group("max"))
