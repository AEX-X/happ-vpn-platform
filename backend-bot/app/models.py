from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ServerProfile(Base):
    __tablename__ = "server_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    host: Mapped[str] = mapped_column(String(255), index=True)
    port: Mapped[int] = mapped_column(Integer, default=22)
    ssh_user: Mapped[str] = mapped_column(String(255))
    auth_type: Mapped[str] = mapped_column(String(32))
    encrypted_secret: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    group_name: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    probe_runs: Mapped[list["ProbeRun"]] = relationship(back_populates="server_profile")


class IpObservation(Base):
    __tablename__ = "ip_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ip: Mapped[str] = mapped_column(String(64), index=True)
    provider: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    asn: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    prefix: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    country: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    heuristic_score: Mapped[float] = mapped_column(Float, default=0.0)
    heuristic_label: Mapped[str] = mapped_column(String(32), default="unknown")
    source: Mapped[str] = mapped_column(String(32), default="rdap")
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ProbeRun(Base):
    __tablename__ = "probe_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_key: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    server_profile_id: Mapped[int] = mapped_column(
        ForeignKey("server_profiles.id"), index=True
    )
    target_ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    provider: Mapped[str | None] = mapped_column(String(255), nullable=True)
    asn: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prefix: Mapped[str | None] = mapped_column(String(255), nullable=True)
    heuristic_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    heuristic_label: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    vk_result: Mapped[str] = mapped_column(String(32), default="pending")
    max_result: Mapped[str] = mapped_column(String(32), default="pending")
    final_result: Mapped[str] = mapped_column(String(32), default="unknown")
    published_base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    vk_compat_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    vk_pure_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_compat_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_pure_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    mobile_status: Mapped[str] = mapped_column(String(32), default="disabled", index=True)
    mobile_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mobile_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mobile_last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    mobile_attempts: Mapped[int] = mapped_column(Integer, default=0)
    vk_variant: Mapped[str | None] = mapped_column(String(32), nullable=True)
    max_variant: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    server_profile: Mapped[ServerProfile] = relationship(back_populates="probe_runs")


class PrefixReputation(Base):
    __tablename__ = "prefix_reputation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    prefix: Mapped[str] = mapped_column(String(255), index=True)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    fail_count: Mapped[int] = mapped_column(Integer, default=0)
    last_result: Mapped[str | None] = mapped_column(String(32), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
