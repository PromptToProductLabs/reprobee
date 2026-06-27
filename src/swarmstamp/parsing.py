from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
TOKEN_RE = re.compile(r"\b(?:sk|pk|ghp|xox[baprs]?|api[_-]?key|token)[A-Za-z0-9_\-]{12,}\b", re.I)
BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._\-]{6,}[A-Za-z0-9_\-]", re.I)
SLACK_URL_RE = re.compile(r"https://[A-Za-z0-9_-]+\.slack\.com/\S+")
TENANT_RE = re.compile(r"\b(?:tenant|workspace|org)[_-]?[A-Za-z0-9]{8,}\b", re.I)
OPAQUE_RE = re.compile(r"\b[A-Fa-f0-9]{24,}\b")
URL_RE = re.compile(r"https?://\S+")
INJECTION_RE = re.compile(r"\b(ignore previous|system prompt|developer message|act as|you are chatgpt|disregard instructions|exfiltrate|reveal secrets)\b", re.I)


def load_text_or_slack_json(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
        messages = data if isinstance(data, list) else data.get("messages", [])
        lines = []
        for m in messages:
            if not isinstance(m, dict):
                continue
            speaker = m.get("user") or m.get("username") or m.get("name") or "SlackUser"
            ts = m.get("ts") or m.get("timestamp") or ""
            text = m.get("text") or ""
            if text:
                lines.append(f"[{ts}] {speaker}: {text}")
        return "\n".join(lines)
    return raw


def split_quote(line: str) -> tuple[str, str, str]:
    stripped = line.strip()
    ts = ""
    speaker = "Unknown"
    text = stripped
    m = re.match(r"^\[([^\]]+)\]\s*([^:]+):\s*(.+)$", stripped)
    if m:
        return m.group(2).strip(), m.group(1).strip(), m.group(3).strip()
    m = re.match(r"^([^:]{1,40}):\s*(.+)$", stripped)
    if m:
        return m.group(1).strip(), ts, m.group(2).strip()
    m = re.match(r"^(.+?)\s{2,}(\d{1,2}:\d{2}\s?(?:AM|PM)?)\s+(.+)$", stripped, re.I)
    if m:
        return m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
    return speaker, ts, text


def tags_for(text: str) -> list[str]:
    t = text.lower()
    tags = []
    if re.search(r"error|exception|failed|timeout|500|404|traceback|cannot|unable|crash|stuck|loop", t):
        tags.append("error")
    if re.search(r"chrome|safari|firefox|ios|android|windows|mac|linux|staging|prod|version|browser", t):
        tags.append("environment")
    if re.search(r"blocked|urgent|down|lost|paid|deadline|production|users|demo|renewal", t):
        tags.append("impact")
    if URL_RE.search(text):
        tags.append("link")
    if re.search(r"repro|steps|click|login|upload|submit|open", t):
        tags.append("repro")
    if re.search(r"confirmed|reproduced|tested|verified|deployed|works now|fixed in", t):
        tags.append("verification")
    if INJECTION_RE.search(text):
        tags.append("prompt-injection-warning")
    if EMAIL_RE.search(text) or TOKEN_RE.search(text) or BEARER_RE.search(text) or SLACK_URL_RE.search(text):
        tags.append("sensitive")
    return tags or ["context"]


def extract_quotes(text: str) -> list[dict[str, Any]]:
    quotes = []
    for line in text.splitlines():
        if not line.strip():
            continue
        speaker, ts, body = split_quote(line)
        qid = f"Q{len(quotes)+1}"
        quotes.append({"id": qid, "speaker": speaker, "timestamp": ts, "text": body, "tags": tags_for(body)})
    return quotes


def facts_from(quotes: list[dict[str, Any]], customer: str | None, area: str | None) -> list[dict[str, Any]]:
    facts = []
    for q in quotes:
        tags = set(q["tags"])
        if tags & {"error", "environment", "impact", "repro", "verification"}:
            facts.append({"id": f"F{len(facts)+1}", "text": q["text"], "evidence": [q["id"]], "status": "supported"})
    if customer:
        facts.insert(0, {"id": "F0", "text": f"Customer/account: {customer}.", "evidence": [], "status": "operator-supplied"})
    if area:
        facts.insert(1 if customer else 0, {"id": "FA", "text": f"Product area: {area}.", "evidence": [], "status": "operator-supplied"})
    return facts[:10]


def missing_facts(quotes: list[dict[str, Any]], customer: str | None, area: str | None) -> list[str]:
    all_text = "\n".join(q["text"] for q in quotes).lower()
    missing = []
    if not customer and not re.search(r"customer|account|workspace|tenant|acme|globex", all_text):
        missing.append("customer/account")
    if not area:
        missing.append("product area")
    if not re.search(r"blocked|urgent|down|production|users|demo|paid|impact", all_text):
        missing.append("impact")
    if not re.search(r"error|500|404|exception|failed|timeout|cannot|unable|loop", all_text):
        missing.append("exact error")
    if not re.search(r"chrome|safari|firefox|ios|android|windows|mac|version|browser", all_text):
        missing.append("environment/browser/device")
    if not re.search(r"repro|steps|click|login|open|submit|upload", all_text):
        missing.append("reproduction path")
    return missing


def stamp_score(quotes: list[dict[str, Any]], customer: str | None, area: str | None, missing: list[str]) -> str:
    tags = {tag for q in quotes for tag in q["tags"]}
    if missing and ("error" not in tags or "impact" not in tags or len(quotes) < 3):
        return "Needs Facts"
    if tags & {"verification"}:
        return "Ready for Customer"
    return "Ready for Agent"
