from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class BrowserConfig(BaseModel):
    engine: Literal["chrome", "chromium"] = "chrome"
    profile_mode: Literal["dedicated", "remote-debugging", "default-profile"] = "dedicated"
    user_data_dir: str = "runtime/browser/chrome-profile"
    remote_debugging_url: str | None = None
    headless: bool = False
    slow_mo_ms: int = 0


class BossConfig(BaseModel):
    base_url: str = "https://www.zhipin.com"
    jobs_url: str = "https://www.zhipin.com/web/geek/job"
    expected_host: str = "www.zhipin.com"
    authenticated_path_hint: str = "/web/geek/job"
    login_timeout_seconds: int = 300
    login_poll_interval_seconds: int = 2


class LoggingConfig(BaseModel):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    file: str = "runtime/logs/bothunter.log"


class StorageConfig(BaseModel):
    database: str = "runtime/state/bothunter.db"
    artifacts_dir: str = "runtime/artifacts"


class RuntimeConfig(BaseModel):
    max_actions_per_run: int = 20
    dry_run_default: bool = True
    screenshot_on_error: bool = True


class AppConfig(BaseModel):
    project_name: str = "BotHunter"
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    boss: BossConfig = Field(default_factory=BossConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)


class FilterConfig(BaseModel):
    keywords: list[str] = Field(default_factory=list)
    exclude_keywords: list[str] = Field(default_factory=list)
    cities: list[str] = Field(default_factory=list)
    salary_min_k: int | None = None
    salary_max_k: int | None = None
    experience_levels: list[str] = Field(default_factory=list)
    education_levels: list[str] = Field(default_factory=list)
    company_blacklist: list[str] = Field(default_factory=list)
    max_actions_per_run: int = 20


class UserProfileConfig(BaseModel):
    name: str = "Your Name"
    title: str = "Backend Engineer"
    years_of_experience: int | None = None
    skills: list[str] = Field(default_factory=list)
    expected_city: str = ""
    expected_salary: str = ""
    education: str = ""
    notice_period: str = ""
    summary: str = ""


class MessageConfig(BaseModel):
    templates: dict[str, str] = Field(
        default_factory=lambda: {
            "backend": (
                "你好，我对贵司的{job_title}岗位很感兴趣。"
                "我目前主要使用{skills}，希望进一步了解岗位职责和团队情况。"
            ),
        }
    )
    faq: dict[str, str] = Field(default_factory=dict)


class LoadedConfig(BaseModel):
    app: AppConfig
    filters: FilterConfig
    profile: UserProfileConfig
    messages: MessageConfig


def _load_toml(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def load_config_bundle(config_dir: Path) -> LoadedConfig:
    app = AppConfig.model_validate(_load_toml(config_dir / "app.toml"))
    filters = FilterConfig.model_validate(_load_toml(config_dir / "filters.toml"))
    profile = UserProfileConfig.model_validate(_load_toml(config_dir / "profile.toml"))
    messages = MessageConfig.model_validate(_load_toml(config_dir / "messages.toml"))
    return LoadedConfig(
        app=app,
        filters=filters,
        profile=profile,
        messages=messages,
    )


def load_project_config(config_dir: Path) -> LoadedConfig:
    return load_config_bundle(config_dir)
