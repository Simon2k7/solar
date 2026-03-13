from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_hacs_and_manifest_files_exist_and_parse():
    manifest_path = ROOT / "custom_components" / "pv_hacs" / "manifest.json"
    hacs_path = ROOT / "hacs.json"
    services_path = ROOT / "custom_components" / "pv_hacs" / "services.yaml"
    diagnostics_path = ROOT / "custom_components" / "pv_hacs" / "diagnostics.py"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    hacs = json.loads(hacs_path.read_text(encoding="utf-8"))

    assert manifest["domain"] == "pv_hacs"
    assert manifest["config_flow"] is True
    assert "issue_tracker" in manifest
    assert "version" in manifest
    assert hacs["content_in_root"] is False
    assert services_path.exists()
    assert diagnostics_path.exists()
