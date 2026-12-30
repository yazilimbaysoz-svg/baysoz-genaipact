"""Adversarial conformance rule tests — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

from baysoz_genaipact.model import Policy
from baysoz_genaipact.rules import RULES, RULE_INDEX, evaluate
from baysoz_genaipact.witness import document, span, witness_document
from baysoz_genaipact.parser import bundle_from_json_documents


def test_clean_witness_has_zero_findings(policy: Policy):
    bundle = bundle_from_json_documents([witness_document("clean")])
    assert evaluate(bundle, policy) == []


def test_rule_catalog_integrity():
    assert len(RULES) == len(RULE_INDEX)
    assert all(entry["severity"] in {"error", "warning", "note"} for entry in RULES)
    assert all(entry["id"].startswith("G") for entry in RULES)


def _ids(kind: str, policy: Policy | None = None) -> set[str]:
    bundle = bundle_from_json_documents([witness_document(kind)])
    return {finding.rule_id for finding in evaluate(bundle, policy or Policy())}


def test_cache_double_count_witness():
    assert "G104" in _ids("cache-double-count")


def test_token_subset_inversion_witness():
    found = _ids("token-subset-inversion")
    assert {"G101", "G102", "G103"}.issubset(found)


def test_content_capture_leak_witness():
    found = _ids("content-capture-leak")
    assert {"G201", "G202", "G203", "G204", "G205", "G206"}.issubset(found)


def test_content_policy_relaxes_g201():
    bundle = bundle_from_json_documents([witness_document("dangling-tool-call")])
    findings = evaluate(bundle, Policy(capture_content="SPAN_ONLY"))
    assert all(f.rule_id != "G201" for f in findings)


def test_conversation_trace_fallback_witness():
    assert "G015" in _ids("conversation-trace-fallback")


def test_trace_double_count_witness():
    assert "G107" in _ids("trace-double-count")


def test_removed_semconv_witness():
    found = _ids("removed-semconv")
    assert {"G005", "G006", "G401"}.issubset(found)


def test_dangling_tool_call_witness():
    found = _ids("dangling-tool-call")
    assert {"G301", "G302"}.issubset(found)


def test_type_and_causality_witness():
    found = _ids("type-and-causality")
    assert {"G008", "G009", "G010", "G013", "G014", "G016", "G105"}.issubset(found)


def test_metrics_modality_witness():
    found = _ids("metrics-modality")
    assert {"G401", "G403", "G404"}.issubset(found)


def test_required_and_nested_rules():
    doc = document(
        [
            span(
                "gen_ai.invoke_agent.internal",
                "0000000000000001",
                attributes={"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.invocation.root": True},
            ),
            span(
                "gen_ai.invoke_agent.internal",
                "0000000000000002",
                parent="0000000000000001",
                attributes={"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.invocation.root": True},
            ),
            span("gen_ai.client.inference", "0000000000000003", attributes={}),
            span(
                "gen_ai.client.inference",
                "0000000000000004",
                attributes={
                    "gen_ai.operation.name": "chat",
                    "gen_ai.provider.name": "openai",
                },
            ),
        ]
    )
    found = {f.rule_id for f in evaluate(bundle_from_json_documents([doc]), Policy())}
    assert {"G001", "G002", "G017", "G108"}.issubset(found)


def test_conversation_drift_and_max_tokens():
    doc = document(
        [
            span(
                "gen_ai.invoke_agent.internal",
                "0000000000000001",
                attributes={"gen_ai.operation.name": "invoke_agent"},
            ),
            span(
                "gen_ai.client.inference",
                "0000000000000002",
                parent="0000000000000001",
                attributes={
                    "gen_ai.operation.name": "chat",
                    "gen_ai.provider.name": "openai",
                    "gen_ai.conversation.id": "conv_alpha",
                    "gen_ai.request.max_tokens": 10,
                    "gen_ai.usage.output_tokens": 25,
                },
            ),
            span(
                "gen_ai.client.inference",
                "0000000000000003",
                parent="0000000000000001",
                attributes={
                    "gen_ai.operation.name": "chat",
                    "gen_ai.provider.name": "openai",
                    "gen_ai.conversation.id": "conv_beta",
                    "gen_ai.usage.output_tokens": 5,
                },
            ),
        ]
    )
    found = {f.rule_id for f in evaluate(bundle_from_json_documents([doc]), Policy())}
    assert {"G106", "G303"}.issubset(found)


def test_evidence_never_contains_raw_credential():
    findings = evaluate(
        bundle_from_json_documents([witness_document("content-capture-leak")]), Policy()
    )
    serialized = repr([f.evidence for f in findings])
    assert "sk-" not in serialized


def test_invalid_enum_and_agent_name():
    doc = document(
        [
            span(
                "gen_ai.client.inference",
                "0000000000000001",
                attributes={
                    "gen_ai.operation.name": "chat",
                    "gen_ai.provider.name": "openai",
                    "gen_ai.output.type": "hologram",
                    "gen_ai.agent.name": "StateGraph",
                    "gen_ai.usage.input_tokens": 1,
                },
            )
        ]
    )
    found = {f.rule_id for f in evaluate(bundle_from_json_documents([doc]), Policy())}
    assert {"G011", "G012"}.issubset(found)
