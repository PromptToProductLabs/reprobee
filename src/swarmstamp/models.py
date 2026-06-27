from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SourceInfo(BaseModel):
    path: str
    source_url: str = ""
    sha256: str = Field(min_length=64, max_length=64)
    captured_at: str


class PolicyInfo(BaseModel):
    path: str
    version: str
    sha256: str = Field(min_length=64, max_length=64)
    claim_packs: list[str]


class EvidenceBudget(BaseModel):
    quotes: int = Field(ge=0)
    signals: int = Field(ge=0)
    links: int = Field(ge=0)
    missing_facts: int = Field(ge=0)
    blocked_claims: int = Field(ge=0)


class Quote(BaseModel):
    id: str = Field(pattern=r"^Q\d+$")
    speaker: str
    timestamp: str = ""
    text: str
    tags: list[str]


class Fact(BaseModel):
    id: str
    text: str
    evidence: list[str]
    status: str


class Location(BaseModel):
    path: str
    line: int = Field(ge=1)
    column: int = Field(ge=1)


class ClaimDiagnostic(BaseModel):
    id: str = Field(pattern=r"^C\d+$")
    text: str
    claim_type: str
    rule_id: str
    support: Literal["supported", "inferred", "needs-human", "blocked"]
    location: Location
    evidence: list[str]
    why: str
    evidence_needed: str = ""
    safe_rewrite: str
    fingerprint: str


class DiagnosticPaths(BaseModel):
    claim_redlines: str
    sarif: str
    rdjson: str


class VerificationNote(BaseModel):
    note: str
    by: str
    at: str


class ProofContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    packet_id: str
    source: SourceInfo
    policy: PolicyInfo
    stamp_score: Literal["needs_facts", "ready_for_agent", "ready_for_customer"]
    evidence_budget: EvidenceBudget
    quotes: list[Quote]
    facts: list[Fact]
    claims: list[ClaimDiagnostic]
    diagnostics: DiagnosticPaths
    verification_notes: list[VerificationNote] = []


def validate_proof_dict(data: dict) -> ProofContract:
    """Validate and return the machine-readable Support Proof Envelope."""
    return ProofContract.model_validate(data)
