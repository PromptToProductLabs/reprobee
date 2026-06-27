from __future__ import annotations

import json
import re
from pathlib import Path
from string import Template
from typing import Any

from .models import validate_proof_dict
from .utils import sha256_text

TEMPLATE_DIR = Path(__file__).with_name("templates")

RISK_RULES = [
    ("resolution.unverified", re.compile(r"\b(fixed|resolved|working now|patched|deployed)\b", re.I), "Resolution claims require a verification note.", "We are testing a fix and will confirm once verified."),
    ("root-cause.unsupported", re.compile(r"\b(root cause|caused by|due to)\b", re.I), "Root-cause claims require investigation or reproduction evidence.", "Based on what you shared, we are investigating the likely failing path."),
    ("refund-sla.policy-needed", re.compile(r"\b(refund|credit|sla|service level|policy)\b", re.I), "Refund, credit, SLA, and policy commitments require explicit policy approval.", "We are reviewing this under our support policy and will follow up."),
    ("security-privacy.approval-needed", re.compile(r"\b(breach|data loss|pii|vulnerability|secure|no data was)\b", re.I), "Security/privacy claims require explicit human approval.", "We are reviewing the security/privacy impact and will share confirmed details."),
    ("timeline-eta.unsupported", re.compile(r"\b(today|tomorrow|by eod|guarantee|never|always|will not happen again)\b", re.I), "ETA and universal guarantee claims require an approved commitment.", "We will confirm timing once the fix has been verified."),
]
SAFE_LANGUAGE = re.compile(r"\b(investigating|testing|will confirm|based on what you shared|next step|looking into|once verified)\b", re.I)


def sentence_spans(text: str) -> list[tuple[int, int, str]]:
    spans = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        parts = re.split(r"(?<=[.!?])\s+", line.strip())
        cursor = 0
        for part in parts:
            if not part:
                continue
            col = line.find(part, cursor) + 1
            cursor = col - 1 + len(part)
            spans.append((lineno, max(col, 1), part.strip()))
    return spans


def load_proof_contract(packet: Path) -> dict[str, Any]:
    proof_path = packet / "proof.json"
    data = json.loads(proof_path.read_text(encoding="utf-8"))
    return validate_proof_dict(data).model_dump()


def load_verification_notes(packet: Path) -> list[dict[str, str]]:
    proof = packet / "proof.json"
    if not proof.exists():
        return []
    try:
        return load_proof_contract(packet).get("verification_notes", [])
    except Exception:
        return []


def diagnostics_for_reply(reply_path: Path, packet: Path | None = None) -> list[dict[str, Any]]:
    text = reply_path.read_text(encoding="utf-8")
    notes = load_verification_notes(packet) if packet else []
    has_verification = bool(notes)
    diags = []
    for line, col, sent in sentence_spans(text):
        if SAFE_LANGUAGE.search(sent):
            continue
        for rule_id, regex, why, rewrite in RISK_RULES:
            if regex.search(sent):
                if has_verification and rule_id in {"resolution.unverified", "root-cause.unsupported"} and not re.search(r"never|always|guarantee|will not happen again", sent, re.I):
                    continue
                fp = sha256_text(f"{reply_path}|{line}|{rule_id}|{sent}")[:16]
                diags.append({"id": f"C{len(diags)+1}", "text": sent, "claim_type": rule_id.split(".")[0], "rule_id": rule_id, "support": "blocked", "location": {"path": str(reply_path), "line": line, "column": col}, "evidence": [], "why": why, "evidence_needed": "Add a human verification/bless note or remove/soften the claim.", "safe_rewrite": rewrite, "fingerprint": fp})
                break
    return diags


def _redline_claim_md(claim: dict[str, Any]) -> str:
    loc = claim["location"]
    return (
        f"- `{loc['path']}:{loc['line']}:{loc['column']}` **{claim['rule_id']}**\n"
        f"  - Original: “{claim['text']}”\n"
        f"  - Why: {claim['why']}\n"
        f"  - Evidence needed: {claim['evidence_needed']}\n"
        f"  - Safe rewrite: “{claim['safe_rewrite']}”\n"
        f"  - Fingerprint: `{claim['fingerprint']}`"
    )


def render_redlines(claims: list[dict[str, Any]]) -> str:
    blocked = [c for c in claims if c.get("support") == "blocked"]
    needs_human = [c for c in claims if c.get("support") == "needs-human"]
    inferred = [c for c in claims if c.get("support") == "inferred"]
    supported = [c for c in claims if c.get("support") == "supported"]
    blocked_claims_md = "\n".join(_redline_claim_md(c) for c in blocked) or "- None."
    needs_human_md = "\n".join(_redline_claim_md(c) for c in needs_human) or "- None beyond blocked claims above."
    safe_rewrites_md = "\n".join(f"- {c['safe_rewrite']}" for c in blocked + needs_human) or "- None needed."
    evidence_gaps_md = (
        "\n".join(f"- {c['evidence_needed']} ({c['rule_id']})" for c in blocked + needs_human)
        or "- No evidence gaps detected."
    )
    template = Template((TEMPLATE_DIR / "claim-redlines.md.tmpl").read_text(encoding="utf-8"))
    return template.safe_substitute(
        supported_count=len(supported),
        inferred_count=len(inferred),
        needs_human_count=len(needs_human),
        blocked_count=len(blocked),
        blocked_claims_md=blocked_claims_md,
        needs_human_md=needs_human_md,
        safe_rewrites_md=safe_rewrites_md,
        evidence_gaps_md=evidence_gaps_md,
    )
