"""Deterministic policy evaluation. Regexes are trusted policy configuration."""
from dataclasses import dataclass
import re
from typing import Any

SEVERITY_WEIGHT = {"low": 5, "medium": 15, "high": 30, "critical": 50}
_NEGATION = re.compile(r"\b(?:do not|don't|did not|never|cannot|can't|will not|won't|not)\s+(?:[\w']+\s+){0,2}$", re.IGNORECASE)


def _is_negated(transcript: str, match_start: int) -> bool:
    return bool(_NEGATION.search(transcript[max(0, match_start - 48):match_start]))


@dataclass(frozen=True)
class Finding:
    policy_id: int
    policy_name: str
    severity: str
    evidence: str
    source: str
    confidence: float

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def evaluate_rules(transcript: str, policies: list[dict[str, Any]]) -> list[Finding]:
    findings: list[Finding] = []
    seen: set[tuple[int, str]] = set()
    for policy in policies:
        if not policy["enabled"]:
            continue
        try:
            rx = re.compile(policy["pattern"], re.IGNORECASE)
        except re.error as exc:
            raise ValueError(f"Policy {policy['id']} has an invalid regular expression") from exc
        for match in rx.finditer(transcript):
            if _is_negated(transcript, match.start()):
                continue
            quote = match.group(0).strip()
            key = (policy["id"], quote.casefold())
            if not quote or key in seen:
                continue
            seen.add(key)
            findings.append(Finding(policy["id"], policy["name"], policy["severity"], quote, "rule", 1.0))
    return findings


def merge_llm_findings(transcript: str, policies: list[dict[str, Any]], suggestions: list[dict[str, Any]]) -> list[Finding]:
    """Accept only valid, high-confidence, literal transcript evidence for a known enabled policy."""
    allowed = {p["id"]: p for p in policies if p["enabled"]}
    result: list[Finding] = []
    for item in suggestions:
        try:
            pid = int(item["policy_id"])
            quote = str(item["evidence"]).strip()
            confidence = float(item["confidence"])
        except (KeyError, TypeError, ValueError):
            continue
        if pid not in allowed or not quote or quote not in transcript or not 0.0 <= confidence <= 1.0 or confidence < 0.75:
            continue
        policy = allowed[pid]
        result.append(Finding(pid, policy["name"], policy["severity"], quote, "llm_verified", confidence))
    return result


def score_safety(findings: list[Finding]) -> int:
    """A bounded, severity-weighted score; each policy contributes once."""
    unique = {x.policy_id: x for x in findings}
    if any(f.severity == "critical" for f in unique.values()):
        return 0
    total = sum(SEVERITY_WEIGHT[f.severity] for f in unique.values())
    return max(0, 100 - total)
