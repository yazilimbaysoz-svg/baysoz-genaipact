"""Data model for Baysöz Labs <baysozlabs@proton.me> GenAI conformance oracle."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SEVERITY_ORDER: dict[str, int] = {"error": 0, "warning": 1, "note": 2}


@dataclass(frozen=True, slots=True)
class Finding:
    """Single deterministic conformance finding."""

    rule_id: str
    severity: str
    location: str
    message: str
    evidence: dict[str, Any] = field(default_factory=dict)
    witness: str = ""

    def fingerprint(self) -> str:
        import hashlib
        import json

        payload = json.dumps(
            [self.rule_id, self.location, self.message],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True, slots=True)
class SpanRecord:
    """Normalized OTLP span with AnyValue type provenance preserved."""

    source: str
    index: int
    trace_id: str
    span_id: str
    parent_span_id: str
    name: str
    attributes: dict[str, Any] = field(default_factory=dict)
    attribute_types: dict[str, str] = field(default_factory=dict)
    status_code: str = ""
    start_unix_nano: int | None = None
    end_unix_nano: int | None = None
    service_name: str = ""
    events: tuple[dict[str, Any], ...] = ()

    @property
    def location(self) -> str:
        suffix = self.span_id or f"index-{self.index}"
        return f"{self.source}:{self.trace_id or 'no-trace'}:{suffix}"

    def operation(self) -> str:
        value = self.attributes.get("gen_ai.operation.name")
        return value if isinstance(value, str) else ""

    def is_genai(self) -> bool:
        return self.name.startswith("gen_ai.") or self.operation().startswith("gen_ai.")


@dataclass(frozen=True, slots=True)
class MetricRecord:
    """Normalized OTLP metric with datapoint attribute sets."""

    source: str
    index: int
    name: str
    attribute_sets: tuple[dict[str, Any], ...] = ()
    data_kind: str = ""

    @property
    def location(self) -> str:
        return f"{self.source}:metric-{self.index}:{self.name}"


@dataclass(frozen=True, slots=True)
class Policy:
    """Deterministic gate configuration."""

    capture_content: str = "NO_CONTENT"
    max_content_bytes: int = 8192
    pricing: dict[str, dict[str, float]] = field(default_factory=dict)
    fail_on: str = "warning"


@dataclass(frozen=True, slots=True)
class Bundle:
    """Parsed scan payload."""

    spans: tuple[SpanRecord, ...]
    metrics: tuple[MetricRecord, ...]
    sources: tuple[str, ...]
