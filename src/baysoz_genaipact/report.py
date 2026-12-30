"""Deterministic text, JSON, and SARIF 2.1.0 reporters — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import json
from typing import Any

from . import ATTRIBUTION, PROJECT_URL, SPEC_VERSION, __version__
from .model import Finding, Policy
from .rules import RULES, summarize

FAIL_ON_RANK: dict[str, int] = {"error": 0, "warning": 1, "note": 2, "off": 3}


def policy_passes(findings: list[Finding], fail_on: str) -> bool:
    threshold = FAIL_ON_RANK.get(fail_on.lower(), 1)
    if threshold >= 3:
        return True
    return all(FAIL_ON_RANK.get(f.severity, 1) > threshold for f in findings)


def _artifact_uri(location: str) -> str:
    return location.split(":", 1)[0] if ":" in location else location


def render_text(
    findings: list[Finding],
    sources: tuple[str, ...],
    ledgers_snapshot: dict[str, Any],
    policy: Policy,
    passed: bool,
) -> str:
    counts = summarize(findings)
    lines = [
        f"baysoz-genaipact {__version__} scan report — {ATTRIBUTION}",
        f"Spec: {SPEC_VERSION}",
        f"Sources: {', '.join(sources)}",
        f"Findings: {len(findings)} (error={counts['error']}, warning={counts['warning']}, note={counts['note']})",
        f"Gate (--fail-on {policy.fail_on}): {'PASS' if passed else 'FAIL'}",
        f"Canonical traces: {len(ledgers_snapshot.get('traces', []))} | "
        f"Total priced cost USD: {ledgers_snapshot.get('total_cost_usd', '0.00000000')}",
    ]
    for finding in findings:
        lines.append(
            f"[{finding.severity.upper()}] {finding.rule_id} {finding.location} - {finding.message}"
        )
        if finding.evidence:
            lines.append(
                "  evidence: "
                + json.dumps(finding.evidence, sort_keys=True, ensure_ascii=True)[:240]
            )
    return "\n".join(lines) + "\n"


def render_json(
    findings: list[Finding],
    sources: tuple[str, ...],
    ledgers_snapshot: dict[str, Any],
    policy: Policy,
    passed: bool,
) -> str:
    payload: dict[str, Any] = {
        "tool": "baysoz-genaipact",
        "version": __version__,
        "attribution": ATTRIBUTION,
        "spec": SPEC_VERSION,
        "sources": list(sources),
        "policy": {
            "capture_content": policy.capture_content,
            "max_content_bytes": policy.max_content_bytes,
            "fail_on": policy.fail_on,
            "pricing_configured": bool(policy.pricing),
        },
        "summary": summarize(findings),
        "status": "PASS" if passed else "FAIL",
        "ledger": ledgers_snapshot,
        "findings": [
            {
                "rule_id": f.rule_id,
                "severity": f.severity,
                "location": f.location,
                "message": f.message,
                "evidence": f.evidence,
                "witness": f.witness,
                "fingerprint": f.fingerprint(),
            }
            for f in findings
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_sarif(
    findings: list[Finding],
    sources: tuple[str, ...],
    ledgers_snapshot: dict[str, Any],
    policy: Policy,
    passed: bool,
) -> str:
    rules = [
        {
            "id": entry["id"],
            "shortDescription": {"text": entry["title"]},
            "fullDescription": {
                "text": f"{entry['title']} — Baysöz Labs <baysozlabs@proton.me> ({SPEC_VERSION})"
            },
            "defaultConfiguration": {"level": entry["severity"]},
            "properties": {"tags": ["security", "observability", "genai", "opentelemetry"]},
        }
        for entry in RULES
    ]
    results: list[dict[str, Any]] = []
    for finding in findings:
        uri = _artifact_uri(finding.location)
        results.append(
            {
                "ruleId": finding.rule_id,
                "level": finding.severity,
                "message": {"text": finding.message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri},
                            "region": {"startLine": 1},
                            "logicalLocations": [{"name": finding.location}],
                        }
                    }
                ],
                "partialFingerprints": {"baysozFingerprint/v1": finding.fingerprint()},
                "properties": {
                    "attribution": ATTRIBUTION,
                    "evidence": finding.evidence,
                    "witness": finding.witness,
                },
            }
        )
    sarif: dict[str, Any] = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "baysoz-genaipact",
                        "version": __version__,
                        "organization": ATTRIBUTION,
                        "informationUri": PROJECT_URL,
                        "rules": rules,
                        "properties": {
                            "attribution": ATTRIBUTION,
                            "spec": SPEC_VERSION,
                            "gate": policy.fail_on,
                            "status": "PASS" if passed else "FAIL",
                            "canonical_traces": len(ledgers_snapshot.get("traces", [])),
                            "total_priced_cost_usd": ledgers_snapshot.get(
                                "total_cost_usd", "0.00000000"
                            ),
                        },
                    }
                },
                "results": results,
                "invocations": [
                    {
                        "executionSuccessful": True,
                        "toolExecutionNotifications": [],
                        "properties": {
                            "attribution": ATTRIBUTION,
                            "sources": list(sources),
                            "summary": summarize(findings),
                        },
                    }
                ],
            }
        ],
    }
    return json.dumps(sarif, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


__all__ = ["policy_passes", "render_json", "render_sarif", "render_text"]
