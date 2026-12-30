"""GenAI conformance rule engine — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any

from .catalog import (
    ATTRIBUTE_TYPES,
    CANONICAL_TOKEN_OPERATIONS,
    CONTENT_ATTRIBUTES,
    DEPRECATED_SPANS,
    FORBIDDEN_AGENT_NAME_DEFAULTS,
    INPUT_MODALITY_CACHE_READ,
    INPUT_MODALITY_TOTAL,
    KNOWN_METRICS,
    OUTPUT_MODALITY_TOTAL,
    POSITIVE_ONLY_BOOLEANS,
    REMOVED_ATTRIBUTES,
    REMOVED_METRICS,
    TOKEN_ATTRIBUTES,
    USAGE_COUNTERS,
    WELL_KNOWN_FINISH_REASONS,
    WELL_KNOWN_MODALITIES,
    WELL_KNOWN_OPERATIONS,
    WELL_KNOWN_OUTPUT_TYPES,
    WELL_KNOWN_PROVIDERS,
    WELL_KNOWN_RESPONSE_STATUSES,
    WELL_KNOWN_SPANS,
    WELL_KNOWN_TOOL_TYPES,
)
from .ledger import build_ledgers, is_canonical_inference, token_attributes
from .model import Bundle, Finding, Policy, SpanRecord
from .parser import _is_error_status

RULES: tuple[dict[str, str], ...] = (
    {"id": "G001", "severity": "error", "title": "Missing gen_ai.operation.name"},
    {"id": "G002", "severity": "error", "title": "Missing gen_ai.provider.name on client inference"},
    {"id": "G003", "severity": "note", "title": "Custom gen_ai.operation.name"},
    {"id": "G004", "severity": "note", "title": "Custom gen_ai.provider.name"},
    {"id": "G005", "severity": "error", "title": "Removed or legacy GenAI attribute"},
    {"id": "G006", "severity": "error", "title": "Deprecated GenAI span name"},
    {"id": "G007", "severity": "warning", "title": "Unregistered gen_ai.* span name"},
    {"id": "G008", "severity": "error", "title": "Attribute AnyValue type mismatch"},
    {"id": "G009", "severity": "error", "title": "Missing error.type on error status"},
    {"id": "G010", "severity": "error", "title": "Positive-only boolean set to false"},
    {"id": "G011", "severity": "warning", "title": "High-cardinality or default gen_ai.agent.name"},
    {"id": "G012", "severity": "warning", "title": "Invalid well-known enum value"},
    {"id": "G013", "severity": "error", "title": "finish_reasons length mismatches choice.count"},
    {"id": "G014", "severity": "warning", "title": "Unknown finish reason"},
    {"id": "G015", "severity": "error", "title": "conversation.id derived from trace or span identity"},
    {"id": "G016", "severity": "error", "title": "Invalid GenAI span timing or causality"},
    {"id": "G017", "severity": "error", "title": "Nested root agent invocation"},
    {"id": "G101", "severity": "error", "title": "Input token subset conservation violated"},
    {"id": "G102", "severity": "error", "title": "Output token subset conservation violated"},
    {"id": "G103", "severity": "error", "title": "Cache-read token subset conservation violated"},
    {"id": "G104", "severity": "error", "title": "Cached response double-counts usage tokens"},
    {"id": "G105", "severity": "error", "title": "Invalid token counter type or sign"},
    {"id": "G106", "severity": "warning", "title": "Output tokens exceed request.max_tokens"},
    {"id": "G107", "severity": "warning", "title": "Trace-level token double-counting"},
    {"id": "G108", "severity": "note", "title": "Canonical inference span missing token usage"},
    {"id": "G109", "severity": "warning", "title": "Unpriced model in cost ledger"},
    {"id": "G201", "severity": "error", "title": "Inline content capture violates policy"},
    {"id": "G202", "severity": "error", "title": "Content attribute serialized as JSON string"},
    {"id": "G203", "severity": "error", "title": "Inline content and _ref both set"},
    {"id": "G204", "severity": "warning", "title": "Oversized inline content threatens OTLP envelope"},
    {"id": "G205", "severity": "error", "title": "Credential-shaped value in captured content"},
    {"id": "G206", "severity": "warning", "title": "_OTHER message part missing type_original"},
    {"id": "G301", "severity": "error", "title": "Dangling tool call reference"},
    {"id": "G302", "severity": "warning", "title": "execute_tool span missing identity"},
    {"id": "G303", "severity": "warning", "title": "Conversation identity drift within invocation"},
    {"id": "G401", "severity": "error", "title": "Removed GenAI metric name"},
    {"id": "G402", "severity": "warning", "title": "Unregistered gen_ai.* metric name"},
    {"id": "G403", "severity": "error", "title": "Usage metric missing gen_ai.token.modality"},
    {"id": "G404", "severity": "warning", "title": "Invalid gen_ai.token.modality value"},
)

RULE_INDEX: dict[str, dict[str, str]] = {entry["id"]: entry for entry in RULES}

_ENUM_RULES: dict[str, frozenset[str]] = {
    "gen_ai.output.type": WELL_KNOWN_OUTPUT_TYPES,
    "gen_ai.tool.type": WELL_KNOWN_TOOL_TYPES,
    "gen_ai.token.modality": WELL_KNOWN_MODALITIES,
    "gen_ai.response.status": WELL_KNOWN_RESPONSE_STATUSES,
    "gen_ai.request.reasoning.level": frozenset({"low", "medium", "high"}),
    "gen_ai.transfer.mode": frozenset({"return_to_caller", "pass_control"}),
    "gen_ai.request.service_tier": frozenset({"auto", "flex", "priority", "scale", "default"}),
    "gen_ai.request.stop_sequences": frozenset(),
}

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern)
    for pattern in (
        r"(?i)\bsk-[A-Za-z0-9_-]{20,}\b",
        r"\bAKIA[0-9A-Z]{16}\b",
        r"\bgh[pousr]_[A-Za-z0-9]{20,}\b",
        r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----",
        r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{24,}\b",
    )
)

_UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)
_HEX_ID_RE = re.compile(r"^[0-9a-f]{8,128}$", re.IGNORECASE)


def _finding(
    rule_id: str,
    location: str,
    message: str,
    evidence: dict[str, Any] | None = None,
    witness: str = "",
) -> Finding:
    entry = RULE_INDEX[rule_id]
    return Finding(
        rule_id=rule_id,
        severity=entry["severity"],
        location=location,
        message=message,
        evidence=_redact_evidence(evidence or {}),
        witness=witness,
    )


def _redact_evidence(evidence: dict[str, Any]) -> dict[str, Any]:
    """Keep evidence bounded and free of raw captured content."""
    clean: dict[str, Any] = {}
    for key, value in evidence.items():
        if isinstance(value, str):
            clean[key] = value[:240]
        elif isinstance(value, (int, float, bool)) or value is None:
            clean[key] = value
        elif isinstance(value, list):
            clean[key] = [_redact_scalar(item) for item in value[:12]]
        elif isinstance(value, dict):
            clean[key] = {str(k): _redact_scalar(v) for k, v in list(value.items())[:12]}
        else:
            clean[key] = str(value)[:240]
    return clean


def _redact_scalar(value: Any) -> Any:
    if isinstance(value, (str, bytes)):
        text = value.decode("utf-8", "replace") if isinstance(value, bytes) else value
        return text[:120]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    if isinstance(value, list):
        return [_redact_scalar(item) for item in value[:8]]
    if isinstance(value, dict):
        return {str(k): _redact_scalar(v) for k, v in list(value.items())[:8]}
    return str(value)[:120]


def _matches_attribute_type(value: Any, expected: str) -> bool:
    if expected == "any":
        return True
    if expected == "string":
        return isinstance(value, str)
    if expected == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "double":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "bool":
        return isinstance(value, bool)
    if expected == "string[]":
        return isinstance(value, list) and all(isinstance(v, str) for v in value)
    return True


def _content_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        out: list[str] = []
        for item in value[:32]:
            out.extend(_content_strings(item))
        return out
    if isinstance(value, dict):
        out: list[str] = []
        for sub in list(value.values())[:32]:
            out.extend(_content_strings(sub))
        return out
    return []


def _contains_secret(value: Any) -> bool:
    for text in _content_strings(value):
        for pattern in _SECRET_PATTERNS:
            if pattern.search(text):
                return True
    return False


def _traverse_parts(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        out = [value]
        for sub in value.values():
            out.extend(_traverse_parts(sub))
        return out
    if isinstance(value, list):
        out: list[dict[str, Any]] = []
        for sub in value:
            out.extend(_traverse_parts(sub))
        return out
    return []


def _span_rules(span: SpanRecord, policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    loc = span.location
    attrs = span.attributes
    kinds = span.attribute_types
    op = span.operation()
    name = span.name

    if name.startswith("gen_ai."):
        if name in DEPRECATED_SPANS:
            findings.append(
                _finding(
                    "G006",
                    loc,
                    f"span '{name}' is deprecated in v0.1.0",
                    {"span.name": name},
                    "deprecated-span",
                )
            )
        elif name not in WELL_KNOWN_SPANS:
            findings.append(
                _finding(
                    "G007",
                    loc,
                    f"span '{name}' is not registered in the v0.1.0 GenAI span registry",
                    {"span.name": name},
                )
            )
        if "gen_ai.operation.name" not in attrs:
            findings.append(
                _finding(
                    "G001",
                    loc,
                    "GenAI span missing required 'gen_ai.operation.name'",
                    {"span.name": name},
                    "missing-operation",
                )
            )
    if op and op not in WELL_KNOWN_OPERATIONS:
        findings.append(
            _finding(
                "G003",
                loc,
                f"custom operation name '{op}' is permitted but not well-known",
                {"gen_ai.operation.name": op},
            )
        )
    if name in {"gen_ai.client.inference", "gen_ai.client.embeddings"} or (
        op in CANONICAL_TOKEN_OPERATIONS and name.startswith("gen_ai.")
    ):
        if not isinstance(attrs.get("gen_ai.provider.name"), str):
            findings.append(
                _finding(
                    "G002",
                    loc,
                    "client inference span missing required 'gen_ai.provider.name'",
                    {"span.name": name, "gen_ai.operation.name": op},
                    "missing-provider",
                )
            )
    provider = attrs.get("gen_ai.provider.name")
    if isinstance(provider, str) and provider and provider not in WELL_KNOWN_PROVIDERS:
        findings.append(
            _finding(
                "G004",
                loc,
                f"custom provider name '{provider}' is permitted but not well-known",
                {"gen_ai.provider.name": provider},
            )
        )

    for key in attrs:
        if key in REMOVED_ATTRIBUTES:
            findings.append(
                _finding(
                    "G005",
                    loc,
                    f"attribute '{key}' is removed/legacy: {REMOVED_ATTRIBUTES[key]}",
                    {"key": key},
                    "removed-semconv",
                )
            )
        expected = ATTRIBUTE_TYPES.get(key)
        kind = kinds.get(key, "string")
        if expected is not None and not _matches_attribute_type(attrs[key], expected):
            findings.append(
                _finding(
                    "G008",
                    loc,
                    f"attribute '{key}' expected {expected} AnyValue but got {kind}",
                    {"key": key, "observed_type": kind, "expected_type": expected},
                    "type-mismatch",
                )
            )
        if expected == "double" and kind == "int":
            continue

    if _is_error_status(span.status_code):
        error_type = attrs.get("error.type")
        if not isinstance(error_type, str) or not error_type:
            findings.append(
                _finding(
                    "G009",
                    loc,
                    "error status without conditionally required 'error.type'",
                    {"status.code": span.status_code},
                    "missing-error-type",
                )
            )

    for key in POSITIVE_ONLY_BOOLEANS:
        if attrs.get(key) is False:
            findings.append(
                _finding(
                    "G010",
                    loc,
                    f"positive-only attribute '{key}' MUST NOT be set to false; leave it unset",
                    {"key": key, "value": False},
                    "false-positive-only",
                )
            )

    agent_name = attrs.get("gen_ai.agent.name")
    if isinstance(agent_name, str):
        lowered = agent_name.strip().lower()
        if lowered in FORBIDDEN_AGENT_NAME_DEFAULTS or len(agent_name) > 64:
            findings.append(
                _finding(
                    "G011",
                    loc,
                    f"'gen_ai.agent.name'={agent_name!r} is a framework default or high-cardinality name",
                    {"gen_ai.agent.name": agent_name[:64]},
                )
            )

    for key, allowed in _ENUM_RULES.items():
        value = attrs.get(key)
        if value is None or not allowed:
            continue
        if isinstance(value, str):
            if value not in allowed:
                findings.append(
                    _finding(
                        "G012",
                        loc,
                        f"'{key}' value '{value}' is not in the well-known value set",
                        {"key": key, "value": value, "allowed": sorted(allowed)},
                    )
                )
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, str) and item not in allowed:
                    findings.append(
                        _finding(
                            "G012",
                            loc,
                            f"'{key}' list value '{item}' is not in the well-known value set",
                            {"key": key, "value": item, "allowed": sorted(allowed)},
                        )
                    )

    choice_count = attrs.get("gen_ai.request.choice.count")
    finish_reasons = attrs.get("gen_ai.response.finish_reasons")
    if isinstance(choice_count, int) and not isinstance(choice_count, bool) and choice_count > 0:
        if isinstance(finish_reasons, list) and len(finish_reasons) != choice_count:
            findings.append(
                _finding(
                    "G013",
                    loc,
                    f"finish_reasons count {len(finish_reasons)} != choice.count {choice_count}",
                    {
                        "gen_ai.request.choice.count": choice_count,
                        "finish_reasons_count": len(finish_reasons),
                    },
                    "finish-reason-mismatch",
                )
            )
    if isinstance(finish_reasons, list):
        for reason in finish_reasons:
            if isinstance(reason, str) and reason not in WELL_KNOWN_FINISH_REASONS:
                findings.append(
                    _finding(
                        "G014",
                        loc,
                        f"unknown finish reason '{reason}'",
                        {"reason": reason},
                    )
                )

    conv_id = attrs.get("gen_ai.conversation.id")
    if isinstance(conv_id, str) and conv_id:
        norm = conv_id.lower().replace("-", "")
        trace_norm = span.trace_id.lower().replace("-", "")
        span_norm = span.span_id.lower().replace("-", "")
        if (trace_norm and norm == trace_norm) or (span_norm and norm == span_norm):
            findings.append(
                _finding(
                    "G015",
                    loc,
                    "'gen_ai.conversation.id' equals trace/span id; spec forbids using trace identifiers as fallback",
                    {"key": "gen_ai.conversation.id"},
                    "conversation-trace-fallback",
                )
            )

    findings.extend(_token_rules(span))
    findings.extend(_content_rules(span, policy))
    findings.extend(_tool_rules(span))
    return findings


def _token_rules(span: SpanRecord) -> list[Finding]:
    findings: list[Finding] = []
    loc = span.location
    attrs = span.attributes
    kinds = span.attribute_types
    cached = attrs.get("gen_ai.response.cached")
    for key, value in attrs.items():
        if key not in TOKEN_ATTRIBUTES:
            continue
        is_valid_int = isinstance(value, int) and not isinstance(value, bool) and value >= 0
        if not is_valid_int:
            findings.append(
                _finding(
                    "G105",
                    loc,
                    f"token attribute '{key}' must be a non-negative integer (AnyValue int)",
                    {"key": key, "observed_type": kinds.get(key, "unknown")},
                    "invalid-token-type",
                )
            )
        if cached is True:
            findings.append(
                _finding(
                    "G104",
                    loc,
                    f"'gen_ai.response.cached=true' but '{key}' double-counts tokens from the original call",
                    {"key": key, "gen_ai.response.cached": True},
                    "cache-double-count",
                )
            )
    tokens = token_attributes(span)
    if is_canonical_inference(span) and not tokens:
        findings.append(
            _finding(
                "G108",
                loc,
                "canonical inference span has no gen_ai.usage.* token attributes",
                {"gen_ai.operation.name": span.operation()},
                "missing-token-usage",
            )
        )
    if not tokens:
        return findings

    modality_in = sum(tokens.get(key, 0) for key in INPUT_MODALITY_TOTAL.values())
    modality_out = sum(tokens.get(key, 0) for key in OUTPUT_MODALITY_TOTAL.values())
    modality_cache = sum(tokens.get(key, 0) for key in INPUT_MODALITY_CACHE_READ.values())
    total_in = tokens.get("gen_ai.usage.input_tokens", 0)
    total_out = tokens.get("gen_ai.usage.output_tokens", 0)
    cache_read = tokens.get("gen_ai.usage.cache_read.input_tokens", 0)
    cache_write = tokens.get("gen_ai.usage.cache_write.input_tokens", 0)
    reasoning = tokens.get("gen_ai.usage.reasoning.output_tokens", 0)

    if "gen_ai.usage.input_tokens" in tokens:
        if total_in < modality_in:
            findings.append(
                _finding(
                    "G101",
                    loc,
                    f"input_tokens {total_in} < sum of modality input tokens {modality_in}",
                    {"total": total_in, "modality_sum": modality_in},
                    "token-subset-inversion",
                )
            )
        if cache_read > total_in or cache_write > total_in:
            findings.append(
                _finding(
                    "G101",
                    loc,
                    f"cache token counts exceed input_tokens {total_in}",
                    {
                        "input_tokens": total_in,
                        "cache_read": cache_read,
                        "cache_write": cache_write,
                    },
                    "token-subset-inversion",
                )
            )
    if "gen_ai.usage.output_tokens" in tokens and total_out < modality_out:
        findings.append(
            _finding(
                "G102",
                loc,
                f"output_tokens {total_out} < sum of modality output tokens {modality_out}",
                {"total": total_out, "modality_sum": modality_out},
                "token-subset-inversion",
            )
        )
    if "gen_ai.usage.output_tokens" in tokens and reasoning > total_out:
        findings.append(
            _finding(
                "G102",
                loc,
                f"reasoning output tokens {reasoning} exceed output_tokens {total_out}",
                {"reasoning": reasoning, "output_tokens": total_out},
                "token-subset-inversion",
            )
        )
    if "gen_ai.usage.cache_read.input_tokens" in tokens and cache_read < modality_cache:
        findings.append(
            _finding(
                "G103",
                loc,
                f"cache_read.input_tokens {cache_read} < sum of modality cache_read tokens {modality_cache}",
                {"total_cache_read": cache_read, "modality_sum": modality_cache},
                "token-subset-inversion",
            )
        )
    for modality, mod_key in INPUT_MODALITY_TOTAL.items():
        cache_key = INPUT_MODALITY_CACHE_READ[modality]
        if mod_key in tokens and cache_key in tokens and tokens[cache_key] > tokens[mod_key]:
            findings.append(
                _finding(
                    "G103",
                    loc,
                    f"'{cache_key}' exceeds '{mod_key}'",
                    {cache_key: tokens[cache_key], mod_key: tokens[mod_key]},
                    "token-subset-inversion",
                )
            )
    max_tokens = attrs.get("gen_ai.request.max_tokens")
    if (
        isinstance(max_tokens, int)
        and not isinstance(max_tokens, bool)
        and max_tokens >= 0
        and "gen_ai.usage.output_tokens" in tokens
        and total_out > max_tokens
    ):
        findings.append(
            _finding(
                "G106",
                loc,
                f"output_tokens {total_out} exceeds request.max_tokens {max_tokens}",
                {"output_tokens": total_out, "max_tokens": max_tokens},
            )
        )
    return findings


def _content_rules(span: SpanRecord, policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    loc = span.location
    attrs = span.attributes
    kinds = span.attribute_types
    capture = policy.capture_content.upper()

    for key in sorted(CONTENT_ATTRIBUTES):
        if key not in attrs:
            continue
        value = attrs[key]
        if capture == "NO_CONTENT" or capture == "EVENT_ONLY":
            findings.append(
                _finding(
                    "G201",
                    loc,
                    f"inline content '{key}' captured while policy is {capture}",
                    {"key": key, "policy": capture},
                    "content-capture-leak",
                )
            )
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith(("[", "{")):
                try:
                    json.loads(stripped)
                except json.JSONDecodeError:
                    pass
                else:
                    findings.append(
                        _finding(
                            "G202",
                            loc,
                            f"content '{key}' serialized as JSON string instead of AnyValue structure",
                            {"key": key, "observed_type": kinds.get(key, "string")},
                            "stringified-anyvalue",
                        )
                    )
        if f"{key}_ref" in attrs:
            findings.append(
                _finding(
                    "G203",
                    loc,
                    f"both inline content '{key}' and reference '{key}_ref' recorded",
                    {"key": key, "ref_key": f"{key}_ref"},
                    "content-ref-conflict",
                )
            )
        size = len(json.dumps(value, default=str, ensure_ascii=True))
        if size > policy.max_content_bytes:
            findings.append(
                _finding(
                    "G204",
                    loc,
                    f"content '{key}' size {size} bytes exceeds limit {policy.max_content_bytes}",
                    {"key": key, "bytes": size, "limit": policy.max_content_bytes},
                    "oversized-content",
                )
            )
        if _contains_secret(value):
            findings.append(
                _finding(
                    "G205",
                    loc,
                    f"content '{key}' contains a credential-shaped value (redacted)",
                    {"key": key, "detector": "credential-shape"},
                    "content-secret",
                )
            )

    for part in _traverse_parts(attrs):
        if part.get("type") == "_OTHER" and not part.get("type_original"):
            findings.append(
                _finding(
                    "G206",
                    loc,
                    "_OTHER message part missing required 'type_original'",
                    {"key": "type_original"},
                )
            )
    return findings


def _tool_rules(span: SpanRecord) -> list[Finding]:
    findings: list[Finding] = []
    if span.name == "gen_ai.execute_tool" or span.operation() == "execute_tool":
        if not isinstance(span.attributes.get("gen_ai.tool.name"), str) or not isinstance(
            span.attributes.get("gen_ai.tool.call.id"), str
        ):
            findings.append(
                _finding(
                    "G302",
                    span.location,
                    "execute_tool span missing 'gen_ai.tool.name' or 'gen_ai.tool.call.id'",
                    {
                        "has_name": isinstance(span.attributes.get("gen_ai.tool.name"), str),
                        "has_call_id": isinstance(span.attributes.get("gen_ai.tool.call.id"), str),
                    },
                    "tool-identity-missing",
                )
            )
    return findings


def _cross_span_rules(bundle: Bundle, policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    by_trace: dict[str, list[SpanRecord]] = defaultdict(list)
    for span in bundle.spans:
        by_trace[span.trace_id].append(span)

    for trace_id, members in by_trace.items():
        by_id = {span.span_id: span for span in members if span.span_id}
        for span in members:
            if span.operation() == "invoke_agent" and span.attributes.get(
                "gen_ai.agent.invocation.root"
            ) is True:
                parent = by_id.get(span.parent_span_id)
                if parent is not None and (
                    parent.name.startswith("gen_ai.") or parent.operation() == "invoke_agent"
                ):
                    findings.append(
                        _finding(
                            "G017",
                            span.location,
                            "'gen_ai.agent.invocation.root=true' on a nested agent invocation",
                            {"parent": parent.location},
                            "nested-root-invocation",
                        )
                    )
            parent = by_id.get(span.parent_span_id)
            if parent is not None and parent.start_unix_nano is not None and span.start_unix_nano is not None:
                if span.start_unix_nano < parent.start_unix_nano:
                    findings.append(
                        _finding(
                            "G016",
                            span.location,
                            "child span starts before parent span",
                            {
                                "child_start": span.start_unix_nano,
                                "parent_start": parent.start_unix_nano,
                            },
                            "causality-inversion",
                        )
                    )
            if span.start_unix_nano is not None and span.end_unix_nano is not None:
                duration = span.end_unix_nano - span.start_unix_nano
                if duration < 0:
                    findings.append(
                        _finding(
                            "G016",
                            span.location,
                            "span end time precedes start time",
                            {"duration_ns": duration},
                        )
                    )
                ttfc = span.attributes.get("gen_ai.response.time_to_first_chunk")
                if (
                    isinstance(ttfc, (int, float))
                    and not isinstance(ttfc, bool)
                    and ttfc >= 0
                    and duration >= 0
                    and ttfc > (duration / 1_000_000_000) + 0.001
                ):
                    findings.append(
                        _finding(
                            "G016",
                            span.location,
                            "time_to_first_chunk exceeds span duration",
                            {
                                "time_to_first_chunk_s": ttfc,
                                "duration_s": round(duration / 1_000_000_000, 6),
                            },
                        )
                    )

        tool_call_ids = {
            span.attributes.get("gen_ai.tool.call.id")
            for span in members
            if span.name == "gen_ai.execute_tool" or span.operation() == "execute_tool"
        }
        tool_call_ids.discard(None)
        for span in members:
            for key in ("gen_ai.input.messages", "gen_ai.output.messages"):
                for part in _traverse_parts(span.attributes.get(key)):
                    call_id = part.get("id")
                    if part.get("type") in {"tool_call", "tool_call_response"} and isinstance(
                        call_id, str
                    ):
                        if call_id not in tool_call_ids:
                            findings.append(
                                _finding(
                                    "G301",
                                    span.location,
                                    f"tool call id {call_id!r} has no matching execute_tool span in trace",
                                    {"attribute": key, "tool.call.id": call_id[:64]},
                                    "dangling-tool-call",
                                )
                            )

        invocations = [span for span in members if span.operation() == "invoke_agent"]
        if len(invocations) == 1:
            root = invocations[0]
            subtree_ids = {root.span_id}
            changed = True
            while changed:
                changed = False
                for span in members:
                    if span.parent_span_id in subtree_ids and span.span_id not in subtree_ids:
                        subtree_ids.add(span.span_id)
                        changed = True
            conv_ids = {
                span.attributes["gen_ai.conversation.id"]
                for span in members
                if span.span_id in subtree_ids
                and isinstance(span.attributes.get("gen_ai.conversation.id"), str)
                and span.attributes.get("gen_ai.conversation.id")
            }
            if len(conv_ids) > 1:
                findings.append(
                    _finding(
                        "G303",
                        root.location,
                        f"multiple conversation ids ({len(conv_ids)}) within one agent invocation",
                        {"distinct_ids": len(conv_ids)},
                    )
                )

        ledgers, costs = build_ledgers(bundle.spans, policy.pricing)
        ledger = ledgers.get(trace_id)
        if ledger is not None:
            duplicated = bool(ledger.duplicate_candidates)
            over_count = (
                ledger.canonical_spans > 0
                and ledger.all_spans_input_tokens + ledger.all_spans_output_tokens
                > (ledger.input_tokens + ledger.output_tokens) * 2
            )
            if duplicated or over_count:
                findings.append(
                    _finding(
                        "G107",
                        f"{trace_id}:ledger",
                        "non-canonical span repeats canonical inference token usage; "
                        "naive all-span summation double-counts tokens",
                        {
                            "canonical_input": ledger.input_tokens,
                            "canonical_output": ledger.output_tokens,
                            "all_spans_input": ledger.all_spans_input_tokens,
                            "all_spans_output": ledger.all_spans_output_tokens,
                            "duplicate_candidates": list(ledger.duplicate_candidates[:4]),
                        },
                        "trace-double-count",
                    )
                )
            for span in members:
                if is_canonical_inference(span) and policy.pricing:
                    if span.location not in costs:
                        findings.append(
                            _finding(
                                "G109",
                                span.location,
                                "no pricing entry covers this provider/model in --pricing",
                                {
                                    "gen_ai.provider.name": span.attributes.get(
                                        "gen_ai.provider.name", ""
                                    ),
                                    "gen_ai.request.model": span.attributes.get(
                                        "gen_ai.request.model", ""
                                    ),
                                },
                            )
                        )
    return findings


def _metric_rules(bundle: Bundle) -> list[Finding]:
    findings: list[Finding] = []
    for metric in bundle.metrics:
        loc = metric.location
        if metric.name in REMOVED_METRICS:
            findings.append(
                _finding(
                    "G401",
                    loc,
                    f"metric '{metric.name}' removed in v0.1.0: {REMOVED_METRICS[metric.name]}",
                    {"metric.name": metric.name},
                    "removed-metric",
                )
            )
        elif metric.name.startswith("gen_ai.") and metric.name not in KNOWN_METRICS:
            findings.append(
                _finding(
                    "G402",
                    loc,
                    f"metric '{metric.name}' is not registered in the v0.1.0 GenAI metrics registry",
                    {"metric.name": metric.name},
                )
            )
        if metric.name in USAGE_COUNTERS and metric.name != "gen_ai.client.inference.usage.reasoning.output_tokens":
            if not metric.attribute_sets:
                findings.append(
                    _finding(
                        "G403",
                        loc,
                        "usage counter has no datapoints with gen_ai.token.modality",
                        {"metric.name": metric.name},
                    )
                )
            for index, attrs in enumerate(metric.attribute_sets):
                modality = attrs.get("gen_ai.token.modality")
                if "gen_ai.token.modality" not in attrs:
                    findings.append(
                        _finding(
                            "G403",
                            f"{loc}[{index}]",
                            "usage counter datapoint missing required 'gen_ai.token.modality'",
                            {"metric.name": metric.name},
                            "missing-modality",
                        )
                    )
                elif isinstance(modality, str) and modality not in WELL_KNOWN_MODALITIES:
                    findings.append(
                        _finding(
                            "G404",
                            f"{loc}[{index}]",
                            f"invalid gen_ai.token.modality '{modality}'",
                            {"gen_ai.token.modality": modality},
                        )
                    )
    return findings


def evaluate(bundle: Bundle, policy: Policy) -> list[Finding]:
    """Run all rules and return deterministic, sorted findings."""
    findings: list[Finding] = []
    for span in bundle.spans:
        findings.extend(_span_rules(span, policy))
    findings.extend(_cross_span_rules(bundle, policy))
    findings.extend(_metric_rules(bundle))
    findings.sort(key=lambda item: (item.rule_id, item.location, item.message))
    return findings


def summarize(findings: list[Finding]) -> dict[str, int]:
    counts = {"error": 0, "warning": 0, "note": 0}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    return counts


__all__ = ["RULES", "RULE_INDEX", "evaluate", "summarize"]
