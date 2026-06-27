from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import ProofContract


def schema_documents() -> dict[str, dict[str, Any]]:
    proof_schema = ProofContract.model_json_schema()
    proof_schema.setdefault("$schema", "https://json-schema.org/draft/2020-12/schema")
    sarif_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "SwarmStamp SARIF Lite",
        "type": "object",
        "required": ["version", "runs"],
        "properties": {
            "version": {"const": "2.1.0"},
            "$schema": {"type": "string"},
            "runs": {"type": "array", "minItems": 1, "items": {"type": "object", "required": ["tool", "results"], "properties": {"tool": {"type": "object"}, "results": {"type": "array", "items": {"type": "object", "required": ["ruleId", "message", "locations", "partialFingerprints"], "properties": {"ruleId": {"type": "string"}, "message": {"type": "object", "required": ["text"]}, "locations": {"type": "array", "minItems": 1}, "partialFingerprints": {"type": "object", "required": ["claim"]}}}}}}},
        },
    }
    rdjson_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "SwarmStamp Reviewdog RDJSON Lite",
        "type": "object",
        "required": ["source", "diagnostics"],
        "properties": {
            "source": {"type": "object", "required": ["name"]},
            "diagnostics": {"type": "array", "items": {"type": "object", "required": ["message", "location", "severity", "code"], "properties": {"message": {"type": "string"}, "severity": {"type": "string"}, "code": {"type": "object", "required": ["value"]}, "location": {"type": "object", "required": ["path", "range"], "properties": {"path": {"type": "string"}, "range": {"type": "object", "required": ["start"]}}}}}},
        },
    }
    return {"proof.schema.json": proof_schema, "sarif-lite.schema.json": sarif_schema, "rdjson-lite.schema.json": rdjson_schema}


def write_schema_files(outdir: Path) -> None:
    schemas = outdir / "schemas"
    schemas.mkdir(exist_ok=True)
    for name, doc in schema_documents().items():
        (schemas / name).write_text(json.dumps(doc, indent=2), encoding="utf-8")


def validate_schema_files(packet: Path) -> list[str]:
    errors: list[str] = []
    for name, expected in schema_documents().items():
        path = packet / "schemas" / name
        if not path.exists():
            errors.append(f"schemas/{name} missing")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"schemas/{name} invalid JSON: {exc}")
            continue
        for key in ["$schema", "title", "type"]:
            if key not in data:
                errors.append(f"schemas/{name} missing key: {key}")
        if name == "proof.schema.json" and "packet_id" not in data.get("properties", {}):
            errors.append("schemas/proof.schema.json missing proof contract properties")
        if name != "proof.schema.json" and data.get("title") != expected.get("title"):
            errors.append(f"schemas/{name} title mismatch")
    return errors
