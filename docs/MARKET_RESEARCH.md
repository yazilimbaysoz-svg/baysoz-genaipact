# Market Research — `baysoz-genaipact`

**Baysöz Labs** (`baysozlabs@proton.me`) — https://github.com/yazilimbaysoz-svg/baysoz-genaipact

## 1. Scope and method

This research was conducted against live GitHub data (`gh search repos`, `gh search issues`) and the upstream OpenTelemetry GenAI semantic-convention specification in December 2026, cross-checked against the 100 existing repositories in `existing-repos.json` to guarantee zero duplication of scope.

Selection criteria:
1. Genuine production need with high ecosystem momentum in 2026–2027.
2. Offline, deterministic, zero-service, zero-local-LLM verification (shift-left CI gate).
3. Normative, machine-checkable invariants (not heuristic "AI judging").
4. Clear differentiation from all 100 prior Baysöz Labs observability tools.

## 2. Live ecosystem signals

### 2.1 Repository gravity (`gh search repos --topic observability --sort stars`)

| Repository | Stars | Relevance |
|---|---:|---|
| `langfuse/langfuse` | 39,195 | AI engineering / agent observability built on OpenTelemetry |
| `SigNoz/signoz` | 32,918 | OTel-native platform explicitly adding "AI agents" support |
| `apache/skywalking` | 25,056 | APM adding LLM/GenAI tracing |
| `openobserve/openobserve` | 23,551 | Includes LLM observability |
| `Tracer-Cloud/opensre` | 18,463 | CI/CD reliability and AI SRE |
| `mlflow/mlflow` | 30,858 | ML/GenAI evaluation and tracing |

A dedicated `gh search repos "OpenTelemetry GenAI"` returned active 2026 work across every major language (`alibaba/loongsuite-java` 90 stars, `traceloop/openllmetry`, `hmmftg/otelgenai-go`, `GoogleCloudPlatform/BQ-OTEL-Exporter`, `elastic/integrations`), plus many small point tools for GenAI span conversion, cost diffing, and trace accountability. The market is fragmenting rapidly across incompatible conventions; there is no offline conformance and token-ledger gate that validates the new v0.1.0 contract before telemetry is exported.

### 2.2 The 2026-11-21 inflection point: `semantic-conventions-genai v0.1.0`

The OpenTelemetry GenAI semantic conventions split into their own repository (`open-telemetry/semantic-conventions-genai`) and released **v0.1.0 on 2026-11-21**. Breaking changes include:
- `gen_ai.client.token.usage` histogram + `gen_ai.token.type` removed; replaced by separate `gen_ai.client.inference.usage.input_tokens` / `.output_tokens` counters broken down by `gen_ai.token.modality`.
- `gen_ai.workflow.name` replaced by `gen_ai.agent.name`; `gen_ai.agent.id` and `gen_ai.agent.version` removed from in-process agent spans.
- `gen_ai.system` replaced by `gen_ai.provider.name`.
- `gen_ai.retrieval.client` span deprecated in favor of `gen_ai.retrieval`.
- Positive-only boolean invariants: `gen_ai.response.cached`, `gen_ai.agent.invocation.root`, and `gen_ai.conversation.compacted` MUST NOT be set to `false`.
- Normative token subset algebra: `gen_ai.usage.input_tokens` is the total across modalities and includes cache-read tokens; `gen_ai.usage.output_tokens` includes reasoning tokens; detailed attributes are subsets of totals.
- `gen_ai.response.cached=true` MUST NOT co-occur with `gen_ai.usage.*` tokens (prevents double counting).
- `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` defaults to `NO_CONTENT`; inline content payloads are opt-in and MUST be AnyValue structures, not JSON strings.

Instrumentations built in 2024–2025 still emit legacy attributes; new 2026 instrumentations frequently violate subset conservation and content-capture defaults. That is precisely the gap `baysoz-genaipact` closes.

### 2.3 Live open issues corroborating the pain

`gh search issues "gen_ai"` and repository-scoped searches surfaced concrete, recurring production failures:

| Issue / Repository | Failure mode | Rule coverage |
|---|---|---|
| `openai/codex`: "OTel traces: no GenAI spans (model, tokens, tool calls, session) usable by GenAI observability backends" | Missing operation/provider/model/session contract | G001, G002, G015, G108 |
| `langflow-ai/langflow`: "TraceloopTracer does not attach spans to OpenTelemetry runtime context, causing disconnected LLM traces" | Broken parent/child and agent invocation root | G016, G017, G301 |
| `traceloop/openllmetry`: "openai-agents instrumentation creates metrics but never records them" | Missing usage/metrics and modality | G108, G403 |
| `Ed-Jaramillo/loom`: "Redacted, bounded input and output on LLM and tool spans"; "Export OpenInference attributes on OTLP spans, each key once" | Content exposure, envelope overflow | G201–G206 |
| `llm-d/llm-d-router`: "[Observability] Record the session as gen_ai.conversation.id on the request span" | Conversation identity | G015, G303 |
| `mlflow/mlflow`: "[BUG] Adding a trace with array-shaped inputs (OTel GenAI convention) to an evaluation dataset fails with a 500" | AnyValue shape / schema mismatch | G202, G206 |
| `elastic/integrations`: "[cursor] Collect Cursor Enterprise OpenTelemetry export with ECS GenAI fields" | Cross-convention provider mapping | G003, G004, G005 |
| `open-telemetry/opentelemetry-collector-contrib`: `[processor/redaction] blocked_values ... not applied inside map and slice attribute values` | Nested content leak | G205 |
| `open-telemetry/opentelemetry-collector-contrib`: `[exporter/clickhouse] NaN and Inf attributes fail the whole batch` / `[exporter/doris] NaN and Inf ...` | Invalid numeric attribute types | G008, G105 |

The upstream spec itself warns: *"Don't sum `gen_ai.usage.*` over all spans without filtering by operation name. Agent and inference spans can report the same tokens... Summing all spans double-counts them (400 instead of 200)."* Our `G107` rule and canonical token ledger mechanize that warning as a deterministic CI check.

## 3. Differentiation from the 100 existing Baysöz Labs repositories

Adjacent tools are deliberately narrow and non-overlapping:

| Existing repo | Scope | Why `baysoz-genaipact` is distinct |
|---|---|---|
| `baysoz-respact` | OTel **resource** identity (`service.name`, env, `service.instance.id`) | Operates on span-level GenAI attributes, token algebra, content capture, and GenAI metrics; no resource-identity rules. |
| `baysoz-spanpact` | Generic span naming/cardinality/semconv drift | No GenAI v0.1.0 registry, no token subset algebra, no cost ledger, no content-exposure policy. |
| `baysoz-tracebond` | Orphan spans, broken links, traceparent conflicts | Adds GenAI-specific tool-call dangling references, agent invocation root nesting, conversation drift, and canonical-vs-all-span token conservation. |
| `baysoz-telemleak` | Secret/PII leak detection over OTLP JSON, Prometheus exposition, and logs | Focuses on the normative `NO_CONTENT` opt-in contract, AnyValue serialization, `_ref` conflicts, envelope sizes, `_OTHER` parts, plus token/cost accounting. |
| `baysoz-agentlure` / `baysoz-mcpbound` / `baysoz-a2abound` | Prompt-injection and agent protocol attack surface | Validates emitted GenAI telemetry contract, not agent instructions or protocol manifests. |
| `baysoz-profcanon` | pprof canonicalization | Different signal entirely (profiles vs. GenAI traces/metrics). |

No existing repository implements: (a) the v0.1.0 GenAI attribute/enum/span/metric registry, (b) multimodal + cache + reasoning token subset algebra, (c) canonical inference token/cost ledger with double-count detection, (d) `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` policy enforcement, or (e) deterministic adversarial GenAI witnesses.

## 4. Why a deterministic offline oracle is needed

- **No backend required**: CI can gate instrumentation PRs on raw OTLP JSON fixtures without running a collector, Langfuse, SigNoz, Jaeger, or any LLM.
- **Reproducible**: SHA-256 witness digests, sorted findings, and stable fingerprints yield identical SARIF across machines.
- **Safe evidence**: captured content values are never echoed into reports; secret-shaped matches emit only detector names and attribute keys.
- **Economically material**: token double-counting directly inflates chargeback and SLO cost attribution; the Decimal ledger produces exact USD figures from user-supplied pricing manifests.

## 5. Verdict

OpenTelemetry GenAI observability is a high-star, fast-moving 2026–2027 systems-observability domain with documented fragmentation and upstream bugs. `baysoz-genaipact` is a genuinely needed, non-trivial, specification-anchored production CLI/library with 39 deterministic rules, a token/cost ledger, adversarial witness generation, and SARIF 2.1.0 CI gates.

— Baysöz Labs <baysozlabs@proton.me>
