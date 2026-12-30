"""Token conservation and cost ledger tests — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from baysoz_genaipact.ledger import (
    build_ledgers,
    ledger_snapshot,
    price_for,
    span_cost,
    token_attributes,
)
from baysoz_genaipact.parser import bundle_from_json_documents
from baysoz_genaipact.witness import witness_document


def test_clean_ledger_token_totals(pricing):
    bundle = bundle_from_json_documents([witness_document("clean")])
    ledgers, costs = build_ledgers(bundle.spans, pricing)
    ledger = next(iter(ledgers.values()))
    assert ledger.input_tokens == 300
    assert ledger.output_tokens == 180
    assert ledger.cache_read_tokens == 40
    assert ledger.reasoning_tokens == 50
    assert ledger.cost_usd == Decimal("0.00015600")
    assert len(costs) == 1
    assert ledger_snapshot(ledgers, costs)["total_cost_usd"] == "0.00015600"


def test_price_wildcards(pricing):
    assert price_for(pricing, "openai", "gpt-4o-mini")["output_per_million"] == 0.6
    assert price_for(pricing, "openai", "gpt-5")["input_per_million"] == 1.0
    assert price_for(pricing, "unknown", "unpriced") is None


def test_unpriced_span_count(pricing):
    bundle = bundle_from_json_documents([witness_document("clean")])
    ledgers, costs = build_ledgers(bundle.spans, {"anthropic/*": {"input_per_million": 3.0}})
    ledger = next(iter(ledgers.values()))
    assert ledger.unpriced_spans == 1
    assert costs == {}


def test_token_attributes_ignore_invalid_values():
    bundle = bundle_from_json_documents([witness_document("type-and-causality")])
    tokens = token_attributes(bundle.spans[1])
    assert "gen_ai.usage.input_tokens" not in tokens
    assert "gen_ai.usage.output_tokens" not in tokens
    assert tokens["gen_ai.usage.text.input_tokens"] == 100


def test_double_count_ratio():
    bundle = bundle_from_json_documents([witness_document("trace-double-count")])
    ledgers, _ = build_ledgers(bundle.spans, {})
    ledger = next(iter(ledgers.values()))
    assert ledger.canonical_spans == 2
    assert ledger.input_tokens == 600
    assert ledger.all_spans_input_tokens == 900
    assert ledger.double_count_ratio() == 1.5
    assert len(ledger.duplicate_candidates) == 1


def test_span_cost_handles_missing_model(pricing):
    bundle = bundle_from_json_documents([witness_document("clean")])
    span = bundle.spans[0]
    modified = replace(
        span,
        attributes={
            k: v
            for k, v in span.attributes.items()
            if k not in {"gen_ai.request.model", "gen_ai.response.model"}
        },
    )
    assert span_cost(modified, pricing) is None
