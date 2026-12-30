"""Deterministic token conservation and cost ledger — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from .catalog import CANONICAL_TOKEN_OPERATIONS, TOKEN_ATTRIBUTES
from .model import SpanRecord

MONEY_QUANT = Decimal("0.00000001")


@dataclass(frozen=True, slots=True)
class TraceLedger:
    """Token and cost accounting for a single trace."""

    trace_id: str
    canonical_spans: int
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0
    cost_usd: Decimal = Decimal("0")
    unpriced_spans: int = 0
    all_spans_input_tokens: int = 0
    all_spans_output_tokens: int = 0
    duplicate_candidates: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "canonical_spans": self.canonical_spans,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "cache_write_tokens": self.cache_write_tokens,
            "reasoning_tokens": self.reasoning_tokens,
            "cost_usd": f"{self.cost_usd:.8f}",
            "unpriced_spans": self.unpriced_spans,
            "all_spans_input_tokens": self.all_spans_input_tokens,
            "all_spans_output_tokens": self.all_spans_output_tokens,
            "double_count_ratio": self.double_count_ratio(),
            "duplicate_candidates": list(self.duplicate_candidates),
        }

    def double_count_ratio(self) -> float:
        canonical = self.input_tokens + self.output_tokens
        if canonical <= 0:
            return 1.0
        observed = self.all_spans_input_tokens + self.all_spans_output_tokens
        return round(observed / canonical, 4)


def token_attributes(span: SpanRecord) -> dict[str, int]:
    """Return only valid non-negative integer token attributes on a span."""
    result: dict[str, int] = {}
    for key, value in span.attributes.items():
        if key in TOKEN_ATTRIBUTES and isinstance(value, int) and not isinstance(value, bool):
            if value >= 0:
                result[key] = value
    return result


def is_canonical_inference(span: SpanRecord) -> bool:
    return span.operation() in CANONICAL_TOKEN_OPERATIONS


def price_for(pricing: dict[str, dict[str, float]], provider: str, model: str) -> dict[str, float] | None:
    """Resolve pricing by exact, provider wildcard, model wildcard, or global wildcard."""
    candidates = (
        f"{provider}/{model}",
        f"{provider}/*",
        f"*/{model}",
        "*/*",
    )
    for key in candidates:
        if key in pricing:
            return pricing[key]
    return None


def span_cost(span: SpanRecord, pricing: dict[str, dict[str, float]]) -> Decimal | None:
    """Compute deterministic USD cost for a canonical inference span, or None if unpriced."""
    provider = span.attributes.get("gen_ai.provider.name")
    model = span.attributes.get("gen_ai.request.model") or span.attributes.get(
        "gen_ai.response.model"
    )
    if not isinstance(provider, str) or not isinstance(model, str):
        return None
    rates = price_for(pricing, provider, model)
    if rates is None:
        return None
    tokens = token_attributes(span)
    total = Decimal("0")
    categories = (
        ("input_tokens", "input_per_million", tokens.get("gen_ai.usage.input_tokens", 0)),
        ("output_tokens", "output_per_million", tokens.get("gen_ai.usage.output_tokens", 0)),
        (
            "cache_read.input_tokens",
            "cache_read_per_million",
            tokens.get("gen_ai.usage.cache_read.input_tokens", 0),
        ),
        (
            "cache_write.input_tokens",
            "cache_write_per_million",
            tokens.get("gen_ai.usage.cache_write.input_tokens", 0),
        ),
    )
    for _category, rate_key, count in categories:
        rate = rates.get(rate_key)
        if rate is None:
            continue
        total += Decimal(str(rate)) * Decimal(count) / Decimal(1_000_000)
    return total.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def build_ledgers(
    spans: tuple[SpanRecord, ...], pricing: dict[str, dict[str, float]]
) -> tuple[dict[str, TraceLedger], dict[str, Decimal]]:
    """Aggregate canonical usage per trace and compute exact per-span costs."""
    by_trace: dict[str, list[SpanRecord]] = defaultdict(list)
    for span in spans:
        by_trace[span.trace_id].append(span)
    costs: dict[str, Decimal] = {}
    ledgers: dict[str, TraceLedger] = {}
    for trace_id, members in by_trace.items():
        canonical = [span for span in members if is_canonical_inference(span)]
        totals = {
            "input": 0,
            "output": 0,
            "cache_read": 0,
            "cache_write": 0,
            "reasoning": 0,
        }
        cost_total = Decimal("0")
        unpriced = 0
        for span in canonical:
            tokens = token_attributes(span)
            totals["input"] += tokens.get("gen_ai.usage.input_tokens", 0)
            totals["output"] += tokens.get("gen_ai.usage.output_tokens", 0)
            totals["cache_read"] += tokens.get("gen_ai.usage.cache_read.input_tokens", 0)
            totals["cache_write"] += tokens.get("gen_ai.usage.cache_write.input_tokens", 0)
            totals["reasoning"] += tokens.get("gen_ai.usage.reasoning.output_tokens", 0)
            if pricing:
                cost = span_cost(span, pricing)
                if cost is None:
                    unpriced += 1
                else:
                    costs[span.location] = cost
                    cost_total += cost
        all_input = 0
        all_output = 0
        duplicates: list[str] = []
        canonical_signatures = {
            (
                token_attributes(span).get("gen_ai.usage.input_tokens", 0),
                token_attributes(span).get("gen_ai.usage.output_tokens", 0),
            )
            for span in canonical
        }
        canonical_signatures.discard((0, 0))
        for span in members:
            tokens = token_attributes(span)
            span_in = tokens.get("gen_ai.usage.input_tokens", 0)
            span_out = tokens.get("gen_ai.usage.output_tokens", 0)
            all_input += span_in
            all_output += span_out
            if not is_canonical_inference(span) and (span_in, span_out) in canonical_signatures:
                duplicates.append(span.location)
            elif (
                not is_canonical_inference(span)
                and span_in == totals["input"]
                and span_out == totals["output"]
                and totals["input"] + totals["output"] > 0
            ):
                duplicates.append(span.location)
        ledgers[trace_id] = TraceLedger(
            trace_id=trace_id,
            canonical_spans=len(canonical),
            input_tokens=totals["input"],
            output_tokens=totals["output"],
            cache_read_tokens=totals["cache_read"],
            cache_write_tokens=totals["cache_write"],
            reasoning_tokens=totals["reasoning"],
            cost_usd=cost_total.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
            unpriced_spans=unpriced,
            all_spans_input_tokens=all_input,
            all_spans_output_tokens=all_output,
            duplicate_candidates=tuple(duplicates),
        )
    return ledgers, costs


def empty_ledger_snapshot() -> dict[str, Any]:
    return {"traces": [], "total_cost_usd": "0.00000000"}


def ledger_snapshot(
    ledgers: dict[str, TraceLedger], costs: dict[str, Decimal]
) -> dict[str, Any]:
    total = sum(costs.values(), Decimal("0")).quantize(
        MONEY_QUANT, rounding=ROUND_HALF_UP
    )
    return {
        "traces": [ledgers[key].to_dict() for key in sorted(ledgers)],
        "total_cost_usd": f"{total:.8f}",
        "priced_spans": len(costs),
    }


__all__ = [
    "TraceLedger",
    "build_ledgers",
    "empty_ledger_snapshot",
    "is_canonical_inference",
    "ledger_snapshot",
    "price_for",
    "span_cost",
    "token_attributes",
]
