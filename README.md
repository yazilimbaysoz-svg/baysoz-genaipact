# baysoz-genaipact

[![CI](https://github.com/yazilimbaysoz-svg/baysoz-genaipact/actions/workflows/ci.yml/badge.svg)](https://github.com/yazilimbaysoz-svg/baysoz-genaipact/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.13%2B-blue.svg)](pyproject.toml)
[![SARIF](https://img.shields.io/badge/output-SARIF%202.1.0-orange.svg)](docs/ARCHITECTURE.md)
[![Baysöz Labs](https://img.shields.io/badge/by-Bays%C3%B6z%20Labs%20%3Cbaysozlabs%40proton.me%3E-teal.svg)](https://github.com/yazilimbaysoz-svg/baysoz-genaipact)

Offline **OpenTelemetry GenAI semantic-convention v0.1.0 token-ledger, content-exposure and conformance oracle** with deterministic adversarial witnesses and SARIF 2.1.0 CI gates.

Built by **Baysöz Labs** (`baysozlabs@proton.me`) — https://github.com/yazilimbaysoz-svg/baysoz-genaipact

## Why

`open-telemetry/semantic-conventions-genai v0.1.0` (2026-11-21) split GenAI conventions into a dedicated spec and broke legacy instrumentation: `gen_ai.system`, `gen_ai.workflow.name`, `gen_ai.token.type`, and the `gen_ai.client.token.usage` histogram are gone; modality/cache/reasoning tokens are strict subsets of totals; cached responses must not re-report usage; and inline prompt/content capture is opt-in (`OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT=NO_CONTENT` by default).

`baysoz-genaipact` shifts detection left: it reads raw OTLP JSON offline (no collector, backend, services, or local LLMs) and gates CI on 39 deterministic rules before broken or leaky GenAI telemetry reaches production.

## Rule families

| Family | What it verifies |
|---|---|
| `G001–G017` | Required/removed attributes, deprecated spans, AnyValue types, `error.type`, positive-only booleans, agent-name cardinality, enums, `finish_reasons` vs `choice.count`, conversation-id fallback, span causality, nested root invocations |
| `G101–G109` | Multimodal + cache + reasoning token subset algebra, `response.cached` double-count ban, token type/sign, `max_tokens` bound, canonical trace ledger, double-count detection, pricing coverage |
| `G201–G206` | `NO_CONTENT` opt-in policy, AnyValue (not JSON-string) content, inline/`_ref` conflict, OTLP envelope size, credential-shaped content (redacted evidence), `_OTHER` / `type_original` |
| `G301–G303` | Dangling tool calls, `execute_tool` identity, conversation drift inside an agent invocation |
| `G401–G404` | Removed `gen_ai.client.token.usage`, metric registry membership, `gen_ai.token.modality` on usage counters |

## Architecture

```text
OTLP JSON / witness ──► parser (AnyValue + provenance) ──► Bundle
                                                            │
                        catalog (v0.1.0 registry) ──────────┤
                                                            ├──► rules (39) ──► text / JSON / SARIF 2.1.0
                                                            └──► ledger (Decimal tokens + USD cost)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/MARKET_RESEARCH.md](docs/MARKET_RESEARCH.md).

## Install

```bash
uv venv
uv pip install -e .
```

Requires Python 3.13+. Runtime dependencies: **none** (stdlib only).

## Usage

```bash
baysoz-genaipact --version
baysoz-genaipact --help
baysoz-genaipact rules
baysoz-genaipact witness --list
baysoz-genaipact witness token-subset-inversion --output bad.json
baysoz-genaipact scan bad.json --format text --fail-on warning
baysoz-genaipact scan bad.json --format sarif --output genai.sarif
baysoz-genaipact scan traces/ --format json --capture-content SPAN_ONLY --max-content-bytes 4096
baysoz-genaipact ledger clean.json --pricing pricing.json
```

Pricing manifest format (`pricing.json`):

```json
{
  "openai/gpt-4o-mini": {
    "input_per_million": 0.15,
    "output_per_million": 0.6,
    "cache_read_per_million": 0.075
  }
}
```

Wildcards `provider/*`, `*/model`, and `*/*` are supported. Exit codes: `0` pass, `1` findings triggered `--fail-on`, `2` parse/IO/config error.

## Real CLI output

Captured from this repository:

```text
$ baysoz-genaipact --version
baysoz-genaipact 0.1.0 — Baysöz Labs <baysozlabs@proton.me> —
https://github.com/yazilimbaysoz-svg/baysoz-genaipact
```

```text
$ baysoz-genaipact witness token-subset-inversion --output token-subset-inversion.json
baysoz-genaipact witness token-subset-inversion — Baysöz Labs <baysozlabs@proton.me>
sha256=4ba91ea493b4c0638c4e56234683d27cd4414144dd28ec31cf79acd6770cad3b
written=token-subset-inversion.json
Built by Baysöz Labs <baysozlabs@proton.me>.
```

```text
$ baysoz-genaipact scan token-subset-inversion.json --fail-on warning
baysoz-genaipact 0.1.0 scan report — Baysöz Labs <baysozlabs@proton.me>
Spec: open-telemetry/semantic-conventions-genai v0.1.0 (2026-11-21)
Sources: token-subset-inversion.json
Findings: 4 (error=4, warning=0, note=0)
Gate (--fail-on warning): FAIL
Canonical traces: 1 | Total priced cost USD: 0.00000000
[ERROR] G101 token-subset-inversion.json:4bf92f3577b34da6a3ce929d0e0e4736:0000000000000001 - input_tokens 50 < sum of modality input tokens 300
  evidence: {"modality_sum": 300, "total": 50}
[ERROR] G102 token-subset-inversion.json:4bf92f3577b34da6a3ce929d0e0e4736:0000000000000001 - output_tokens 60 < sum of modality output tokens 180
  evidence: {"modality_sum": 180, "total": 60}
[ERROR] G102 token-subset-inversion.json:4bf92f3577b34da6a3ce929d0e0e4736:0000000000000001 - reasoning output tokens 90 exceed output_tokens 60
  evidence: {"output_tokens": 60, "reasoning": 90}
[ERROR] G103 token-subset-inversion.json:4bf92f3577b34da6a3ce929d0e0e4736:0000000000000001 - cache_read.input_tokens 10 < sum of modality cache_read tokens 40
  evidence: {"modality_sum": 40, "total_cache_read": 10}
```

```text
$ baysoz-genaipact ledger clean.json --pricing pricing.json
baysoz-genaipact ledger 0.1.0 — Baysöz Labs <baysozlabs@proton.me>
Traces: 1 | Priced spans: 1 | Total USD: 0.00015600
trace=4bf92f3577b34da6a3ce929d0e0e4736 canonical_spans=1 in=300 out=180 cache_read=40 reasoning=50 cost_usd=0.00015600 double_count_ratio=1.0
Built by Baysöz Labs <baysozlabs@proton.me>.
```

## Quality gates

```bash
uv venv && uv pip install -e . && uv pip install pytest
uv run pytest -q
ruff check --select E,F,W,S,B .
semgrep --config p/default --error .
```

## License & attribution

MIT — Copyright (c) 2026 **Baysöz Labs** (`baysozlabs@proton.me`). See [LICENSE](LICENSE) and [SECURITY.md](SECURITY.md).
