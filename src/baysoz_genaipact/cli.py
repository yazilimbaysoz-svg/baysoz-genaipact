"""CLI entrypoint for baysoz-genaipact — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import ATTRIBUTION, PROJECT_URL, SPEC_VERSION, __version__
from .ledger import build_ledgers, ledger_snapshot
from .model import Policy
from .parser import ParseError, load_bundle
from .report import policy_passes, render_json, render_sarif, render_text
from .rules import RULES, evaluate
from .witness import witness_digest, witness_document, witness_names, write_witness

VERSION_LINE = (
    f"baysoz-genaipact {__version__} — {ATTRIBUTION} — {PROJECT_URL}"
)
ATTRIBUTION_LINE = f"Built by {ATTRIBUTION}."


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="baysoz-genaipact",
        description=(
            "Offline OpenTelemetry GenAI semantic-convention v0.1.0 token-ledger, "
            f"content-exposure and conformance oracle. {ATTRIBUTION_LINE}"
        ),
        epilog=f"{ATTRIBUTION_LINE} Spec: {SPEC_VERSION}",
    )
    parser.add_argument("--version", action="version", version=VERSION_LINE)
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser(
        "scan",
        help="Scan OTLP JSON traces and metrics for GenAI conformance violations.",
        description=f"Scan OTLP JSON telemetry offline. {ATTRIBUTION_LINE}",
        epilog=ATTRIBUTION_LINE,
    )
    scan.add_argument("paths", nargs="+", help="OTLP JSON files or directories")
    scan.add_argument("--format", choices=("text", "json", "sarif"), default="text")
    scan.add_argument("--output", help="Write report to this file instead of stdout")
    scan.add_argument(
        "--fail-on",
        choices=("error", "warning", "note", "off"),
        default="warning",
        help="Lowest severity that fails the gate (default: warning)",
    )
    scan.add_argument(
        "--capture-content",
        choices=("NO_CONTENT", "SPAN_ONLY", "EVENT_ONLY", "SPAN_AND_EVENT"),
        default="NO_CONTENT",
        help="Declared OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT policy",
    )
    scan.add_argument("--max-content-bytes", type=int, default=8192)
    scan.add_argument("--pricing", help="JSON pricing table: provider/model -> per-million rates")

    rules = sub.add_parser(
        "rules",
        help="List all deterministic rules.",
        description=f"List GenAI v0.1.0 conformance rules. {ATTRIBUTION_LINE}",
        epilog=ATTRIBUTION_LINE,
    )
    rules.add_argument("--format", choices=("text", "json"), default="text")

    ledger = sub.add_parser(
        "ledger",
        help="Show canonical token conservation and cost ledger per trace.",
        description=f"Compute canonical token and USD cost ledger. {ATTRIBUTION_LINE}",
        epilog=ATTRIBUTION_LINE,
    )
    ledger.add_argument("paths", nargs="+", help="OTLP JSON files")
    ledger.add_argument("--pricing", help="JSON pricing table: provider/model -> per-million rates")
    ledger.add_argument("--format", choices=("text", "json"), default="text")

    witness = sub.add_parser(
        "witness",
        help="Generate deterministic adversarial OTLP JSON witnesses.",
        description=f"Generate deterministic adversarial witnesses. {ATTRIBUTION_LINE}",
        epilog=ATTRIBUTION_LINE,
    )
    witness.add_argument("kind", nargs="?", help="Witness kind")
    witness.add_argument("--list", action="store_true", help="List available witness kinds")
    witness.add_argument("--output", help="Write witness JSON to this file")
    witness.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _expand_paths(paths: list[str]) -> list[str]:
    expanded: list[str] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            for child in sorted(path.rglob("*.json")):
                expanded.append(str(child))
        else:
            expanded.append(raw)
    return expanded


def _load_pricing(path: str | None) -> dict[str, dict[str, float]]:
    if not path:
        return {}
    try:
        text = Path(path).read_text(encoding="utf-8")
        doc = json.loads(text)
    except (OSError, json.JSONDecodeError) as exc:
        raise ParseError(f"{path}: cannot load pricing table: {exc}") from exc
    if isinstance(doc, dict) and isinstance(doc.get("pricing"), dict):
        doc = doc["pricing"]
    if not isinstance(doc, dict):
        raise ParseError("pricing table must be a JSON object")
    table: dict[str, dict[str, float]] = {}
    for key, rates in doc.items():
        if not isinstance(key, str) or not isinstance(rates, dict):
            raise ParseError("pricing entries must map 'provider/model' to an object")
        clean: dict[str, float] = {}
        for rate_key, rate_value in rates.items():
            if not isinstance(rate_key, str) or isinstance(rate_value, bool):
                raise ParseError("pricing rates must be numeric")
            try:
                number = float(rate_value)
            except (TypeError, ValueError) as exc:
                raise ParseError("pricing rates must be numeric") from exc
            if number < 0:
                raise ParseError("pricing rates must be non-negative")
            clean[rate_key] = number
        table[key] = clean
    return table


def _emit(text: str, output: str | None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def _cmd_scan(args: argparse.Namespace) -> int:
    if args.max_content_bytes < 1:
        raise ParseError("--max-content-bytes must be positive")
    policy = Policy(
        capture_content=args.capture_content.upper(),
        max_content_bytes=args.max_content_bytes,
        pricing=_load_pricing(args.pricing),
        fail_on=args.fail_on,
    )
    bundle = load_bundle(_expand_paths(args.paths))
    findings = evaluate(bundle, policy)
    ledgers, costs = build_ledgers(bundle.spans, policy.pricing)
    snapshot = ledger_snapshot(ledgers, costs)
    passed = policy_passes(findings, policy.fail_on)
    if args.format == "text":
        report = render_text(findings, bundle.sources, snapshot, policy, passed)
    elif args.format == "json":
        report = render_json(findings, bundle.sources, snapshot, policy, passed)
    else:
        report = render_sarif(findings, bundle.sources, snapshot, policy, passed)
    _emit(report, args.output)
    return 0 if passed else 1


def _cmd_rules(args: argparse.Namespace) -> int:
    if args.format == "json":
        payload = {
            "tool": "baysoz-genaipact",
            "version": __version__,
            "attribution": ATTRIBUTION,
            "spec": SPEC_VERSION,
            "rules": list(RULES),
        }
        _emit(json.dumps(payload, indent=2, sort_keys=True) + "\n", None)
    else:
        lines = [f"baysoz-genaipact rules {__version__} — {ATTRIBUTION}", f"Spec: {SPEC_VERSION}"]
        lines.extend(f"{entry['id']} [{entry['severity']}] {entry['title']}" for entry in RULES)
        lines.append(ATTRIBUTION_LINE)
        _emit("\n".join(lines) + "\n", None)
    return 0


def _cmd_ledger(args: argparse.Namespace) -> int:
    pricing = _load_pricing(args.pricing)
    bundle = load_bundle(_expand_paths(args.paths))
    ledgers, costs = build_ledgers(bundle.spans, pricing)
    snapshot = ledger_snapshot(ledgers, costs)
    if args.format == "json":
        payload = {
            "tool": "baysoz-genaipact",
            "version": __version__,
            "attribution": ATTRIBUTION,
            "spec": SPEC_VERSION,
            **snapshot,
        }
        _emit(json.dumps(payload, indent=2, sort_keys=True) + "\n", None)
    else:
        lines = [
            f"baysoz-genaipact ledger {__version__} — {ATTRIBUTION}",
            f"Traces: {len(snapshot['traces'])} | Priced spans: {snapshot['priced_spans']} | "
            f"Total USD: {snapshot['total_cost_usd']}",
        ]
        for trace in snapshot["traces"]:
            lines.append(
                f"trace={trace['trace_id']} canonical_spans={trace['canonical_spans']} "
                f"in={trace['input_tokens']} out={trace['output_tokens']} "
                f"cache_read={trace['cache_read_tokens']} reasoning={trace['reasoning_tokens']} "
                f"cost_usd={trace['cost_usd']} double_count_ratio={trace['double_count_ratio']}"
            )
        lines.append(ATTRIBUTION_LINE)
        _emit("\n".join(lines) + "\n", None)
    return 0


def _cmd_witness(args: argparse.Namespace) -> int:
    if args.list or not args.kind:
        names = witness_names()
        lines = [f"baysoz-genaipact witnesses {__version__} — {ATTRIBUTION}"]
        lines.extend(f"{name}  sha256={witness_digest(name)}" for name in names)
        lines.append(ATTRIBUTION_LINE)
        _emit("\n".join(lines) + "\n", None)
        return 0
    try:
        if args.output:
            meta = write_witness(args.kind, args.output)
        else:
            doc = witness_document(args.kind)
            meta = {
                "kind": args.kind,
                "sha256": witness_digest(args.kind),
                **doc,
            }
    except ValueError as exc:
        raise ParseError(str(exc)) from exc
    if args.format == "json":
        _emit(json.dumps(meta, indent=2, sort_keys=True) + "\n", None)
    else:
        lines = [
            f"baysoz-genaipact witness {meta['kind']} — {ATTRIBUTION}",
            f"sha256={meta['sha256']}",
        ]
        if args.output:
            lines.append(f"written={meta['path']}")
        lines.append(ATTRIBUTION_LINE)
        _emit("\n".join(lines) + "\n", None)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    commands: dict[str, Any] = {
        "scan": _cmd_scan,
        "rules": _cmd_rules,
        "ledger": _cmd_ledger,
        "witness": _cmd_witness,
    }
    try:
        return commands[args.command](args)
    except ParseError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2


__all__ = ["VERSION_LINE", "main"]
