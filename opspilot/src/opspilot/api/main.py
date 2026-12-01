from pathlib import Path
from typing import List, Dict, Any
import pandas as pd
from fastapi import FastAPI, Depends
from pydantic import BaseModel
from opspilot.safety.redactor import BankingPIIRedactor
from opspilot.safety.audit import AppendOnlyAuditLogger, require_role
from opspilot.triage.classifier import TriageEngine
from opspilot.knowledge.retriever import HybridKnowledgeAssistant
from opspilot.correlation.correlator import AlertCorrelator

app = FastAPI(title="OpsPilot Banking AIOps API", version="0.1.0")

redactor = BankingPIIRedactor()
audit_logger = AppendOnlyAuditLogger()
triage_engine = TriageEngine()
correlator = AlertCorrelator()

if Path("data/tickets.csv").exists():
    df_init = pd.read_csv("data/tickets.csv")
    triage_engine.fit(df_init["description"].tolist(), df_init["category"].tolist())

knowledge_assistant = HybridKnowledgeAssistant() if Path("data/runbooks").exists() else None


class TicketRequest(BaseModel):
    title: str
    description: str


class AskRequest(BaseModel):
    query: str


class CorrelateRequest(BaseModel):
    alerts: List[Dict[str, Any]]


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "opspilot-banking-ai"}


@app.post("/triage")
def triage_ticket(req: TicketRequest) -> Dict[str, Any]:
    clean_desc, pii_counts = redactor.redact(f"{req.title}. {req.description}")
    result = triage_engine.predict_single(clean_desc, method="llm")
    result["pii_redacted_counts"] = pii_counts
    audit_logger.log_event("system_api", "analyst", "TRIAGE", "triage", {"category": result["category"], "pii": pii_counts})
    return result


@app.post("/knowledge/ask")
def ask_knowledge(req: AskRequest) -> Dict[str, Any]:
    clean_q, pii_counts = redactor.redact(req.query)
    res = knowledge_assistant.ask(clean_q)
    res["pii_redacted_counts"] = pii_counts
    audit_logger.log_event("system_api", "analyst", "KNOWLEDGE_ASK", "knowledge", {"refused": res["refused"]})
    return res


@app.post("/alerts/correlate")
def correlate_alerts(req: CorrelateRequest) -> Dict[str, Any]:
    return correlator.correlate(req.alerts)


@app.post("/incidents/{incident_id}/approve")
def approve_remediation(incident_id: str, user: Dict[str, str] = Depends(require_role(["approver"]))) -> Dict[str, Any]:
    record = audit_logger.log_event(user["sub"], user["role"], "HUMAN_APPROVAL", "rca_agent", {"incident_id": incident_id})
    return {"status": "approved", "incident_id": incident_id, "approved_by": user["sub"], "audit_hash": record["record_hash"]}

from opspilot.agent.rca import RCAAgent
rca_agent = RCAAgent()

@app.post("/incidents/{incident_id}/rca")
def run_rca(incident_id: str, req: TicketRequest) -> Dict[str, Any]:
    # 1. Redact any PII before it goes to the LangGraph Agent
    clean_desc, counts = redactor.redact(req.description)
    
    # 2. Run the LangGraph investigation
    result = rca_agent.investigate(incident_id, clean_desc)
    
    # 3. Log the read-only execution to the immutable audit log
    audit_logger.log_event("system_agent", "agent", "RCA_INVESTIGATION", "rca_agent", {"incident_id": incident_id})
    
    return result
