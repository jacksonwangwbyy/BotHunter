from bothunter.collector import JobCandidate
from bothunter.config import FilterConfig
from bothunter.matcher import evaluate_job


def test_evaluate_job_matches_keyword_and_city() -> None:
    candidate = JobCandidate(
        external_job_id="job-1",
        title="Python 后端开发工程师",
        company="示例科技",
        city="上海",
        salary="20-30K",
        experience="3-5年",
        education="本科",
        job_url="https://www.zhipin.com/job_detail/job-1.html",
        source_text="Python 后端开发工程师",
    )
    filters = FilterConfig(
        keywords=["python"],
        cities=["上海"],
        salary_min_k=15,
        salary_max_k=35,
        experience_levels=["3-5年"],
        education_levels=["本科"],
    )

    decision = evaluate_job(candidate, filters)

    assert decision.matched is True
    assert decision.reasons == []


def test_evaluate_job_rejects_excluded_keyword() -> None:
    candidate = JobCandidate(
        external_job_id="job-2",
        title="Python 外包工程师",
        company="示例外包",
        city="上海",
        salary="12-18K",
        experience="1-3年",
        education="本科",
        job_url="https://www.zhipin.com/job_detail/job-2.html",
        source_text="Python 外包工程师",
    )
    filters = FilterConfig(
        keywords=["python"],
        exclude_keywords=["外包"],
    )

    decision = evaluate_job(candidate, filters)

    assert decision.matched is False
    assert "contains excluded keyword" in decision.reasons
