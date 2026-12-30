"""OTLP parser tests — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import json

import pytest

from baysoz_genaipact.parser import ParseError, bundle_from_json_documents, load_bundle
from baysoz_genaipact.witness import av, attrs, document, span, witness_document


def test_decode_all_anyvalue_kinds():
    doc = document(
        [
            span(
                "gen_ai.client.inference",
                "0000000000000001",
                attributes={
                    "gen_ai.operation.name": "chat",
                    "gen_ai.provider.name": "openai",
                    "gen_ai.request.temperature": 0.2,
                    "gen_ai.request.stream": True,
                    "gen_ai.request.stop_sequences": ["STOP", "END"],
                    "gen_ai.input.messages": [{"role": "user", "parts": [{"type": "text"}]}],
                    "gen_ai.usage.input_tokens": 12,
                },
            )
        ]
    )
    bundle = bundle_from_json_documents([doc])
    assert len(bundle.spans) == 1
    record = bundle.spans[0]
    assert record.attributes["gen_ai.request.temperature"] == 0.2
    assert record.attribute_types["gen_ai.request.temperature"] == "double"
    assert record.attribute_types["gen_ai.usage.input_tokens"] == "int"
    assert record.attributes["gen_ai.request.stream"] is True
    assert record.attributes["gen_ai.request.stop_sequences"] == ["STOP", "END"]
    assert record.attributes["gen_ai.input.messages"][0]["role"] == "user"
    assert record.service_name == "genai-gateway"


def test_flat_spans_and_plain_values():
    doc = {
        "spans": [
            {
                "traceId": "aa" * 16,
                "spanId": "bb" * 8,
                "name": "gen_ai.client.inference",
                "attributes": {"gen_ai.operation.name": "chat", "gen_ai.usage.input_tokens": 7},
                "status": {"code": 2},
            }
        ]
    }
    bundle = bundle_from_json_documents([doc])
    assert len(bundle.spans) == 1
    assert bundle.spans[0].status_code == "STATUS_CODE_ERROR"
    assert bundle.spans[0].attributes["gen_ai.usage.input_tokens"] == 7


def test_metrics_parsing():
    doc = document(
        [],
        metrics=[
            {
                "name": "gen_ai.client.inference.usage.input_tokens",
                "sum": {
                    "dataPoints": [
                        {"attributes": attrs({"gen_ai.token.modality": "text"})},
                    ]
                },
            }
        ],
    )
    bundle = bundle_from_json_documents([doc])
    assert len(bundle.metrics) == 1
    assert bundle.metrics[0].data_kind == "sum"
    assert bundle.metrics[0].attribute_sets[0]["gen_ai.token.modality"] == "text"


def test_load_bundle_from_disk(tmp_path):
    path = tmp_path / "trace.json"
    path.write_text(json.dumps(witness_document("clean")), encoding="utf-8")
    bundle = load_bundle([str(path)])
    assert len(bundle.spans) == 1
    assert bundle.sources == ("trace.json",)


def test_invalid_inputs(tmp_path):
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not-json", encoding="utf-8")
    with pytest.raises(ParseError):
        load_bundle([str(bad_json)])

    missing = tmp_path / "absent.json"
    with pytest.raises(ParseError):
        load_bundle([str(missing)])

    empty = tmp_path / "empty.json"
    empty.write_text("{}", encoding="utf-8")
    with pytest.raises(ParseError):
        load_bundle([str(empty)])


def test_anyvalue_type_errors():
    with pytest.raises(ParseError):
        bundle_from_json_documents(
            [{"spans": [{"attributes": [{"key": "x", "value": {"intValue": True}}]}]}]
        )
    with pytest.raises(ParseError):
        bundle_from_json_documents(
            [{"spans": [{"attributes": [{"key": "x", "value": {"stringValue": 123}}]}]}]
        )
    assert av({"k": "v"})["kvlistValue"]["values"][0]["key"] == "k"
