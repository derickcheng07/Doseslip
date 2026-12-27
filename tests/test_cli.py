from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def _run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    src_dir = str(Path(__file__).resolve().parents[1] / "src")
    env["PYTHONPATH"] = src_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return subprocess.run(
        [sys.executable, "-m", "clarifolio", *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_cli_dump_draft_succeeds_with_print_blocked(write_yaml, base_draft_payload):
    path = write_yaml("cli_draft.yaml", base_draft_payload)
    res = _run_cli(["compile", str(path), "--locale", "en"])
    assert res.returncode == 0
    assert "DRAFT" in res.stdout
    assert "PRINT ALLOWED: NO" in res.stdout


def test_cli_json_output_is_frontend_ready(write_yaml, base_draft_payload):
    path = write_yaml("cli_json.yaml", base_draft_payload)
    res = _run_cli(["compile", str(path), "--locale", "en", "--json"])
    assert res.returncode == 0
    payload = json.loads(res.stdout)
    assert payload["contract_version"] == "1.0"
    assert payload["protocol_id"] == "DEMO-RX-001"
    assert payload["print_allowed"] is False
    assert payload["draft_badge"]["asset_key"] == "status-draft"
    assert isinstance(payload["sections"], list)


def test_cli_require_print_blocks_draft(write_yaml, base_draft_payload):
    path = write_yaml("cli_block.yaml", base_draft_payload)
    res = _run_cli(["compile", str(path), "--require-print"])
    assert res.returncode != 0
    assert "print" in res.stderr.lower()


def test_cli_release_allows_approved_and_blocks_draft(write_yaml, base_draft_payload, approved_payload):
    draft_path = write_yaml("cli_rel_draft.yaml", base_draft_payload)
    assert _run_cli(["compile", str(draft_path), "--release"]).returncode != 0

    app_path = write_yaml("cli_rel_ok.yaml", approved_payload)
    ok = _run_cli(["compile", str(app_path), "--release", "--require-print"])
    assert ok.returncode == 0
    assert "PRINT ALLOWED: YES" in ok.stdout
