# Product Rationale: ReproBee

## Product

**ReproBee** turns messy customer support threads into clean case binders your team can reuse.

## Audience

Support leads, founders, customer success owners, and non-technical operators at small B2B software companies.

They do not want an “AI support agent.” They want a practical way to know:

- what the customer actually reported
- what evidence exists
- what private information should not be pasted around
- what an engineer or coding tool needs next
- whether a customer reply is safe to send

## Problem statement

Customer issues often live in Slack, Discord, email, Intercom, GitHub, Linear, and memory. When someone tries to resolve the issue, the team usually copies fragments into a ticket and hopes the summary is accurate.

That workflow breaks down when:

- a customer thread contains secrets or private identifiers
- the issue needs a clean handoff to an engineer or coding agent
- the team wants to reuse the same case as a future regression example
- someone wants to tell the customer “fixed” before proof exists

## Solution

ReproBee creates a local, printable case binder from a pasted support thread.

The binder has four human-readable tabs:

1. **Story** — what happened, with quote IDs.
2. **Proof** — what evidence supports the facts.
3. **Handoff** — a paste-ready task card for an engineer, GitHub/Linear ticket, or coding tool.
4. **Score** — a reply-safety checklist that flags unsupported customer-facing claims.

Technical artifacts are saved beside the binder for builders: `proof.json`, `privacy-map.yml`, SARIF/reviewdog diagnostics, schema files, and issue adapters.

## Why this fits Vinay's goals

This is a strong **From Prompt to Product** proof piece because it connects a market concept to a working prototype:

- **Concept to learn:** proof before automation.
- **Audience:** non-technical support/business operators.
- **Product wedge:** turn one messy thread into a reusable proof binder.
- **Working artifact:** local CLI + printable HTML binder + claim checker.
- **Newsletter angle:** as AI agents enter workflows, the scarce skill is not prompting — it is packaging work with evidence, privacy, and clear stop conditions.

## Market signal

AI/coding agents are increasingly entering Slack, GitHub, and support workflows. But most teams still hand them messy context.

That creates a need for a pre-agent layer:

> Before asking a tool or teammate to solve the issue, package the case so the facts, privacy boundaries, and proof gaps are visible.

## Non-AI positioning

Public copy should say:

> A local case-binder tool for turning messy support threads into clean proof, handoff, and reply-check packets.

Avoid:

- AI assistant
- AI copilot
- autonomous support bot
- magic bug fixer
- AI support platform

## UI DNA

- **Metaphor:** customer issue case binder / QA evidence folder
- **Primary surface:** printable document binder with tabs
- **Layout type:** case-file/folder-first
- **Visual style:** manila folder, red pencil, proof stamps, office paperwork
- **Signature interaction:** stamp claims as `Do not send`, `Needs proof`, `Ready to hand off`, or `Safe to answer`
- **Visual constraint:** every screen must look printable; no dashboards, chat bubbles, glowing cards, or AI gradients

## What the prototype proves

The prototype proves that a support thread can be transformed into:

- a readable summary for non-technical review
- a privacy-aware handoff card
- a structured proof packet
- a claim linter for customer replies
- durable artifacts that can be committed to a repo

No API key, account, Slack OAuth, hosted backend, or LLM call is required.

## Newsletter thesis

The newsletter should not be “I built a support CLI.”

The stronger thesis is:

> In agentic workflows, the winning product may not be the agent. It may be the evidence layer that makes agents safer to use.
