from __future__ import annotations

import ipaddress
import json
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IpObservation, PrefixReputation
from app.types import IpAnalysisResult

RULES_PATH = Path(__file__).resolve().parent.parent / "data" / "ip_rules.json"


def _label_for_score(score: float) -> str:
    if score >= 60:
        return "green-like"
    if score >= 20:
        return "yellow-like"
    if score <= -20:
        return "red-like"
    return "unknown"


def _extract_provider(data: dict) -> str | None:
    entities = data.get("entities", [])
    for entity in entities:
        vcard = entity.get("vcardArray", [])
        if isinstance(vcard, list) and len(vcard) > 1:
            for item in vcard[1]:
                if item[0] == "fn":
                    return item[3]
    return data.get("name")


def _extract_asn(data: dict) -> str | None:
    for event in data.get("remarks", []):
        description = " ".join(event.get("description", []))
        if "AS" in description:
            return description
    return None


def _extract_prefix(data: dict) -> str | None:
    cidr0 = data.get("cidr0_cidrs", [])
    if cidr0:
        first = cidr0[0]
        v4prefix = first.get("v4prefix")
        length = first.get("length")
        if v4prefix and length is not None:
            return f"{v4prefix}/{length}"
    start = data.get("startAddress")
    end = data.get("endAddress")
    if not start or not end:
        return None
    return f"{start} - {end}"


async def analyze_ip(ip: str, session: AsyncSession) -> IpAnalysisResult:
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    score = 0.0
    reason_parts: list[str] = []
    provider = None
    asn = None
    prefix = None
    country = None

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(f"https://rdap.db.ripe.net/ip/{ip}")
            response.raise_for_status()
            data = response.json()
        provider = _extract_provider(data)
        asn = _extract_asn(data)
        prefix = _extract_prefix(data)
        country = data.get("country")
    except Exception as exc:  # noqa: BLE001
        reason_parts.append(f"ошибка RDAP: {exc}")
        label = _label_for_score(score)
        result = IpAnalysisResult(ip, provider, asn, prefix, country, score, label, ", ".join(reason_parts))
        session.add(
            IpObservation(
                ip=ip,
                provider=provider,
                asn=asn,
                prefix=prefix,
                country=country,
                heuristic_score=score,
                heuristic_label=label,
                source="rdap",
            )
        )
        await session.flush()
        return result

    parsed_ip = ipaddress.ip_address(ip)
    for item in rules.get("positive_cidrs", []):
        network = ipaddress.ip_network(item["cidr"])
        if parsed_ip in network:
            score += float(item["score"])
            reason_parts.append(item["reason"])

    if provider:
        provider_lower = provider.lower()
        for item in rules.get("provider_keywords", []):
            if item["keyword"].lower() in provider_lower:
                score += float(item["score"])
                reason_parts.append(f"совпадение по провайдеру: {item['keyword']}")

    if prefix:
        reputation = await session.scalar(
            select(PrefixReputation).where(PrefixReputation.prefix == prefix)
        )
        if reputation:
            score += reputation.success_count * 8
            score -= reputation.fail_count * 5
            reason_parts.append(
                f"история: +{reputation.success_count} / -{reputation.fail_count}"
            )

    label = _label_for_score(score)
    observation = IpObservation(
        ip=ip,
        provider=provider,
        asn=asn,
        prefix=prefix,
        country=country,
        heuristic_score=score,
        heuristic_label=label,
        source="rdap",
    )
    session.add(observation)
    await session.flush()

    return IpAnalysisResult(
        ip=ip,
        provider=provider,
        asn=asn,
        prefix=prefix,
        country=country,
        heuristic_score=score,
        heuristic_label=label,
        reason=", ".join(reason_parts) if reason_parts else "сильных сигналов не найдено",
    )
