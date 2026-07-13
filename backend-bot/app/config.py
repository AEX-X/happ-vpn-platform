from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str = ""
    bot_secret_key: str = "replace-me"
    admin_chat_ids: str = ""
    bot_db_url: str = "sqlite+aiosqlite:////data/bot.db"
    bot_log_level: str = "INFO"
    bot_log_dir: str = "/logs"
    bot_cache_dir: str = "/cache"
    max_concurrent_probes: int = 4
    probe_poll_interval_seconds: int = 3
    probe_run_ttl_hours: int = 168
    probe_connect_timeout: int = 20
    probe_command_timeout: int = 240
    worker_api_host: str = "0.0.0.0"
    worker_api_port: int = 8080
    distributor_host: str = ""
    distributor_port: int = 22
    distributor_user: str = "root"
    distributor_public_base: str = "https://distributor.example.com"
    distributor_static_url_prefix: str = (
        "https://distributor.example.com/static/mobile-checks"
    )
    distributor_static_root: str = "/opt/hiddify-manager/custom-static/mobile-checks"
    distributor_static_alias: str = "mobile-checks"
    distributor_hiddify_static_dir: str = (
        "/opt/hiddify-manager/.venv313/lib/python3.13/site-packages/hiddifypanel/static"
    )
    distributor_ssh_private_key: str = ""
    distributor_ssh_private_key_file: str = ""
    distributor_ssh_password: str = ""
    mobile_autotest_enabled: bool = False
    mobile_bridge_url: str = "http://host.docker.internal:18764"
    mobile_probe_concurrency: int = 1
    mobile_probe_timeout_seconds: int = 90
    mobile_force_disable_wifi: bool = True
    mobile_force_enable_data: bool = True
    mobile_expected_operator: str = ""
    mobile_smoke_urls: str = ""

    @computed_field  # type: ignore[misc]
    @property
    def admin_ids(self) -> set[int]:
        return {
            int(value.strip())
            for value in self.admin_chat_ids.split(",")
            if value.strip()
        }

    @computed_field  # type: ignore[misc]
    @property
    def log_dir_path(self) -> Path:
        return Path(self.bot_log_dir)

    @computed_field  # type: ignore[misc]
    @property
    def cache_dir_path(self) -> Path:
        return Path(self.bot_cache_dir)

    @computed_field  # type: ignore[misc]
    @property
    def distributor_private_key(self) -> str:
        if self.distributor_ssh_private_key.strip():
            return self.distributor_ssh_private_key
        if self.distributor_ssh_private_key_file.strip():
            return Path(self.distributor_ssh_private_key_file).read_text(
                encoding="utf-8"
            )
        return ""

    @computed_field  # type: ignore[misc]
    @property
    def mobile_smoke_url_list(self) -> list[str]:
        return [
            value.strip()
            for value in self.mobile_smoke_urls.split(",")
            if value.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
