from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class IpAnalysisResult:
    ip: str
    provider: str | None
    asn: str | None
    prefix: str | None
    country: str | None
    heuristic_score: float
    heuristic_label: str
    reason: str


@dataclass(slots=True)
class DistributorBundle:
    base_url: str
    vk_compat_url: str
    vk_pure_url: str
    max_compat_url: str
    max_pure_url: str
