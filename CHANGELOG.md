# CHANGELOG — `baysoz-genaipact`

**Baysöz Labs** (`baysozlabs@proton.me`) — https://github.com/yazilimbaysoz-svg/baysoz-genaipact

## 0.1.0 (2026-12-30)

- Initial release targeting `open-telemetry/semantic-conventions-genai v0.1.0` (2026-11-21).
- 39 deterministic rules (`G001`–`G017`, `G101`–`G109`, `G201`–`G206`, `G301`–`G303`, `G401`–`G404`).
- Offline OTLP JSON + `AnyValue` parser with type provenance and bounded recursion.
- Canonical per-trace token ledger, `Decimal` USD cost attribution via `--pricing`, and double-count detection.
- Content-exposure policy enforcement aligned with `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT`.
- `text`, `json`, and SARIF 2.1.0 outputs with deterministic SHA-256 fingerprints.
- 10 reproducible adversarial witnesses with published SHA-256 digests.
- `scan`, `rules`, `ledger`, and `witness` CLI commands; `--version`/`--help` attribution.
- Zero-runtime-dependency Python 3.13+ package; pytest, ruff, and semgrep gates clean.

— Baysöz Labs <baysozlabs@proton.me>
