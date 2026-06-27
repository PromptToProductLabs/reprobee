from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any


def _md_list(items: list[str], empty: str = "- None detected.") -> str:
    return "\n".join(f"- {item}" for item in items) if items else empty


def _quote_lines(quotes: list[dict[str, Any]], *, redacted: bool = False) -> str:
    lines = []
    for q in quotes:
        who = q.get("speaker") or "Unknown"
        ts = f" {q.get('timestamp')}" if q.get("timestamp") else ""
        tags = ", ".join(q.get("tags", []))
        lines.append(f"- **{q['id']}** {who}{ts}: {q['text']} _[{tags}]_")
    return "\n".join(lines) or "- No quotes captured."


def _fact_lines(facts: list[dict[str, Any]], redacted_quotes: list[dict[str, Any]] | None = None) -> str:
    if not facts:
        return "- No supported facts yet."
    redacted_by_id = {q["id"]: q["text"] for q in (redacted_quotes or [])}
    rows = []
    for f in facts:
        evidence = f.get("evidence") or []
        text = f.get("text", "")
        if evidence and evidence[0] in redacted_by_id:
            text = redacted_by_id[evidence[0]]
        rows.append(f"- **{f.get('id', 'F?')}** {text} ({', '.join(evidence) or f.get('status', 'unlinked')})")
    return "\n".join(rows)


def _public_redact(text: str) -> str:
    text = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[CUSTOMER_EMAIL]", text)
    text = re.sub(r"https://[A-Za-z0-9_-]+\.slack\.com/\S+", "[SLACK_URL]", text)
    text = re.sub(r"Bearer\s+[A-Za-z0-9._\-]{6,}[A-Za-z0-9_\-]", "[BEARER_TOKEN]", text, flags=re.I)
    text = re.sub(r"\b(?:sk|pk|ghp|xox[baprs]?|api[_-]?key|token)[A-Za-z0-9_\-]{12,}\b", "[TOKEN]", text, flags=re.I)
    text = re.sub(r"\b(?:tenant|workspace|org)[_-]?[A-Za-z0-9]{8,}\b", "[TENANT_ID]", text, flags=re.I)
    text = re.sub(r"\b[A-Fa-f0-9]{24,}\b", "[OPAQUE_ID]", text)
    return text


def _risk_rows(claims: list[dict[str, Any]]) -> str:
    if not claims:
        return "| Customer-facing claim | Stamp | Why | Safer wording |\n|---|---|---|---|\n| No risky claims found in the thread or answer yet. | Supported | No blocked claim patterns detected. | Keep wording factual and quote-backed. |"
    rows = ["| Customer-facing claim | Stamp | Why | Safer wording |", "|---|---|---|---|"]
    for c in claims:
        rows.append(
            "| "
            + " | ".join(
                html.escape(str(value)).replace("|", "\\|")
                for value in [
                    _public_redact(c.get("text", "")),
                    "Do not send",
                    c.get("evidence_needed", c.get("rule_id", "Needs proof")),
                    c.get("safe_rewrite", "Soften the claim and cite proof."),
                ]
            )
            + " |"
        )
    return "\n".join(rows)


def _stamp(score: str, missing: list[str], claims: list[dict[str, Any]]) -> str:
    if claims:
        return "Do not send"
    if missing:
        return "Needs proof"
    if "customer" in score.lower():
        return "Safe to answer"
    return "Ready to hand off"


def render_case_binder(
    outdir: Path,
    packet_id: str,
    source_path: Path,
    source_sha: str,
    quotes: list[dict[str, Any]],
    redacted_quotes: list[dict[str, Any]],
    facts: list[dict[str, Any]],
    missing: list[str],
    score: str,
    customer: str | None,
    area: str | None,
    severity: str | None,
    claims: list[dict[str, Any]],
) -> None:
    """Render ReproBee's non-technical four-tab case binder beside SwarmStamp contracts."""
    customer_label = customer or "the customer"
    area_label = area or "the affected product area"
    stamp = _stamp(score, missing, claims)
    title = f"{customer_label} {area_label} case binder".strip().title()
    story = f"""# Story — {title}

**Binder stamp:** {stamp}  
**Plain-English problem:** {customer_label} reported a support issue in {area_label}; the team needs a clean record of what was said, what is proven, and what is still missing before replying.  
**Source file:** `{source_path}`  
**Source hash:** `{source_sha}`

## What happened
{_fact_lines(facts, redacted_quotes)}

## Exact customer/team quotes
{_quote_lines(redacted_quotes)}

## Missing facts to ask before promising a fix
{_md_list(missing)}

## 60-second readout
- Read the supported facts above.
- Check whether any missing facts remain.
- Use `handoff-card.md` if the case is ready for an engineer or coding tool.
- Use `scorecard.md` before sending a customer reply.
"""
    proof = f"""# Proof — {title}

**Binder stamp:** {stamp}

## Proof attached to this case
{_fact_lines(facts, redacted_quotes)}

## Redacted evidence quotes
{_quote_lines(redacted_quotes)}

## Privacy check
- Handoff files use placeholders for obvious customer emails, tokens, Slack URLs, tenant IDs, and long opaque IDs.
- The local `privacy-map.yml` keeps the reversible map out of customer/tool handoffs.
- Prompt-injection-looking text is preserved as evidence but flagged in `privacy-map.yml`.

## Proof gaps
{_md_list(missing)}
"""
    handoff = f"""# Handoff Card — {title}

**Copy this into GitHub, Linear, Slack, or an engineer/tool task.**

## Goal
Reproduce and investigate the {area_label} issue for {customer_label} without relying on memory or raw private thread context.

## Binder stamp
{stamp}

## Known facts
{_fact_lines(facts, redacted_quotes)}

## Evidence to use
{_quote_lines(redacted_quotes)}

## Stop conditions
- Do not claim the issue is fixed until there is reproduction or verification proof.
- Do not make root-cause, SLA, refund, or customer-data exposure claims without explicit evidence.
- Ask for the missing facts below before sending a confident customer update.

## Missing facts
{_md_list(missing)}

## Related files
- `story.md`
- `proof.md`
- `scorecard.md`
- `proof.json`
- `privacy-map.yml`
"""
    scorecard = f"""# Scorecard — {title}

**Use this before sending a customer reply.**

## Current binder stamp
{stamp}

## Claim stamp table
{_risk_rows(claims)}

## Reply checklist
- [ ] Every fix/resolution claim has proof.
- [ ] Every root-cause claim has evidence or is softened.
- [ ] No private customer data, tokens, tenant IDs, or private Slack links are exposed.
- [ ] Missing facts are asked as questions, not hidden behind confident wording.
- [ ] The reply can be understood by the customer without internal jargon.

## Safer default wording
“We found the issue report and are checking it against the evidence we have. We will confirm once the fix is verified.”
"""
    for name, body in {
        "story.md": story,
        "proof.md": proof,
        "handoff-card.md": handoff,
        "scorecard.md": scorecard,
    }.items():
        (outdir / name).write_text(body, encoding="utf-8")

    tabs = [
        ("Story", story),
        ("Proof", proof),
        ("Handoff", handoff),
        ("Score", scorecard),
    ]
    sections = "\n".join(
        f'<section class="tab"><div class="tab-label">{html.escape(label)}</div><pre>{html.escape(body)}</pre></section>'
        for label, body in tabs
    )
    badge_class = "danger" if stamp == "Do not send" else "warn" if stamp == "Needs proof" else "ready"
    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} — ReproBee binder</title>
<style>
:root {{ --paper:#f8f1df; --folder:#d7a84f; --ink:#262015; --red:#a6382d; --green:#386c43; --line:#6f5b36; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:#ede0c0; color:var(--ink); font-family: Georgia, 'Times New Roman', serif; }}
.wrap {{ max-width:1040px; margin:28px auto; padding:0 18px; }}
.binder {{ background:var(--paper); border:2px solid var(--line); box-shadow:8px 10px 0 rgba(55,42,18,.28); padding:28px; position:relative; }}
.binder:before {{ content:'CASE BINDER'; position:absolute; top:-18px; left:22px; background:var(--folder); border:2px solid var(--line); padding:6px 18px; font:bold 13px system-ui,sans-serif; letter-spacing:.08em; }}
h1 {{ margin:12px 0 8px; font-size:36px; }}
.promise {{ font:18px/1.45 system-ui,sans-serif; max-width:760px; }}
.stamp {{ display:inline-block; transform:rotate(-3deg); border:4px solid currentColor; padding:9px 14px; margin:14px 0; font:bold 20px system-ui,sans-serif; text-transform:uppercase; letter-spacing:.07em; }}
.stamp.danger {{ color:var(--red); }} .stamp.warn {{ color:#9a681c; }} .stamp.ready {{ color:var(--green); }}
.grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin:20px 0; font-family:system-ui,sans-serif; }}
.card {{ border:1px solid var(--line); padding:12px; background:#fff8e8; }}
.card b {{ display:block; font-size:13px; text-transform:uppercase; letter-spacing:.06em; }}
.tab {{ margin:18px 0; border:1px solid var(--line); background:#fffaf0; }}
.tab-label {{ display:inline-block; background:var(--folder); border-right:1px solid var(--line); border-bottom:1px solid var(--line); padding:8px 16px; font:bold 14px system-ui,sans-serif; }}
pre {{ white-space:pre-wrap; font:15px/1.48 ui-monospace, SFMono-Regular, Menlo, monospace; margin:0; padding:16px; }}
.next {{ font-family:system-ui,sans-serif; border-top:2px solid var(--line); padding-top:16px; }}
@media print {{ body {{ background:white; }} .binder {{ box-shadow:none; }} }}
</style>
</head>
<body><main class="wrap"><article class="binder">
<h1>{html.escape(title)}</h1>
<p class="promise"><b>Problem:</b> important customer issues get buried in messy threads. <b>Solution:</b> ReproBee turns the thread into a printable Story, Proof, Handoff, and Score binder that shows what is safe to say next.</p>
<div class="stamp {badge_class}">{html.escape(stamp)}</div>
<div class="grid"><div class="card"><b>Audience</b>Support leads and founders</div><div class="card"><b>Current workaround</b>Copy/paste pieces into tickets</div><div class="card"><b>Outcome</b>Reusable case binder</div><div class="card"><b>Next action</b>Open Handoff or Score</div></div>
{sections}
<p class="next"><b>60-second journey:</b> paste thread → review sensitive bits → read Story/Proof → copy Handoff → check reply with Score.</p>
</article></main></body></html>"""
    (outdir / "binder.html").write_text(html_doc, encoding="utf-8")

    manifest = {
        "product": "ReproBee",
        "packet_id": packet_id,
        "stamp": stamp,
        "tabs": ["story.md", "proof.md", "handoff-card.md", "scorecard.md", "binder.html"],
        "source_hash": source_sha,
    }
    (outdir / "binder-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
