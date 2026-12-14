"""Environment-backed worker settings."""

from __future__ import annotations

import socket
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ELASTICOCR_", case_sensitive=False)

    worker_id: str = "metadata"
    host: str = "0.0.0.0"  # noqa: S104 - worker reachable only on restricted lab network
    port: int = Field(default=8000, ge=1, le=65535)
    max_file_bytes: int = Field(default=5 * 1024 * 1024, gt=0, le=5 * 1024 * 1024)
    max_concurrency: int = Field(default=1, ge=1, le=1)
    ocr_timeout_seconds: float = Field(default=30.0, gt=0, le=30)
    languages: str = "vie,eng"
    temp_dir: Path = Path("/var/lib/elasticocr/tmp")
    log_level: str = "INFO"

    @field_validator("languages")
    @classmethod
    def validate_languages(cls, value: str) -> str:
        configured = {item.strip() for item in value.split(",")}
        if not configured or not configured <= {"vie", "eng"}:
            raise ValueError("languages must be vie, eng, or both")
        return value


    @property
    def resolved_worker_id(self) -> str:
        return socket.gethostname() if self.worker_id == "metadata" else self.worker_id

    @property
    def allowed_languages(self) -> set[str]:
        return {item.strip() for item in self.languages.split(",")}
