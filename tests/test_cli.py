import json
import subprocess
import sys
from pathlib import Path

from swarmstamp.models import validate_proof_dict

ROOT = Path(__file__).resolve().parents[1]
ENV = {"PYTHONPATH": str(ROOT / "src")}


def run_cmd(*args, check=True):
    proc = subprocess.run([sys.executable, "-m", "swarmstamp", *args], cwd=ROOT, env=ENV, text=True, capture_output=True)
    if check and proc.returncode != 0:
        raise AssertionError(f"command failed: {args}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return proc


def test_stamp_secret_thread_creates_privacy_safe_capsule(tmp_path):
    out = tmp_path / "runs"
    proc = run_cmd("stamp", "examples/secret-bearing-thread.txt", "--customer", "Acme", "--area", "auth", "--severity", "high", "--out", str(out))
    packet = out / "acme-secret-bearing-thread"
    assert "Stamp Score: Ready for Agent" in proc.stdout
    assert (packet / "proof.json").exists()
    assert (packet / "proof-packet.md").exists()
    assert (packet / "story.md").exists()
    assert (packet / "proof.md").exists()
    assert (packet / "handoff-card.md").exists()
    assert (packet / "scorecard.md").exists()
    assert (packet / "binder.html").exists()
    assert (packet / "binder-manifest.json").exists()
    assert "CASE BINDER" in (packet / "binder.html").read_text()
    assert "Problem:" in (packet / "binder.html").read_text()
    assert "Story" in (packet / "story.md").read_text()
    assert "jane.doe@acme.com" not in (packet / "handoff-card.md").read_text()
    assert "tenant_9f8e7d6c5b4a3a2a" not in (packet / "handoff-card.md").read_text()
    assert "tenant_9f8e7d6c5b4a3a2a" not in (packet / "scorecard.md").read_text()
    assert "Do not send" in (packet / "scorecard.md").read_text()
    assert (packet / "repro-capsule.md").exists()
    assert (packet / "privacy-map.yml").exists()
    capsule = (packet / "repro-capsule.md").read_text()
    assert "jane.doe@acme.com" not in capsule
    assert "acme.slack.com" not in capsule
    assert "[CUSTOMER_EMAIL_1]" in capsule
    privacy = (packet / "privacy-map.yml").read_text()
    assert "prompt_injection_warnings" in privacy
    proof = json.loads((packet / "proof.json").read_text())
    contract = validate_proof_dict(proof)
    assert contract.packet_id == "acme-secret-bearing-thread"
    assert proof["source"]["sha256"]
    assert proof["evidence_budget"]["quotes"] >= 5
    assert (packet / "diagnostics" / "swarmstamp.sarif").exists()
    assert (packet / "diagnostics" / "reviewdog-rdjson.json").exists()
    assert (packet / "adapters" / "linear-issue-body.md").exists()
    assert (packet / "adapters" / "pre-commit-snippet.yaml").exists()
    assert (packet / "adapters" / "github-actions-snippet.yml").exists()
    assert (packet / "schemas" / "proof.schema.json").exists()
    assert (packet / "schemas" / "sarif-lite.schema.json").exists()
    assert (packet / "schemas" / "rdjson-lite.schema.json").exists()
    proof_schema = json.loads((packet / "schemas" / "proof.schema.json").read_text())
    assert "packet_id" in proof_schema["properties"]


def test_check_unsafe_reply_fails_and_json_is_machine_readable(tmp_path):
    out = tmp_path / "runs"
    run_cmd("stamp", "examples/clear-bug-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    packet = out / "acme-clear-bug-thread"
    proc = run_cmd("check", "examples/unsafe-reply.md", "--packet", str(packet), check=False)
    assert proc.returncode == 1
    assert "Claim CI: FAIL" in proc.stdout
    assert "resolution.unverified" in proc.stdout
    proc_json = run_cmd("check", "examples/unsafe-reply.md", "--packet", str(packet), "--format", "json", check=False)
    data = json.loads(proc_json.stdout)
    assert data["status"] == "fail"
    assert data["diagnostics"][0]["location"]["line"] == 3
    proc_rdjson = run_cmd("check", "examples/unsafe-reply.md", "--packet", str(packet), "--format", "rdjson", check=False)
    rdjson = json.loads(proc_rdjson.stdout)
    assert rdjson["diagnostics"][0]["code"]["value"] == "resolution.unverified"


def test_bless_allows_verified_resolution_but_not_universal_guarantee(tmp_path):
    out = tmp_path / "runs"
    run_cmd("stamp", "examples/clear-bug-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    packet = out / "acme-clear-bug-thread"
    verified = tmp_path / "verified.md"
    verified.write_text("Hi Acme,\n\nThis is fixed now.\n")
    before = run_cmd("check", str(verified), "--packet", str(packet), check=False)
    assert before.returncode == 1
    run_cmd("bless", str(packet), "--note", "Patch reproduced and verified in staging", "--by", "vinay")
    after = run_cmd("check", str(verified), "--packet", str(packet), check=False)
    assert after.returncode == 0
    assert "PASS" in after.stdout
    unsafe = run_cmd("check", "examples/unsafe-reply.md", "--packet", str(packet), check=False)
    assert unsafe.returncode == 1
    assert "will not happen again" in unsafe.stdout


def test_reprobee_capture_brief_and_score_commands_are_plain_english(tmp_path):
    out = tmp_path / "runs"
    capture = run_cmd("capture", "examples/secret-bearing-thread.txt", "--customer", "Acme", "--area", "auth", "--severity", "high", "--out", str(out))
    packet = out / "acme-secret-bearing-thread"
    assert "ReproBee: acme-secret-bearing-thread" in capture.stdout
    assert "Binder: Story / Proof / Handoff / Score" in capture.stdout
    assert "Open:" in capture.stdout

    brief = run_cmd("brief", str(packet))
    assert "# Handoff Card" in brief.stdout
    assert "Copy this into GitHub, Linear, Slack, or an engineer/tool task" in brief.stdout
    assert "jane.doe@acme.com" not in brief.stdout

    score = run_cmd("score", str(packet), "--answer", "examples/unsafe-reply.md", check=False)
    assert score.returncode == 1
    assert "ReproBee score" in score.stderr
    assert "Claim CI: FAIL" in score.stdout


def test_scrub_command_outputs_redactions():
    proc = run_cmd("scrub", "examples/secret-bearing-thread.txt", "--format", "markdown")
    assert "jane.doe@acme.com" not in proc.stdout
    assert "[CUSTOMER_EMAIL_1]" in proc.stdout
    assert "Redactions:" in proc.stderr


def test_sarif_output_and_source_drift_warning(tmp_path):
    source = tmp_path / "thread.txt"
    source.write_text((ROOT / "examples" / "clear-bug-thread.txt").read_text())
    out = tmp_path / "runs"
    run_cmd("stamp", str(source), "--customer", "Acme", "--area", "auth", "--out", str(out))
    packet = out / "acme-thread"

    sarif_proc = run_cmd("check", "examples/unsafe-reply.md", "--packet", str(packet), "--format", "sarif", check=False)
    sarif = json.loads(sarif_proc.stdout)
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["results"][0]["partialFingerprints"]["claim"]

    source.write_text(source.read_text() + "\nAcme: New changed source line after packet generation.\n")
    drift_proc = run_cmd("check", "examples/safe-reply.md", "--packet", str(packet), check=False)
    assert drift_proc.returncode == 0
    assert "Source Drift: WARN" in drift_proc.stderr
    json_proc = run_cmd("check", "examples/safe-reply.md", "--packet", str(packet), "--format", "json", check=False)
    assert json.loads(json_proc.stdout)["source_drift"]["path"] == str(source)


def test_validate_command_passes_and_reports_contract_summary(tmp_path):
    out = tmp_path / "runs"
    run_cmd("stamp", "examples/clear-bug-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    packet = out / "acme-clear-bug-thread"
    proc = run_cmd("validate", str(packet))
    assert "Proof contract: PASS" in proc.stdout
    assert "stamp_score: ready_for_agent" in proc.stdout
    assert "Artifacts: PASS" in proc.stdout


def test_validate_fails_on_broken_lock_privacy_or_markdown_artifacts(tmp_path):
    out = tmp_path / "runs"
    run_cmd("stamp", "examples/secret-bearing-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    packet = out / "acme-secret-bearing-thread"

    (packet / "evidence.lock.yml").write_text("packet_id: acme-secret-bearing-thread\nquote_ids:\n  Q1: only-one\n")
    proc = run_cmd("validate", str(packet), check=False)
    assert proc.returncode == 1
    assert "evidence.lock.yml missing key: source_sha256" in proc.stderr
    assert "evidence.lock.yml missing quote IDs" in proc.stderr

    run_cmd("stamp", "examples/secret-bearing-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    (packet / "privacy-map.yml").write_text("packet_id: acme-secret-bearing-thread\nitems:\n  CUSTOMER_EMAIL_1:\n    placeholder: \"[CUSTOMER_EMAIL_1]\"\n")
    proc = run_cmd("validate", str(packet), check=False)
    assert proc.returncode == 1
    assert "privacy-map.yml missing key: redaction_policy" in proc.stderr
    assert "privacy-map.yml item CUSTOMER_EMAIL_1 missing key: type" in proc.stderr

    run_cmd("stamp", "examples/secret-bearing-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    (packet / "repro-capsule.md").write_text("# Repro Capsule\n\nraw jane.doe@acme.com\n")
    proc = run_cmd("validate", str(packet), check=False)
    assert proc.returncode == 1
    assert "repro-capsule.md missing section: ## Goal" in proc.stderr
    assert "repro-capsule.md contains raw PII/secret material" in proc.stderr


def test_schema_command_exports_offline_contracts(tmp_path):
    proc = run_cmd("schema", "proof")
    proof_schema = json.loads(proc.stdout)
    assert proof_schema["title"] == "ProofContract"
    assert "packet_id" in proof_schema["properties"]

    out = tmp_path / "schemas"
    proc = run_cmd("schema", "all", "--out", str(out))
    assert "Wrote 3 schemas" in proc.stdout
    assert json.loads((out / "sarif-lite.schema.json").read_text())["title"] == "SwarmStamp SARIF Lite"
    assert json.loads((out / "rdjson-lite.schema.json").read_text())["title"] == "SwarmStamp Reviewdog RDJSON Lite"


def test_validate_fails_on_broken_schema_files(tmp_path):
    out = tmp_path / "runs"
    run_cmd("stamp", "examples/clear-bug-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    packet = out / "acme-clear-bug-thread"
    (packet / "schemas" / "rdjson-lite.schema.json").write_text("{bad json")
    proc = run_cmd("validate", str(packet), check=False)
    assert proc.returncode == 1
    assert "schemas/rdjson-lite.schema.json invalid JSON" in proc.stderr


def test_validate_fails_on_broken_sarif_or_rdjson_exports(tmp_path):
    out = tmp_path / "runs"
    run_cmd("stamp", "examples/unverified-fix-claim-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    packet = out / "acme-unverified-fix-claim-thread"

    sarif_path = packet / "diagnostics" / "swarmstamp.sarif"
    sarif = json.loads(sarif_path.read_text())
    sarif["version"] = "2.0.0"
    sarif["runs"][0]["results"] = []
    sarif_path.write_text(json.dumps(sarif))
    proc = run_cmd("validate", str(packet), check=False)
    assert proc.returncode == 1
    assert "diagnostics/swarmstamp.sarif missing SARIF version 2.1.0" in proc.stderr
    assert "diagnostics/swarmstamp.sarif result count 0 does not match proof claims" in proc.stderr

    run_cmd("stamp", "examples/unverified-fix-claim-thread.txt", "--customer", "Acme", "--area", "auth", "--out", str(out))
    rdjson_path = packet / "diagnostics" / "reviewdog-rdjson.json"
    rdjson = json.loads(rdjson_path.read_text())
    rdjson["diagnostics"][0]["location"]["range"]["start"].pop("line")
    rdjson_path.write_text(json.dumps(rdjson))
    proc = run_cmd("validate", str(packet), check=False)
    assert proc.returncode == 1
    assert "diagnostics/reviewdog-rdjson.json diagnostic 1 missing line-anchored location" in proc.stderr
