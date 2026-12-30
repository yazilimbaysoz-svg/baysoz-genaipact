"""Reporter tests — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import json

from baysoz_genaipact.model import Finding, Policy
from baysoz_genaipact.parser import bundle_from_json_documents
from baysoz_genaipact.report import policy_passes, render_json, render_sarif, render_text
from baysoz_genaipact.rules import evaluate
from baysoz_genaipact.witness import witness_document


def test_reporters_include_attribution():
    bundle = bundle_from_json_documents([witness_document("token-subset-inversion")])
    findings = evaluate(bundle, Policy())
    policy = Policy()
    text = render_text(findings, bundle.sources, {}, policy, False)
    payload = json.loads(render_json(findings, bundle.sources, {}, policy, False))
    sarif = json.loads(render_sarif(findings, bundle.sources, {}, policy, False))
    assert "Baysöz Labs <baysozlabs@proton.me>" in text
    assert payload["attribution"] == "Baysöz Labs <baysozlabs@proton.me>"
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["tool"]["driver"]["organization"] == "Baysöz Labs <baysozlabs@proton.me>"
    assert len(sarif["runs"][0]["results"]) == len(findings)
    assert len(sarif["runs"][0]["tool"]["driver"]["rules"]) >= 39


def test_fingerprints_are_deterministic():
    bundle = bundle_from_json_documents([witness_document("content-capture-leak")])
    first = evaluate(bundle, Policy())
    second = evaluate(bundle, Policy())
    assert [f.fingerprint() for f in first] == [f.fingerprint() for f in second]


def test_gate_thresholds():
    def finding(severity: str) -> Finding:
        return Finding("G001", severity, "loc", "msg")

    assert policy_passes([], "error")
    assert not policy_passes([finding("error")], "error")
    assert policy_passes([finding("note")], "warning")
    assert policy_passes([finding("error")], "off")
