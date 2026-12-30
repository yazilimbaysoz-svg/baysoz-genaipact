# Architecture — `baysoz-genaipact`

**Baysöz Labs** (`baysozlabs@proton.me`) — https://github.com/yazilimbaysoz-svg/baysoz-genaipact

## 1. System shape

Pure Python 3.13+, standard library only, zero network calls, zero services, zero local LLMs. Every stage is pure and deterministic: identical bytes in produce identical reports and identical SHA-256 fingerprints out.

```text
OTLP JSON files / witness fixtures
        │
        ▼
  parser.py  ──► Bundle(spans, metrics, sources)
        │          AnyValue provenance preserved (int/double/bool/string/array/kvlist/bytes)
        ▼
  catalog.py  (v0.1.0 registry: attributes, types, enums, spans, metrics, removals)
        │
        ├──► rules.py  ──► Finding[] (39 rules: G0xx, G1xx, G2xx, G3xx, G4xx)
        │                    │
        │                    ├──► report.py ──► text | JSON | SARIF 2.1.0
        │                    └──► policy_passes (--fail-on)
        │
        └──► ledger.py ──► TraceLedger[] + Decimal cost map
                             │
                             └──► report.py (ledger subcommand / scan summaries)

  witness.py ──► deterministic adversarial OTLP JSON fixtures + SHA-256 digests
  cli.py ─────► argparse orchestration (scan | rules | ledger | witness)
```

## 2. Module responsibilities

| Module | Responsibility |
|---|---|
| `catalog.py` | Normative `semantic-conventions-genai v0.1.0` tables: 89 typed attributes, 21 well-known operation names, 18 providers, 12 spans, 22 metrics, removed/deprecated identifiers, content and token attribute sets, positive-only booleans, enum value sets. |
| `model.py` | Frozen slotted dataclasses `Finding`, `SpanRecord`, `MetricRecord`, `Policy`, `Bundle`; finding fingerprint = truncated SHA-256 of canonical `(rule_id, location, message)`. |
| `parser.py` | OTLP JSON `resourceSpans`/`scopeSpans`/`spans` and `resourceMetrics`/`scopeMetrics`/`metrics` plus convenience flat `spans` form. Decodes all OTLP `AnyValue` variants while retaining the original type tag so `intValue: "300"` and `stringValue: "300"` are distinguishable. Rejects depth > 24, malformed JSON, non-UTF-8, and invalid field shapes with `ParseError` (exit code 2). |
| `rules.py` | Rule catalog and evaluation engine. Per-span rules, token conservation algebra, content-exposure checks, cross-span trace continuity, and metric registry checks. Findings sorted deterministically by `(rule_id, location, message)`. |
| `ledger.py` | Canonical per-trace token aggregation filtered to `gen_ai.operation.name ∈ {chat, generate_content, text_completion, realtime_inference}` (spec §"How to aggregate token usage"), exact `Decimal` USD cost from `--pricing`, and duplicate-signature/all-span ratio detection. |
| `report.py` | `text`, `json`, and SARIF 2.1.0 (`$schema`, `runs[].tool.driver.rules`, `results[].partialFingerprints`, `invocations`) renderers. All include Baysöz Labs attribution. |
| `witness.py` | 10 deterministic adversarial fixtures (`clean`, `cache-double-count`, `token-subset-inversion`, `content-capture-leak`, `conversation-trace-fallback`, `trace-double-count`, `removed-semconv`, `dangling-tool-call`, `type-and-causality`, `metrics-modality`) with SHA-256 digests. |
| `cli.py`, `__main__.py` | `scan`, `rules`, `ledger`, `witness` subcommands; `--version` and `--help` attribute Baysöz Labs; exit codes 0/1/2. |

## 3. Rule families

- **G0xx — Contract & semconv**: required attributes, removed/legacy attributes, deprecated span names, AnyValue type checks, `error.type` on error status, positive-only booleans, agent-name cardinality, enum values, `finish_reasons` vs `choice.count`, conversation-id fallback detection, span causality, nested root invocations.
- **G1xx — Token conservation ledger**:
  - `input_tokens ≥ Σ modality.input_tokens`
  - `output_tokens ≥ Σ modality.output_tokens + reasoning.output_tokens` (reasoning and modality outputs are subsets)
  - `cache_read.input_tokens ≥ Σ modality.cache_read.input_tokens` and `≤ input_tokens`
  - `modality.cache_read.input_tokens ≤ modality.input_tokens`
  - `cache_write.input_tokens ≤ input_tokens`
  - `gen_ai.response.cached=true ⇒ no gen_ai.usage.* tokens`
  - non-negative integer AnyValue type enforcement, `max_tokens` bound, canonical usage presence, trace-level double-count detection, pricing coverage.
- **G2xx — Content exposure**: `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` policy (`NO_CONTENT` default), JSON-stringified AnyValue rejection, inline + `_ref` ambiguity, envelope byte limit, credential-shaped content detection with redacted evidence, `_OTHER` / `type_original` rule.
- **G3xx — Tool & session continuity**: dangling tool call IDs, `execute_tool` identity, conversation drift within one agent invocation.
- **G4xx — Metrics**: removed `gen_ai.client.token.usage`, registry membership, required `gen_ai.token.modality` on usage counter datapoints, modality enum validation.

## 4. Security invariants

- No subprocess execution, no dynamic code evaluation, no deserialization of pickle/YAML, no outbound sockets.
- Evidence values are truncated and scalar-normalized; raw captured content and credential-shaped strings never appear in any report.
- Input nesting bounded (`AnyValue` depth ≤ 24), content size reported against configurable limits.
- Pricing files are validated as numeric non-negative JSON before use; `Decimal` arithmetic avoids binary floating-point drift in cost totals.

## 5. Determinism guarantees

1. Findings sorted by `(rule_id, location, message)`.
2. JSON and SARIF serialized with `sort_keys=True`.
3. Witness payloads serialized with `indent=2, sort_keys=True, ensure_ascii=True` plus trailing newline; declared SHA-256 matches the exact written file bytes.
4. No timestamps, random IDs, environment-dependent path expansion, or locale-dependent formatting in outputs.

— Baysöz Labs <baysozlabs@proton.me>
