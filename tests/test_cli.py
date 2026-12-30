"""CLI integration tests — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

import hashlib
import json

import pytest

from baysoz_genaipact.cli import VERSION_LINE, main
from baysoz_genaipact.witness import witness_digest, witness_names


def test_version_and_help_attribution(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "Baysöz Labs <baysozlabs@proton.me>" in capsys.readouterr().out
    assert "Baysöz Labs <baysozlabs@proton.me>" in VERSION_LINE

    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "Baysöz Labs <baysozlabs@proton.me>" in capsys.readouterr().out

    for sub in ("scan", "rules", "ledger", "witness"):
        with pytest.raises(SystemExit) as exc:
            main([sub, "--help"])
        assert exc.value.code == 0
        assert "Baysöz Labs <baysozlabs@proton.me>" in capsys.readouterr().out


def test_rules_command(capsys):
    assert main(["rules"]) == 0
    text = capsys.readouterr().out
    assert "Baysöz Labs <baysozlabs@proton.me>" in text
    assert "G104" in text

    assert main(["rules", "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["attribution"] == "Baysöz Labs <baysozlabs@proton.me>"


def test_witness_determinism_and_list(capsys, tmp_path):
    assert main(["witness", "--list"]) == 0
    text = capsys.readouterr().out
    assert "Baysöz Labs <baysozlabs@proton.me>" in text
    for name in witness_names():
        assert witness_digest(name) in text

    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    assert main(["witness", "token-subset-inversion", "--output", str(first)]) == 0
    assert main(["witness", "token-subset-inversion", "--output", str(second)]) == 0
    assert first.read_bytes() == second.read_bytes()
    assert hashlib.sha256(first.read_bytes()).hexdigest() == witness_digest("token-subset-inversion")

    assert main(["witness", "nonexistent-kind"]) == 2


def test_scan_pass_fail_and_formats(capsys, tmp_path):
    clean = tmp_path / "clean.json"
    bad = tmp_path / "bad.json"
    sarif = tmp_path / "report.sarif"
    assert main(["witness", "clean", "--output", str(clean)]) == 0
    assert main(["witness", "token-subset-inversion", "--output", str(bad)]) == 0

    assert main(["scan", str(clean), "--fail-on", "note"]) == 0
    assert "PASS" in capsys.readouterr().out

    assert main(["scan", str(bad), "--format", "json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "FAIL"
    assert payload["attribution"] == "Baysöz Labs <baysozlabs@proton.me>"
    assert any(f["rule_id"] == "G101" for f in payload["findings"])

    assert main(["scan", str(bad), "--format", "sarif", "--output", str(sarif)]) == 1
    doc = json.loads(sarif.read_text(encoding="utf-8"))
    assert doc["version"] == "2.1.0"
    assert "Baysöz Labs <baysozlabs@proton.me>" in doc["runs"][0]["tool"]["driver"]["organization"]

    assert main(["scan", str(bad), "--fail-on", "off"]) == 0


def test_ledger_and_pricing(capsys, tmp_path):
    clean = tmp_path / "clean.json"
    pricing = tmp_path / "pricing.json"
    assert main(["witness", "clean", "--output", str(clean)]) == 0
    pricing.write_text(
        json.dumps({"openai/gpt-4o-mini": {"input_per_million": 0.15, "output_per_million": 0.6}}),
        encoding="utf-8",
    )
    assert main(["ledger", str(clean), "--pricing", str(pricing)]) == 0
    out = capsys.readouterr().out
    assert "Baysöz Labs <baysozlabs@proton.me>" in out
    assert "in=300 out=180" in out
    assert "0.00015300" in out

    assert main(["ledger", str(clean), "--format", "json", "--pricing", str(pricing)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total_cost_usd"] == "0.00015300"


def test_bad_pricing_and_missing_file(capsys, tmp_path):
    clean = tmp_path / "clean.json"
    assert main(["witness", "clean", "--output", str(clean)]) == 0
    bad = tmp_path / "bad-pricing.json"
    bad.write_text("[]", encoding="utf-8")
    assert main(["scan", str(clean), "--pricing", str(bad)]) == 2
    assert "error:" in capsys.readouterr().err
    assert main(["scan", str(tmp_path / "missing.json")]) == 2
