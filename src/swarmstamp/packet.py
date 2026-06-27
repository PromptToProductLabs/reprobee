from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from string import Template
from typing import Any

from .claims import render_redlines
from .diagnostics import to_rdjson, to_sarif
from .models import validate_proof_dict
from .parsing import URL_RE
from .privacy import render_privacy_map
from .reprobee import render_case_binder
from .schemas import write_schema_files
from .utils import VERSION

TEMPLATE_DIR = Path(__file__).with_name("templates")


def render_template(name: str, **context: Any) -> str:
    template = Template((TEMPLATE_DIR / name).read_text(encoding="utf-8"))
    return template.safe_substitute({key: str(value) for key, value in context.items()})


def render_outputs(
    outdir: Path,
    packet_id: str,
    source_path: Path,
    source_url: str | None,
    source_sha: str,
    policy_sha: str,
    quotes: list[dict[str, Any]],
    redacted_quotes: list[dict[str, Any]],
    facts: list[dict[str, Any]],
    missing: list[str],
    score: str,
    customer: str | None,
    area: str | None,
    severity: str | None,
    privacy_items: list[dict[str, Any]],
    claims: list[dict[str, Any]],
) -> None:
    links = sorted({m.group(0) for q in quotes for m in URL_RE.finditer(q["text"])})
    tags = {tag for q in quotes for tag in q["tags"]}
    budget = {
        "quotes": len(quotes),
        "signals": len(tags),
        "links": len(links),
        "missing_facts": len(missing),
        "blocked_claims": len(claims),
    }
    now = datetime.now(timezone.utc).isoformat()
    proof = {
        "packet_id": packet_id,
        "source": {"path": str(source_path), "source_url": source_url or "", "sha256": source_sha, "captured_at": now},
        "policy": {
            "path": "support-policy.yml",
            "version": "default-v0",
            "sha256": policy_sha,
            "claim_packs": ["resolution", "root-cause", "refund-sla", "security-privacy", "timeline-eta"],
        },
        "stamp_score": score.lower().replace(" ", "_"),
        "evidence_budget": budget,
        "quotes": quotes,
        "facts": facts,
        "claims": claims,
        "diagnostics": {
            "claim_redlines": "claim-redlines.md",
            "sarif": "diagnostics/swarmstamp.sarif",
            "rdjson": "diagnostics/reviewdog-rdjson.json",
        },
        "verification_notes": [],
    }
    proof = validate_proof_dict(proof).model_dump()
    (outdir / "proof.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")
    write_schema_files(outdir)
    (outdir / "privacy-map.yml").write_text(render_privacy_map(packet_id, privacy_items, quotes), encoding="utf-8")

    lock_lines = [
        f"packet_id: {packet_id}",
        f"source_sha256: \"{source_sha}\"",
        f"policy_sha256: \"{policy_sha}\"",
        "quote_ids:",
    ]
    for q in quotes:
        lock_lines.append(f"  {q['id']}: \"{q['speaker']}|{q['timestamp']}|{q['text'].replace(chr(34), chr(39))}\"")
    lock_lines += ["claim_fingerprints:"] + ([f"  {c['id']}: \"{c['fingerprint']}\"" for c in claims] or ["  {}"])
    lock_lines += ["verification_notes: []", f"generated_with: swarmstamp {VERSION}"]
    (outdir / "evidence.lock.yml").write_text("\n".join(lock_lines) + "\n", encoding="utf-8")

    facts_md = "\n".join(f"- {f['text']} ({', '.join(f['evidence']) or f['status']})" for f in facts) or "- No supported facts yet."
    redacted_by_id = {q["id"]: q["text"] for q in redacted_quotes}
    redacted_facts_md = (
        "\n".join(
            f"- {redacted_by_id.get(f['evidence'][0], f['text']) if f.get('evidence') else f['text']} ({', '.join(f['evidence']) or f['status']})"
            for f in facts
        )
        or "- No supported facts yet."
    )
    missing_md = "\n".join(f"- {m}" for m in missing) or "- None detected."
    quotes_md = "\n".join(f"- **{q['id']}** {q['speaker']} {q['timestamp']}: {q['text']} _[{', '.join(q['tags'])}]_" for q in quotes)
    redacted_quotes_md = "\n".join(f"- **{q['id']}** {q['speaker']}: {q['text']}" for q in redacted_quotes)
    claim_summary = f"{len(claims)} blocked / 0 needs-human / {max(0, len(facts))} supported facts"
    title = f"{customer or 'Support'} {area or 'incident'} proof envelope".strip().title()
    repro_clues_md = "\n".join(
        f"- {q['id']}: {q['text']}" for q in quotes if set(q["tags"]) & {"repro", "error", "environment"}
    )
    environment_md = "\n".join(
        f"- {q['id']}: {q['text']}" for q in redacted_quotes if "environment" in q["tags"] or "link" in q["tags"]
    )
    context = {
        "title": title,
        "score": score,
        "quote_count": budget["quotes"],
        "signal_count": budget["signals"],
        "link_count": budget["links"],
        "missing_count": budget["missing_facts"],
        "blocked_count": budget["blocked_claims"],
        "source_sha": source_sha,
        "customer_label": customer or "the customer",
        "area_label": area or "unknown area",
        "area_plain": area or "unknown",
        "severity_label": severity or "unspecified",
        "facts_md": facts_md,
        "redacted_facts_md": redacted_facts_md,
        "missing_md": missing_md,
        "quotes_md": quotes_md,
        "redacted_quotes_md": redacted_quotes_md,
        "claim_summary": claim_summary,
        "repro_clues_md": repro_clues_md,
        "environment_md": environment_md,
    }

    (outdir / "proof-packet.md").write_text(render_template("proof-packet.md.tmpl", **context), encoding="utf-8")
    (outdir / "repro-capsule.md").write_text(render_template("repro-capsule.md.tmpl", **context), encoding="utf-8")
    (outdir / "claim-redlines.md").write_text(render_redlines(claims), encoding="utf-8")
    render_case_binder(outdir, packet_id, source_path, source_sha, quotes, redacted_quotes, facts, missing, score, customer, area, severity, claims)

    diagnostics_dir = outdir / "diagnostics"
    diagnostics_dir.mkdir(exist_ok=True)
    (diagnostics_dir / "swarmstamp.sarif").write_text(json.dumps(to_sarif(claims), indent=2), encoding="utf-8")
    (diagnostics_dir / "reviewdog-rdjson.json").write_text(json.dumps(to_rdjson(claims), indent=2), encoding="utf-8")

    adapters = outdir / "adapters"
    adapters.mkdir(exist_ok=True)
    issue = render_template("github-issue-body.md.tmpl", **context)
    (adapters / "github-issue-body.md").write_text(issue, encoding="utf-8")
    (adapters / "linear-issue-body.md").write_text(issue.replace("# ", "# Linear: ", 1), encoding="utf-8")
    (adapters / "pre-commit-snippet.yaml").write_text(render_template("pre-commit-snippet.yaml.tmpl"), encoding="utf-8")
    (adapters / "github-actions-snippet.yml").write_text(render_template("github-actions-snippet.yml.tmpl"), encoding="utf-8")
