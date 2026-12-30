"""Shared test fixtures — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from baysoz_genaipact.model import Policy
from baysoz_genaipact.parser import bundle_from_json_documents
from baysoz_genaipact.witness import witness_document


@pytest.fixture
def policy() -> Policy:
    return Policy()


@pytest.fixture
def pricing() -> dict[str, dict[str, float]]:
    return {
        "openai/gpt-4o-mini": {
            "input_per_million": 0.15,
            "output_per_million": 0.6,
            "cache_read_per_million": 0.075,
        },
        "openai/*": {
            "input_per_million": 1.0,
            "output_per_million": 2.0,
        },
    }


def bundle_for(kind: str, policy: Policy | None = None):
    return bundle_from_json_documents([witness_document(kind)])


def write_json(path: Path, payload: Any) -> Path:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path
