from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .diagnostics import validate_diagnostic_exports
from .parsing import BEARER_RE, EMAIL_RE, SLACK_URL_RE, TOKEN_RE
from .schemas import validate_schema_files

REQUIRED_MARKDOWN_SECTIONS = {
    "proof-packet.md": ["## TLDR", "## Confirmed facts", "## Missing facts / customer questions", "## Evidence highlights", "## Claim Firewall summary", "## Definition of done"],
    "repro-capsule.md": ["## Goal", "## Evidence budget", "## Facts you may rely on", "## Quotes", "## Allowed actions", "## Disallowed actions", "## Stop conditions", "## Expected output"],
    "claim-redlines.md": ["## Blocked claims", "## Needs human review", "## Safe rewrites", "## Evidence gaps", "## Diagnostics"],
}

REQUIRED_PACKET_FILES = ["proof.json", "proof-packet.md", "repro-capsule.md", "claim-redlines.md", "evidence.lock.yml", "privacy-map.yml", "schemas/proof.schema.json", "schemas/sarif-lite.schema.json", "schemas/rdjson-lite.schema.json"]


def _extract_indented_keys(text: str, parent: str) -> set[str]:
    keys: set[str] = set()
    in_parent = False
    for line in text.splitlines():
        if line.startswith(f"{parent}:"):
            in_parent = True
            continue
        if in_parent and line and not line.startswith(" "):
            break
        if in_parent:
            match = re.match(r"^\s{2}([A-Za-z0-9_\-]+):", line)
            if match and match.group(1) != "{}":
                keys.add(match.group(1))
    return keys


def validate_packet_artifacts(packet: Path, proof: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for rel in REQUIRED_PACKET_FILES:
        if not (packet / rel).exists():
            errors.append(f"missing required file: {rel}")

    for rel, sections in REQUIRED_MARKDOWN_SECTIONS.items():
        path = packet / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for section in sections:
            if section not in text:
                errors.append(f"{rel} missing section: {section}")

    lock_path = packet / "evidence.lock.yml"
    if lock_path.exists():
        lock_text = lock_path.read_text(encoding="utf-8")
        for key in ["packet_id:", "source_sha256:", "policy_sha256:", "quote_ids:", "claim_fingerprints:", "verification_notes:", "generated_with:"]:
            if key not in lock_text:
                errors.append(f"evidence.lock.yml missing key: {key.rstrip(':')}")
        expected_quote_ids = {q["id"] for q in proof.get("quotes", [])}
        locked_quote_ids = _extract_indented_keys(lock_text, "quote_ids")
        missing_quote_ids = sorted(expected_quote_ids - locked_quote_ids)
        if missing_quote_ids:
            errors.append(f"evidence.lock.yml missing quote IDs: {', '.join(missing_quote_ids)}")

    privacy_path = packet / "privacy-map.yml"
    if privacy_path.exists():
        privacy_text = privacy_path.read_text(encoding="utf-8")
        for key in ["packet_id:", "redaction_policy:", "items:", "prompt_injection_warnings:"]:
            if key not in privacy_text:
                errors.append(f"privacy-map.yml missing key: {key.rstrip(':')}")
        item_keys = _extract_indented_keys(privacy_text, "items")
        for item_key in item_keys:
            item_block = re.search(rf"^\s{{2}}{re.escape(item_key)}:\n((?:\s{{4}}.+\n?)*)", privacy_text, re.M)
            block = item_block.group(1) if item_block else ""
            for subkey in ["placeholder:", "type:", "source_quote:", "value_sha256:", "reveal:"]:
                if subkey not in block:
                    errors.append(f"privacy-map.yml item {item_key} missing key: {subkey.rstrip(':')}")

    capsule_path = packet / "repro-capsule.md"
    if capsule_path.exists():
        capsule = capsule_path.read_text(encoding="utf-8")
        if any(pattern.search(capsule) for pattern in [EMAIL_RE, BEARER_RE, TOKEN_RE, SLACK_URL_RE]):
            errors.append("repro-capsule.md contains raw PII/secret material")

    errors.extend(validate_diagnostic_exports(packet, proof))
    errors.extend(validate_schema_files(packet))
    return errors
