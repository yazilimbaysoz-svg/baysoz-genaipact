"""Offline OTLP JSON parser — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .model import Bundle, MetricRecord, SpanRecord


class ParseError(ValueError):
    """Raised when an input cannot be parsed as OTLP/GenAI telemetry JSON."""


_ANY_VALUE_KEYS = frozenset(
    {
        "stringValue",
        "intValue",
        "doubleValue",
        "boolValue",
        "arrayValue",
        "kvlistValue",
        "bytesValue",
    }
)


def _decode_any_value(value: Any, depth: int = 0) -> tuple[Any, str]:
    if depth > 24:
        raise ParseError("AnyValue nesting exceeds safe depth of 24")
    if isinstance(value, dict):
        keys = value.keys() & _ANY_VALUE_KEYS
        if len(keys) == 1:
            kind = next(iter(keys))
            inner = value[kind]
            if kind == "stringValue":
                if not isinstance(inner, str):
                    raise ParseError("stringValue must be a string")
                return inner, "string"
            if kind == "intValue":
                if isinstance(inner, bool):
                    raise ParseError("intValue must be an integer, not bool")
                try:
                    return int(inner), "int"
                except (TypeError, ValueError) as exc:
                    raise ParseError("intValue must be integer-encoded") from exc
            if kind == "doubleValue":
                if isinstance(inner, bool):
                    raise ParseError("doubleValue must be a number, not bool")
                try:
                    return float(inner), "double"
                except (TypeError, ValueError) as exc:
                    raise ParseError("doubleValue must be numeric") from exc
            if kind == "boolValue":
                if not isinstance(inner, bool):
                    raise ParseError("boolValue must be a boolean")
                return inner, "bool"
            if kind == "bytesValue":
                if not isinstance(inner, str):
                    raise ParseError("bytesValue must be a base64 string")
                return inner, "bytes"
            if kind == "arrayValue":
                if not isinstance(inner, dict):
                    raise ParseError("arrayValue must be an object")
                items = inner.get("values", [])
                if not isinstance(items, list):
                    raise ParseError("arrayValue.values must be a list")
                decoded = [_decode_any_value(item, depth + 1)[0] for item in items]
                return decoded, "array"
            if kind == "kvlistValue":
                if not isinstance(inner, dict):
                    raise ParseError("kvlistValue must be an object")
                pairs = inner.get("values", [])
                if not isinstance(pairs, list):
                    raise ParseError("kvlistValue.values must be a list")
                mapped: dict[str, Any] = {}
                for pair in pairs:
                    if not isinstance(pair, dict) or not isinstance(pair.get("key"), str):
                        raise ParseError("kvlistValue entry must have a string key")
                    mapped[pair["key"]] = _decode_any_value(
                        pair.get("value"), depth + 1
                    )[0]
                return mapped, "kvlist"
        if not keys and not ("key" in value and "value" in value):
            return value, "kvlist"
    if isinstance(value, bool):
        return value, "bool"
    if isinstance(value, int):
        return value, "int"
    if isinstance(value, float):
        return value, "double"
    if isinstance(value, str):
        return value, "string"
    if isinstance(value, list):
        return [_decode_any_value(item, depth + 1)[0] for item in value], "array"
    if value is None:
        return None, "empty"
    return value, "kvlist"


def _attribute_pairs(raw: Any) -> list[tuple[str, Any, str]]:
    if raw is None:
        return []
    if isinstance(raw, dict):
        return [(key, *_decode_any_value(val)) for key, val in raw.items()]
    if isinstance(raw, list):
        pairs: list[tuple[str, Any, str]] = []
        for item in raw:
            if not isinstance(item, dict) or not isinstance(item.get("key"), str):
                raise ParseError("attribute entry must be an object with a string key")
            value, kind = _decode_any_value(item.get("value"))
            pairs.append((item["key"], value, kind))
        return pairs
    raise ParseError("attributes must be a list or an object")


def _attributes(raw: Any) -> tuple[dict[str, Any], dict[str, str]]:
    values: dict[str, Any] = {}
    kinds: dict[str, str] = {}
    for key, value, kind in _attribute_pairs(raw):
        values[key] = value
        kinds[key] = kind
    return values, kinds


def _nano(raw: Any) -> int | None:
    if raw is None:
        return None
    if isinstance(raw, bool):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _status_code(raw: Any) -> str:
    if isinstance(raw, str):
        return raw
    if isinstance(raw, dict):
        code = raw.get("code")
        if isinstance(code, str):
            return code
        if code == 2:
            return "STATUS_CODE_ERROR"
    if raw == 2:
        return "STATUS_CODE_ERROR"
    return ""


def _is_error_status(code: str) -> bool:
    return code.upper().endswith("ERROR") or code == "2"


def _events(raw: Any) -> tuple[dict[str, Any], ...]:
    if not isinstance(raw, list):
        return ()
    result: list[dict[str, Any]] = []
    for event in raw:
        if not isinstance(event, dict):
            continue
        attrs, _ = _attributes(event.get("attributes"))
        result.append(
            {
                "name": event.get("name", ""),
                "attributes": attrs,
                "time_unix_nano": _nano(event.get("timeUnixNano")),
            }
        )
    return tuple(result)


def _parse_document(doc: Any, source: str, out_spans: list[SpanRecord], out_metrics: list[MetricRecord]) -> None:
    if isinstance(doc, list):
        for idx, entry in enumerate(doc):
            _parse_document(entry, f"{source}[{idx}]", out_spans, out_metrics)
        return
    if not isinstance(doc, dict):
        raise ParseError(f"{source}: root must be an object or array of objects")
    if not any(key in doc for key in ("resourceSpans", "spans", "resourceMetrics", "metrics")):
        raise ParseError(f"{source}: no resourceSpans, spans, resourceMetrics, or metrics key")

    resource_spans = doc.get("resourceSpans", [])
    if not isinstance(resource_spans, list):
        raise ParseError("resourceSpans must be an array")
    for rs in resource_spans:
        if not isinstance(rs, dict):
            continue
        res_attrs, _ = _attributes(rs.get("resource", {}).get("attributes"))
        service = res_attrs.get("service.name", "")
        service_name = service if isinstance(service, str) else ""
        scope_spans = rs.get("scopeSpans", [])
        if not isinstance(scope_spans, list):
            scope_spans = []
        for scope in scope_spans:
            if not isinstance(scope, dict):
                continue
            spans = scope.get("spans", [])
            if not isinstance(spans, list):
                raise ParseError("scopeSpans.spans must be an array")
            for span in spans:
                if not isinstance(span, dict):
                    continue
                attrs, kinds = _attributes(span.get("attributes"))
                out_spans.append(
                    SpanRecord(
                        source=source,
                        index=len(out_spans),
                        trace_id=str(span.get("traceId", "") or ""),
                        span_id=str(span.get("spanId", "") or ""),
                        parent_span_id=str(span.get("parentSpanId", "") or ""),
                        name=str(span.get("name", "") or ""),
                        attributes=attrs,
                        attribute_types=kinds,
                        status_code=_status_code(span.get("status")),
                        start_unix_nano=_nano(span.get("startTimeUnixNano")),
                        end_unix_nano=_nano(span.get("endTimeUnixNano")),
                        service_name=service_name,
                        events=_events(span.get("events")),
                    )
                )

    flat_spans = doc.get("spans", [])
    if isinstance(flat_spans, list):
        for span in flat_spans:
            if not isinstance(span, dict):
                continue
            attrs, kinds = _attributes(span.get("attributes"))
            res_attrs, _ = _attributes(span.get("resource", {}).get("attributes"))
            service = res_attrs.get("service.name", "")
            out_spans.append(
                SpanRecord(
                    source=source,
                    index=len(out_spans),
                    trace_id=str(span.get("traceId", "") or ""),
                    span_id=str(span.get("spanId", "") or ""),
                    parent_span_id=str(span.get("parentSpanId", "") or ""),
                    name=str(span.get("name", "") or ""),
                    attributes=attrs,
                    attribute_types=kinds,
                    status_code=_status_code(span.get("status")),
                    start_unix_nano=_nano(span.get("startTimeUnixNano")),
                    end_unix_nano=_nano(span.get("endTimeUnixNano")),
                    service_name=service if isinstance(service, str) else "",
                    events=_events(span.get("events")),
                )
            )

    resource_metrics = doc.get("resourceMetrics", [])
    if isinstance(resource_metrics, list):
        for rm in resource_metrics:
            if not isinstance(rm, dict):
                continue
            for scope in rm.get("scopeMetrics", []) or []:
                if not isinstance(scope, dict):
                    continue
                for metric in scope.get("metrics", []) or []:
                    if isinstance(metric, dict):
                        _parse_metric(metric, source, out_metrics)

    for metric in doc.get("metrics", []) or []:
        if isinstance(metric, dict):
            _parse_metric(metric, source, out_metrics)


def _parse_metric(metric: dict[str, Any], source: str, out: list[MetricRecord]) -> None:
    name = str(metric.get("name", "") or "")
    data_kind = ""
    datapoints: list[Any] = []
    for kind in ("sum", "gauge", "histogram", "exponentialHistogram", "summary"):
        payload = metric.get(kind)
        if isinstance(payload, dict):
            data_kind = kind
            points = payload.get("dataPoints", [])
            if isinstance(points, list):
                datapoints = points
            break
    sets: list[dict[str, Any]] = []
    for point in datapoints:
        if isinstance(point, dict):
            attrs, _ = _attributes(point.get("attributes"))
            sets.append(attrs)
    out.append(
        MetricRecord(
            source=source,
            index=len(out),
            name=name,
            attribute_sets=tuple(sets),
            data_kind=data_kind,
        )
    )


def load_bundle(paths: list[str]) -> Bundle:
    """Load one or more OTLP JSON documents into a normalized bundle."""
    spans: list[SpanRecord] = []
    metrics: list[MetricRecord] = []
    sources: list[str] = []
    for raw_path in paths:
        path = Path(raw_path)
        source = path.name
        sources.append(source)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ParseError(f"{source}: cannot read file: {exc.strerror}") from exc
        except UnicodeDecodeError as exc:
            raise ParseError(f"{source}: input is not UTF-8") from exc
        try:
            doc = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ParseError(f"{source}: invalid JSON at line {exc.lineno}: {exc.msg}") from exc
        _parse_document(doc, source, spans, metrics)
    return Bundle(
        spans=tuple(spans),
        metrics=tuple(metrics),
        sources=tuple(sources),
    )


def bundle_from_json_documents(documents: list[Any], source: str = "inline.json") -> Bundle:
    """Build a bundle from already-parsed Python objects (used by witness tooling)."""
    spans: list[SpanRecord] = []
    metrics: list[MetricRecord] = []
    for doc in documents:
        _parse_document(doc, source, spans, metrics)
    return Bundle(spans=tuple(spans), metrics=tuple(metrics), sources=(source,))


__all__ = ["ParseError", "bundle_from_json_documents", "load_bundle", "_is_error_status"]
