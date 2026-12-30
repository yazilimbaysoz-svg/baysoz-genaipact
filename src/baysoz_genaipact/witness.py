"""Deterministic adversarial witness generator — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def av(value: Any) -> dict[str, Any]:
    """Encode a Python value as an OTLP AnyValue object."""
    if isinstance(value, bool):
        return {"boolValue": value}
    if isinstance(value, int):
        return {"intValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    if isinstance(value, str):
        return {"stringValue": value}
    if isinstance(value, list):
        return {"arrayValue": {"values": [av(item) for item in value]}}
    if isinstance(value, dict):
        return {
            "kvlistValue": {
                "values": [{"key": key, "value": av(sub)} for key, sub in value.items()]
            }
        }
    return {"stringValue": str(value)}


def attrs(mapping: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"key": key, "value": av(value)} for key, value in mapping.items()]


def span(
    name: str,
    span_id: str,
    trace_id: str = "4bf92f3577b34da6a3ce929d0e0e4736",
    parent: str = "",
    attributes: dict[str, Any] | None = None,
    status: str = "STATUS_CODE_OK",
    start: int = 1_700_000_000_000_000_000,
    end: int = 1_700_000_000_001_000_000,
) -> dict[str, Any]:
    return {
        "traceId": trace_id,
        "spanId": span_id,
        "parentSpanId": parent,
        "name": name,
        "startTimeUnixNano": str(start),
        "endTimeUnixNano": str(end),
        "status": {"code": status},
        "attributes": attrs(attributes or {}),
    }


def document(spans: list[dict[str, Any]], metrics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "resourceSpans": [
            {
                "resource": {"attributes": attrs({"service.name": "genai-gateway"})},
                "scopeSpans": [{"scope": {"name": "baysoz-witness"}, "spans": spans}],
            }
        ]
    }
    if metrics:
        payload["resourceMetrics"] = [
            {
                "scopeMetrics": [{"scope": {"name": "baysoz-witness"}, "metrics": metrics}]
            }
        ]
    return payload


def _clean_attributes() -> dict[str, Any]:
    return {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": "openai",
        "gen_ai.request.model": "gpt-4o-mini",
        "gen_ai.response.model": "gpt-4o-mini-2024-07-18",
        "gen_ai.conversation.id": "conv_5j66UpCpwteGg4YSxUnt7lPY",
        "gen_ai.usage.input_tokens": 300,
        "gen_ai.usage.output_tokens": 180,
        "gen_ai.usage.cache_read.input_tokens": 40,
        "gen_ai.usage.text.input_tokens": 100,
        "gen_ai.usage.image.input_tokens": 200,
        "gen_ai.usage.text.cache_read.input_tokens": 40,
        "gen_ai.usage.reasoning.output_tokens": 50,
        "gen_ai.usage.text.output_tokens": 180,
        "gen_ai.request.choice.count": 1,
        "gen_ai.response.finish_reasons": ["stop"],
    }


def _clean() -> dict[str, Any]:
    return document(
        [
            span("gen_ai.client.inference", "0000000000000001", attributes=_clean_attributes()),
        ]
    )


def _cache_double_count() -> dict[str, Any]:
    attributes = _clean_attributes()
    attributes["gen_ai.response.cached"] = True
    return document([span("gen_ai.client.inference", "0000000000000001", attributes=attributes)])


def _token_subset_inversion() -> dict[str, Any]:
    attributes = _clean_attributes()
    attributes["gen_ai.usage.input_tokens"] = 50
    attributes["gen_ai.usage.output_tokens"] = 60
    attributes["gen_ai.usage.cache_read.input_tokens"] = 10
    attributes["gen_ai.usage.reasoning.output_tokens"] = 90
    return document([span("gen_ai.client.inference", "0000000000000001", attributes=attributes)])


def _content_capture_leak() -> dict[str, Any]:
    attributes = _clean_attributes()
    attributes["gen_ai.input.messages"] = json.dumps(
        [
            {
                "role": "user",
                "parts": [{"type": "text", "content": "token sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4"}],
            }
        ]
    )
    attributes["gen_ai.input.messages_ref"] = "s3://telemetry-bucket/inputs.json"
    attributes["gen_ai.output.messages"] = [
        {"role": "assistant", "parts": [{"type": "_OTHER", "content": "x" * 9000}]}
    ]
    return document([span("gen_ai.client.inference", "0000000000000001", attributes=attributes)])


def _conversation_trace_fallback() -> dict[str, Any]:
    attributes = _clean_attributes()
    attributes["gen_ai.conversation.id"] = "4bf92f3577b34da6a3ce929d0e0e4736"
    return document([span("gen_ai.client.inference", "0000000000000001", attributes=attributes)])


def _trace_double_count() -> dict[str, Any]:
    attributes = _clean_attributes()
    agent = dict(attributes)
    agent["gen_ai.operation.name"] = "invoke_agent"
    return document(
        [
            span("gen_ai.invoke_agent.internal", "0000000000000001", attributes=agent),
            span(
                "gen_ai.client.inference",
                "0000000000000002",
                parent="0000000000000001",
                attributes=attributes,
            ),
            span(
                "gen_ai.client.inference",
                "0000000000000003",
                parent="0000000000000001",
                attributes=attributes,
            ),
        ]
    )


def _removed_semconv() -> dict[str, Any]:
    attributes = _clean_attributes()
    attributes["gen_ai.system"] = "openai"
    attributes["gen_ai.workflow.name"] = "legacy"
    attributes["gen_ai.usage.prompt_tokens"] = 300
    return document(
        [span("gen_ai.retrieval.client", "0000000000000001", attributes=attributes)],
        metrics=[
            {
                "name": "gen_ai.client.token.usage",
                "sum": {"dataPoints": [{"attributes": attrs({"gen_ai.token.modality": "text"})}]},
            }
        ],
    )


def _dangling_tool_call() -> dict[str, Any]:
    attributes = _clean_attributes()
    attributes["gen_ai.input.messages"] = [
        {
            "role": "assistant",
            "parts": [
                {
                    "type": "tool_call",
                    "id": "call_missing_0000000000001",
                    "name": "lookup",
                    "arguments": {"query": "status"},
                }
            ],
        }
    ]
    return document(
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
                attributes=attributes,
            ),
            span(
                "gen_ai.execute_tool",
                "0000000000000003",
                parent="0000000000000001",
                attributes={"gen_ai.operation.name": "execute_tool", "gen_ai.tool.type": "function"},
            ),
        ]
    )


def _type_and_causality() -> dict[str, Any]:
    attributes = _clean_attributes()
    attributes["gen_ai.usage.input_tokens"] = "300"
    attributes["gen_ai.usage.output_tokens"] = -5
    attributes["gen_ai.request.choice.count"] = 3
    attributes["gen_ai.response.finish_reasons"] = ["stop", "hallucinated_reason"]
    attributes["gen_ai.response.cached"] = False
    attributes["gen_ai.response.time_to_first_chunk"] = 9.5
    return document(
        [
            span(
                "gen_ai.invoke_agent.internal",
                "0000000000000001",
                attributes={"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.invocation.root": True},
                start=1_700_000_000_000_000_000,
                end=1_700_000_000_001_000_000,
            ),
            span(
                "gen_ai.client.inference",
                "0000000000000002",
                parent="0000000000000001",
                attributes=attributes,
                status="STATUS_CODE_ERROR",
                start=1_699_999_999_999_000_000,
                end=1_700_000_000_000_500_000,
            ),
        ]
    )


def _metrics_modality() -> dict[str, Any]:
    return document(
        [],
        metrics=[
            {
                "name": "gen_ai.client.inference.usage.input_tokens",
                "sum": {
                    "dataPoints": [
                        {"attributes": attrs({"gen_ai.token.modality": "holographic"})},
                        {"attributes": attrs({})},
                    ]
                },
            },
            {
                "name": "gen_ai.client.token.usage",
                "histogram": {"dataPoints": [{"attributes": []}]},
            },
        ],
    )


WITNESSES: dict[str, Any] = {
    "clean": _clean,
    "cache-double-count": _cache_double_count,
    "token-subset-inversion": _token_subset_inversion,
    "content-capture-leak": _content_capture_leak,
    "conversation-trace-fallback": _conversation_trace_fallback,
    "trace-double-count": _trace_double_count,
    "removed-semconv": _removed_semconv,
    "dangling-tool-call": _dangling_tool_call,
    "type-and-causality": _type_and_causality,
    "metrics-modality": _metrics_modality,
}


def witness_names() -> tuple[str, ...]:
    return tuple(sorted(WITNESSES))


def witness_document(kind: str) -> dict[str, Any]:
    if kind not in WITNESSES:
        raise ValueError(f"unknown witness kind '{kind}'; choose from: {', '.join(witness_names())}")
    return WITNESSES[kind]()


def _serialize_witness(doc: dict[str, Any]) -> str:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def witness_digest(kind: str) -> str:
    """Deterministic SHA-256 digest of the exact bytes written for a witness."""
    return hashlib.sha256(_serialize_witness(witness_document(kind)).encode("utf-8")).hexdigest()


def write_witness(kind: str, target: str) -> dict[str, str]:
    """Write a deterministic witness document to disk and return its metadata."""
    text = _serialize_witness(witness_document(kind))
    path = Path(target)
    path.write_text(text, encoding="utf-8")
    return {"kind": kind, "path": str(path), "sha256": witness_digest(kind)}


__all__ = [
    "WITNESSES",
    "av",
    "attrs",
    "document",
    "span",
    "witness_digest",
    "witness_document",
    "witness_names",
    "write_witness",
]
