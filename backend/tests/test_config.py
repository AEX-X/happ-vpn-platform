"""Tests for the production-secret fail-fast validator in Settings."""
import pytest
from pydantic import ValidationError

from app.config import Settings

STRONG = "x" * 40


def test_placeholder_secret_rejected_when_not_dev() -> None:
    with pytest.raises(ValidationError):
        Settings(
            happ_dev_mode=False,
            jwt_secret="change-me-in-production-use-long-random-string",
        )


def test_short_secret_rejected_when_not_dev() -> None:
    with pytest.raises(ValidationError):
        Settings(happ_dev_mode=False, jwt_secret="too-short")


def test_strong_secret_accepted_when_not_dev() -> None:
    settings = Settings(happ_dev_mode=False, jwt_secret=STRONG)
    assert settings.jwt_secret == STRONG


def test_dev_mode_bypasses_secret_requirement() -> None:
    settings = Settings(happ_dev_mode=True, jwt_secret="short")
    assert settings.happ_dev_mode is True
