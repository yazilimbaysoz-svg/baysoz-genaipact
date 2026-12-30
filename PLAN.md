# PLAN — `baysoz-genaipact`

**Baysöz Labs** (`baysozlabs@proton.me`) — https://github.com/yazilimbaysoz-svg/baysoz-genaipact

## Phase 1 — Ecosystem validation (complete)
- Mined live GitHub repo and issue trends and the 100-repository prior catalog.
- Confirmed `open-telemetry/semantic-conventions-genai v0.1.0` (2026-11-21) as the high-value 2026–2027 conformance target.
- Mapped 9 upstream issue clusters to machine-checkable invariants.

## Phase 2 — Core engine (complete)
- Normative v0.1.0 catalog (attributes, types, enums, spans, metrics, removals).
- OTLP JSON/AnyValue parser with type provenance and bounded nesting.
- 39 deterministic rules across 5 families.
- Canonical token ledger with `Decimal` pricing and double-count detection.
- Text, JSON, and SARIF 2.1.0 renderers with attribution and redacted evidence.
- 10 deterministic adversarial witnesses with SHA-256 digests.

## Phase 3 — Quality gates (complete)
- `uv venv`, `uv pip install -e .`, `uv pip install pytest`.
- `uv run pytest -q` — unit + adversarial + CLI integration suite.
- `ruff check --select E,F,W,S,B .` — zero findings.
- `semgrep --config p/default --error .` — zero findings.
- Live Supreme Grand Jury Tribunal against all witness kinds and malformed inputs.

## Phase 4 — Release (complete)
- Publish public repository under `yazilimbaysoz-svg` with crisp description and topics.
- Emit machine-readable factory result JSON.

## Roadmap (post-1.0, spec-tracked)
- OTLP protobuf/binary decoding via optional dependency-free minimal wire reader.
- Baseline/diff mode for SARIF results across CI runs.
- Additional pricing schemas (provider-tier and batch discounts).
- Upstream semconv registry sync check with pinned spec revision hash.

— Baysöz Labs <baysozlabs@proton.me>
