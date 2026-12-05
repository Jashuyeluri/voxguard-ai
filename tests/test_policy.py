from voxguard.policy import Finding, merge_llm_findings, score_safety
from voxguard.privacy import redact_sensitive


def test_llm_hallucinated_or_unknown_evidence_is_rejected():
    policies = [{"id": 7, "name": "Known", "severity": "high", "enabled": True}]
    result = merge_llm_findings("the actual quote", policies, [
        {"policy_id": 7, "evidence": "invented words", "confidence": 0.99},
        {"policy_id": 900, "evidence": "the actual quote", "confidence": 0.99},
        {"policy_id": 7, "evidence": "the actual quote", "confidence": 0.50},
    ])
    assert result == []


def test_llm_accepts_only_literal_evidence_from_enabled_policy():
    policies = [{"id": 7, "name": "Known", "severity": "high", "enabled": True},
                {"id": 8, "name": "Off", "severity": "critical", "enabled": False}]
    result = merge_llm_findings("Please consider this unusual statement.", policies, [
        {"policy_id": 7, "evidence": "unusual statement", "confidence": 0.85},
        {"policy_id": 8, "evidence": "Please", "confidence": 1},
    ])
    assert len(result) == 1 and result[0].source == "llm_verified"


def test_score_bounded_and_severity_weighted():
    assert score_safety([]) == 100
    assert score_safety([Finding(1, "critical", "critical", "q", "rule", 1.0)]) == 0
    assert score_safety([Finding(1, "low", "low", "q", "rule", 1.0)]) == 95


def test_provider_transcript_redaction_masks_common_identifiers_and_secrets():
    text = "Email me at jane@example.com, SSN 123-45-6789, card 4111 1111 1111 1111, key sk-abcdefghijklmnop and Bearer abcdefghijklmnop."
    cleaned = redact_sensitive(text)
    assert "jane@example.com" not in cleaned
    assert "123-45-6789" not in cleaned
    assert "4111 1111 1111 1111" not in cleaned
    assert "sk-abcdefghijklmnop" not in cleaned
    assert "Bearer abcdefghijklmnop" not in cleaned
    assert cleaned.count("[REDACTED]") >= 5
