# OpsPilot — Banking AIOps & Governance Platform

**Live Demo:** [https://ops-pilot-sigma-seven.vercel.app/](https://ops-pilot-sigma-seven.vercel.app/)

**OpsPilot** is an end-to-end AIOps platform engineered for regulated banking IT operations. Instead of treating GenAI as an unmeasured prompt wrapper, OpsPilot pairs a **FastAPI** backend, modular ML/statistical and **LangGraph** root-cause workflows, and banking governance controls (**Microsoft Presidio** PII redaction, **JWT** role-based access control, **SHA-256** hash-chained audit logs, and **human approval gates**) with a **Next.js** operations workbench.

## Why We Built OpsPilot

Large banking IT teams support mission-critical workloads around the clock—payments (SEPA and SWIFT), core ledgers and relational databases, identity/authentication services, event streaming, batch reconciliations, container ingress, and reporting pipelines. Under high traffic or cascading faults, engineers face four recurring bottlenecks:

1. **Noisy, Ambiguous, or Multi-Symptom Tickets:** Incident descriptions often blend symptoms across layers or contain sensitive customer/financial identifiers, making blind auto-routing risky.
2. **Runbook Lookup & Hallucination Risk:** Engineers need grounded recovery steps with citations and explicit refusal when no relevant runbook exists.
3. **Hidden Telemetry Spikes:** Periodic traffic patterns can mask abnormal spikes or capacity pressure without seasonal decomposition and outlier detection.
4. **Alert Storms:** A single upstream fault can trigger dozens or hundreds of downstream alerts, hiding the true root cause in noise.

## Architecture & What Each Component Does

- **Safety & Governance (`opspilot/src/opspilot/safety/`)**: `BankingPIIRedactor` (`redactor.py`) masks sensitive entities plus custom banking pattern recognizers (`IN_PAN`, `IN_GOV_ID`, `BANK_IBAN`) before downstream processing; `AppendOnlyAuditLogger` & RBAC (`audit.py`) enforce JWT role checks (such as gating remediation approvals to `approver`) and write tamper-evident JSONL entries chained via `prev_hash` and SHA-256 `record_hash`.
- **Ticket Triage (`opspilot/src/opspilot/triage/classifier.py`)**: Benchmarks a TF-IDF + Logistic Regression baseline against character n-gram SVD + Logistic Regression and structured multi-issue disambiguation, routing low-confidence tickets (`< 0.70`) to `HUMAN_TRIAGE_QUEUE`.
- **Hybrid Knowledge Assistant (`opspilot/src/opspilot/knowledge/retriever.py`)**: Combines BM25 and dense/TF-IDF similarity via Reciprocal Rank Fusion (RRF) and overlap reranking over operational runbooks, returning source citations above threshold or explicitly refusing (`"no relevant runbook found"`) below threshold.
- **Anomaly Detection (`opspilot/src/opspilot/anomaly/detector.py`)**: Runs `IsolationForest` and `STL` seasonal decomposition + MAD robust z-scores (`±1` timestamp tolerance window) to score precision, recall, and F1.
- **Alert Storm Correlation (`opspilot/src/opspilot/correlation/correlator.py`)**: Groups time-proximate alerts along a `NetworkX` directed service dependency graph to surface upstream root candidates and compute noise reduction.
- **Read-Only RCA Agent (`opspilot/src/opspilot/agent/rca.py`)**: Uses a `LangGraph` `StateGraph` (`get_alerts` -> `query_metrics` -> `search_runbooks` -> `synthesize_root_cause`) over read-only tools and enforces `requires_human_approval: True` before remediation sign-off.
- **FastAPI Service & Evaluation Harness (`opspilot/src/opspilot/api/main.py`, `opspilot/src/opspilot/eval/run_all.py`, `opspilot/tests/test_opspilot.py`)**: Exposes `/health`, `/triage`, `/knowledge/ask`, `/alerts/correlate`, `/incidents/{incident_id}/rca`, and `/incidents/{incident_id}/approve`, backed by Pytest tests, Ruff linting, CI workflows, and reproducible evaluation reports.
- **Next.js Operations Dashboard (`opspilot-web/`)**: Built with Next.js (App Router), TypeScript, Tailwind CSS, Recharts, and Lucide React, wired to `NEXT_PUBLIC_API_URL` with clean local fallback support for standalone previews.

## Key Engineering Issues Solved During Setup

- **Package & Directory Layout (`opspilot/src` vs. Repo Root):** Resolved `ModuleNotFoundError` when running Uvicorn/Pytest by passing `PYTHONPATH=opspilot/src` and installing the package in editable mode.
- **Presidio & spaCy Model Dependencies:** Installed `presidio-analyzer`, `presidio-anonymizer`, and `en_core_web_lg` so PII redaction initializes cleanly on startup.
- **Frontend Build, JSX & CSS Pipeline:** Fixed raw `>` characters in JSX text, aligned Tailwind v4 / PostCSS configuration and `.next` build caches, and resolved port `3000` collisions so `npm run build` and `next dev` run cleanly.
- **Clean Git Push & Vercel Root Directory:** Removed nested `.git` folders, added a root `.gitignore`, pushed to `anushkaaa26/Ops-Pilot`, and configured Vercel with **Root Directory** set to `opspilot-web`.

## Local Quickstart

### 1. Backend (FastAPI on `http://127.0.0.1:8000`)

```bash
cd /Users/anushkadhiman/OpsPilot
PYTHONPATH=opspilot/src uvicorn opspilot.api.main:app --reload --port 8000
2. Frontend (opspilot-web on http://localhost:3000)
Bash
cd /Users/anushkadhiman/OpsPilot/opspilot-web
echo "NEXT_PUBLIC_API_URL=[http://127.0.0.1:8000](http://127.0.0.1:8000)" > .env.local
npm install
npx next dev -p 3000
Deployment
Frontend (Vercel): Deployed from anushkaaa26/Ops-Pilot with Root Directory set to opspilot-web at https://ops-pilot-sigma-seven.vercel.app/.

Future Production Iterations: Wire persistent Qdrant vector storage, PostgreSQL state/audit persistence, private/VPC-hosted LLM endpoints, and live backend connectivity in production.
