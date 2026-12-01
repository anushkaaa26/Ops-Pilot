from fastapi.testclient import TestClient
from opspilot.api.main import app
from opspilot.safety.redactor import BankingPIIRedactor
from opspilot.safety.audit import AppendOnlyAuditLogger, create_jwt_token

client = TestClient(app)


def test_pii_redaction_blocks_banking_identifiers():
    redactor = BankingPIIRedactor()
    raw = "Customer Rajesh (email: rajesh@bank.com, PAN: ABCDE1234F, IBAN: DE89370400440532013000) wire stuck."
    cleaned, counts = redactor.redact(raw)
    assert "ABCDE1234F" not in cleaned
    assert "DE89370400440532013000" not in cleaned
    assert counts["IN_PAN"] == 1
    assert counts["BANK_IBAN"] == 1


def test_audit_log_hash_chain(tmp_path):
    logger = AppendOnlyAuditLogger(log_path=tmp_path / "audit.jsonl")
    r1 = logger.log_event("u1", "analyst", "TRIAGE", "triage", {"id": 1})
    r2 = logger.log_event("u2", "approver", "APPROVE", "rca", {"id": 1})
    assert r2["prev_hash"] == r1["record_hash"]


def test_api_triage_and_knowledge_refusal():
    resp = client.post("/triage", json={
        "title": "SEPA transfer 504",
        "description": "Customer PAN ABCDE1234F had SEPA instant credit transfer failing with HTTP 504 timeout",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["category"] == "PAYMENTS_SEPA"
    assert data["pii_redacted_counts"].get("IN_PAN") == 1

    ask_refuse = client.post("/knowledge/ask", json={"query": "What is the weather in Paris today?"})
    assert ask_refuse.status_code == 200
    assert ask_refuse.json()["refused"] is True


def test_rbac_blocks_viewer_and_allows_approver():
    viewer_token = create_jwt_token("user_viewer", "viewer")
    r_denied = client.post("/incidents/INC-101/approve", headers={"Authorization": f"Bearer {viewer_token}"})
    assert r_denied.status_code == 403

    approver_token = create_jwt_token("user_approver", "approver")
    r_ok = client.post("/incidents/INC-101/approve", headers={"Authorization": f"Bearer {approver_token}"})
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "approved"
