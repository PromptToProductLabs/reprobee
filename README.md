# ReproBee

**Turn messy customer support threads into clean case binders your team can reuse.**

ReproBee is a local-first tool for support leads, founders, customer success owners, and non-technical operators who need to turn a chaotic Slack/email/Discord support thread into a clear, printable case file.

It does **not** try to answer the customer for you. It helps you see:

- what the customer actually said
- what proof exists
- what private information must be covered
- what is safe to hand off to an engineer or coding tool
- what claims should **not** be sent to the customer yet

![ReproBee case binder screenshot](docs/screenshots/landing-overview.png)

## The problem

Support issues often start as long, messy threads. By the time someone investigates, the facts are scattered across chat, screenshots, tickets, guesses, and memory.

That creates three risks:

1. **Bad handoffs** — engineers get vague summaries instead of evidence.
2. **Privacy leaks** — customer emails, tenant IDs, tokens, and private links get pasted into the wrong tool.
3. **Overconfident replies** — teams say “fixed” or “root cause found” before the proof is actually there.

## The solution

ReproBee turns one pasted support thread into a four-tab case binder:

| Binder tab | What it answers |
|---|---|
| **Story** | What happened, in plain English? |
| **Proof** | Which quotes/facts support the case? |
| **Handoff** | What can an engineer or coding tool use safely? |
| **Score** | Is the customer reply safe to send? |

Behind the scenes, ReproBee also creates structured proof files for technical teams: JSON contracts, privacy maps, SARIF/reviewdog diagnostics, GitHub/Linear issue bodies, and schema files.

## 60-second journey

```bash
PYTHONPATH=src python3 -m swarmstamp capture examples/secret-bearing-thread.txt \
  --customer Acme --area auth --severity high --out ./runs

# Open the printable binder
firefox ./runs/acme-secret-bearing-thread/binder.html

# Copy the engineering handoff
PYTHONPATH=src python3 -m swarmstamp brief ./runs/acme-secret-bearing-thread

# Check whether a proposed customer reply is safe
PYTHONPATH=src python3 -m swarmstamp score ./runs/acme-secret-bearing-thread \
  --answer examples/unsafe-reply.md
```

Expected result: ReproBee catches unsupported claims like “This is fixed now and will not happen again” and suggests safer wording.

## Quickstart

```bash
# Optional: create a virtualenv
python3 -m venv .venv
. .venv/bin/activate
pip install -e . pytest

# Run the demo
PYTHONPATH=src python3 -m swarmstamp init
PYTHONPATH=src python3 -m swarmstamp capture examples/secret-bearing-thread.txt --customer Acme --area auth --severity high --out ./runs
PYTHONPATH=src python3 -m swarmstamp validate ./runs/acme-secret-bearing-thread
PYTHONPATH=src python3 -m swarmstamp score ./runs/acme-secret-bearing-thread --answer examples/unsafe-reply.md

# Run tests
pytest -q
```

## User-facing commands

- `capture <thread.txt>` — creates the binder and proof packet.
- `brief <case-folder>` — prints the paste-ready handoff card.
- `score <case-folder> --answer reply.md` — checks a returned/customer reply for unsupported claims.
- `validate <case-folder>` — verifies that generated files still point to valid evidence.

Compatibility commands from the underlying proof engine are also available: `stamp`, `check`, `scrub`, `bless`, and `schema`.

## Outputs

Each case creates:

```text
runs/<case-id>/
  binder.html
  story.md
  proof.md
  handoff-card.md
  scorecard.md
  proof.json
  evidence.lock.yml
  privacy-map.yml
  claim-redlines.md
  adapters/github-issue-body.md
  adapters/linear-issue-body.md
  adapters/pre-commit-snippet.yaml
  adapters/github-actions-snippet.yml
  diagnostics/swarmstamp.sarif
  diagnostics/reviewdog-rdjson.json
  schemas/*.json
```

## Teachable concept

**Proof before automation.**

As more teams hand support work to coding agents and AI tools, the bottleneck is no longer “can the tool generate an answer?” It is whether the team gave the tool a clean, private, quote-backed case and checked the returned answer before sending it to a customer.

ReproBee demonstrates a practical pattern: before automating support, first create a reusable evidence packet.

## Product positioning

Public positioning:

> ReproBee is a local case-binder tool that turns messy support threads into clean proof, handoff, and reply-check packets.

Avoid calling it an AI assistant, AI copilot, or support bot. The value is not magic. The value is disciplined evidence, privacy, and safer customer communication.

## Docs

- Product rationale: [`docs/product-rationale.md`](docs/product-rationale.md)
- LinkedIn newsletter draft: [`docs/newsletter.md`](docs/newsletter.md)
- Screenshots: [`docs/screenshots/`](docs/screenshots/)

## License

MIT
