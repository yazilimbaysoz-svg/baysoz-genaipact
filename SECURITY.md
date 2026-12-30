# SECURITY.md — `baysoz-genaipact`

**Baysöz Labs** (`baysozlabs@proton.me`) — https://github.com/yazilimbaysoz-svg/baysoz-genaipact

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |

## Threat model

`baysoz-genaipact` is an offline CI/library verifier for untrusted OTLP telemetry JSON. It never contacts a network endpoint, invokes a subprocess, evaluates expressions, or deserializes executable object graphs. Its trust boundary is the input file and the optional pricing manifest.

## Mitigations

- **Bounded parsing**: `AnyValue` recursion limited to depth 24; malformed JSON, invalid UTF-8, wrong attribute shapes, and missing files produce `ParseError` with exit code 2 and no traceback leakage.
- **Evidence redaction**: findings never echo raw captured content. Credential-shaped values are reported as detector metadata only (`credential-shape`, attribute key). String and container evidence is truncated.
- **Content limits**: `--max-content-bytes` (default 8192) flags inline payloads that could breach OTLP envelope limits.
- **Deterministic fingerprints**: SHA-256-based `partialFingerprints` prevent unstable SARIF diffing and enable reliable baseline enforcement.
- **Exact arithmetic**: `Decimal` for USD cost aggregation; negative pricing rates rejected.
- **No secrets in code or fixtures**: witness fixtures use clearly synthetic credential-shaped strings for detector testing only; they are not real secrets.

## Reporting a vulnerability

Report vulnerabilities privately to **Baysöz Labs** at `baysozlabs@proton.me` with reproduction steps and affected version. Do not open public issues for exploitable details. We aim to acknowledge within 72 hours and provide a fix or mitigation within 14 days.

— Baysöz Labs <baysozlabs@proton.me>
