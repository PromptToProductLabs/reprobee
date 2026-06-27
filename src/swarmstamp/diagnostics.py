from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import ProofContract


def to_sarif(diags: list[dict[str, Any]]) -> dict[str, Any]:
    rules = sorted({d["rule_id"] for d in diags})
    return {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json", "runs": [{"tool": {"driver": {"name": "swarmstamp", "rules": [{"id": r, "shortDescription": {"text": r}} for r in rules]}}, "results": [{"ruleId": d["rule_id"], "message": {"text": d["why"]}, "locations": [{"physicalLocation": {"artifactLocation": {"uri": d["location"]["path"]}, "region": {"startLine": d["location"]["line"], "startColumn": d["location"]["column"]}}}], "partialFingerprints": {"claim": d["fingerprint"]}} for d in diags]}]}


def to_rdjson(diags: list[dict[str, Any]]) -> dict[str, Any]:
    return {"source": {"name": "swarmstamp", "url": "https://example.invalid/swarmstamp"}, "diagnostics": [{"message": d["why"], "location": {"path": d["location"]["path"], "range": {"start": {"line": d["location"]["line"], "column": d["location"]["column"]}}}, "severity": "ERROR", "code": {"value": d["rule_id"]}} for d in diags]}


def validate_diagnostic_exports(packet: Path, proof: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    claims = proof.get("claims", [])
    expected_rules = {claim.get("rule_id") for claim in claims}
    expected_fingerprints = {claim.get("fingerprint") for claim in claims}

    sarif_rel = proof.get("diagnostics", {}).get("sarif", "diagnostics/swarmstamp.sarif")
    sarif_path = packet / sarif_rel
    if sarif_path.exists():
        try:
            sarif = json.loads(sarif_path.read_text(encoding="utf-8"))
            if sarif.get("version") != "2.1.0":
                errors.append("diagnostics/swarmstamp.sarif missing SARIF version 2.1.0")
            runs = sarif.get("runs") or []
            if not runs:
                errors.append("diagnostics/swarmstamp.sarif has no runs")
            else:
                run = runs[0]
                rules = {rule.get("id") for rule in run.get("tool", {}).get("driver", {}).get("rules", [])}
                results = run.get("results", [])
                result_rules = {result.get("ruleId") for result in results}
                result_fingerprints = {result.get("partialFingerprints", {}).get("claim") for result in results}
                if len(results) != len(claims):
                    errors.append(f"diagnostics/swarmstamp.sarif result count {len(results)} does not match proof claims {len(claims)}")
                missing_rules = sorted(rule for rule in expected_rules - rules if rule)
                if missing_rules:
                    errors.append(f"diagnostics/swarmstamp.sarif missing rule definitions: {', '.join(missing_rules)}")
                missing_result_rules = sorted(rule for rule in expected_rules - result_rules if rule)
                if missing_result_rules:
                    errors.append(f"diagnostics/swarmstamp.sarif missing result rules: {', '.join(missing_result_rules)}")
                missing_fps = sorted(fp for fp in expected_fingerprints - result_fingerprints if fp)
                if missing_fps:
                    errors.append(f"diagnostics/swarmstamp.sarif missing fingerprints: {', '.join(missing_fps)}")
        except json.JSONDecodeError as exc:
            errors.append(f"diagnostics/swarmstamp.sarif invalid JSON: {exc}")

    rdjson_rel = proof.get("diagnostics", {}).get("rdjson", "diagnostics/reviewdog-rdjson.json")
    rdjson_path = packet / rdjson_rel
    if rdjson_path.exists():
        try:
            rdjson = json.loads(rdjson_path.read_text(encoding="utf-8"))
            diagnostics = rdjson.get("diagnostics")
            if not isinstance(diagnostics, list):
                errors.append("diagnostics/reviewdog-rdjson.json missing diagnostics list")
            else:
                if len(diagnostics) != len(claims):
                    errors.append(f"diagnostics/reviewdog-rdjson.json diagnostic count {len(diagnostics)} does not match proof claims {len(claims)}")
                rdjson_rules = {diag.get("code", {}).get("value") for diag in diagnostics}
                missing_rdjson_rules = sorted(rule for rule in expected_rules - rdjson_rules if rule)
                if missing_rdjson_rules:
                    errors.append(f"diagnostics/reviewdog-rdjson.json missing diagnostic rules: {', '.join(missing_rdjson_rules)}")
                for idx, diag in enumerate(diagnostics, start=1):
                    loc = diag.get("location", {})
                    start = loc.get("range", {}).get("start", {})
                    if not loc.get("path") or not start.get("line") or not start.get("column"):
                        errors.append(f"diagnostics/reviewdog-rdjson.json diagnostic {idx} missing line-anchored location")
        except json.JSONDecodeError as exc:
            errors.append(f"diagnostics/reviewdog-rdjson.json invalid JSON: {exc}")
    return errors
