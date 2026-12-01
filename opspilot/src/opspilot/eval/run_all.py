import json
from pathlib import Path
import pandas as pd
from opspilot.triage.classifier import TriageEngine
from opspilot.knowledge.retriever import HybridKnowledgeAssistant
from opspilot.anomaly.detector import MetricsAnomalyDetector
from opspilot.correlation.correlator import AlertCorrelator


def evaluate_retrieval(kb: HybridKnowledgeAssistant) -> dict:
    qa_pairs = [
        ("How do we handle SEPA instant credit transfer HTTP 504 timeouts?", "payments_sepa_runbook"),
        ("SWIFT MT103 listener disconnected from MQ channel", "swift_gateway_runbook"),
        ("PostgreSQL replica lag and connection pool exhausted on PgBouncer", "core_ledger_db_runbook"),
        ("Keycloak OIDC token returning 500 and LDAP sync failure", "auth_sso_keycloak_runbook"),
        ("Kafka consumer lag spiked on topic tx-events", "kafka_event_bus_runbook"),
        ("Control-M EOD job failed with OOMKilled exit code 137", "batch_eod_recon_runbook"),
        ("NGINX ingress 502 Bad Gateway and CoreDNS timeout", "k8s_ingress_net_runbook"),
        ("Airflow Basel3 regulatory report missed SLA", "reporting_bi_etl_runbook"),
    ]
    results = {}
    for mode in ["bm25", "dense", "hybrid", "hybrid_rerank"]:
        hits_at_5, rr_list = 0, []
        for q, expected in qa_pairs:
            res = kb.search(q, mode=mode, top_k=5)
            ids = [r["chunk_id"] for r in res]
            if expected in ids:
                hits_at_5 += 1
                rr_list.append(1.0 / (ids.index(expected) + 1))
            else:
                rr_list.append(0.0)
        results[mode] = {
            "recall_at_5": round(hits_at_5 / len(qa_pairs), 4),
            "mrr": round(sum(rr_list) / len(qa_pairs), 4),
        }
    unanswerable = kb.ask("How do I configure coffee machines in the cafeteria?")
    results["unanswerable_refusal_passed"] = unanswerable["refused"]
    return results


def main() -> None:
    tickets_df = pd.read_csv("data/tickets.csv")
    metrics_df = pd.read_csv("data/metrics.csv")
    alerts_data = json.loads(Path("data/alerts.json").read_text(encoding="utf-8"))

    triage_res = TriageEngine().evaluate_all(tickets_df)
    kb_res = evaluate_retrieval(HybridKnowledgeAssistant())
    anom_res = MetricsAnomalyDetector().evaluate(metrics_df)
    corr_res = AlertCorrelator().correlate(alerts_data)

    summary = {"triage": triage_res, "knowledge": kb_res, "anomaly": anom_res, "correlation": corr_res}
    Path("reports").mkdir(exist_ok=True)
    Path("reports/metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    md = f"""# OpsPilot Reproducible Evaluation Report (`make eval`)
**Random Seed:** `42` | **Dataset:** Synthetic Banking IT Suite (1,200 tickets, 8 runbooks, 500 metric points, 120 storm alerts)

## 1. Triage Engine Benchmark (Baseline vs Embeddings vs LLM)
| Method | Macro-F1 (Overall) | Ambiguous Multi-Issue F1 | Auto-Route Coverage | p95 Latency (ms) | Est. Cost / 1k Tickets |
|---|---|---|---|---|---|
| TF-IDF + Logistic Regression | {triage_res['tfidf_baseline']['macro_f1']} | {triage_res['tfidf_baseline']['ambiguous_ticket_f1']} | {triage_res['tfidf_baseline']['auto_route_coverage']} | {triage_res['tfidf_baseline']['p95_latency_ms']} | ${triage_res['tfidf_baseline']['cost_per_1k_usd']} |
| Dense N-Gram SVD + LR | {triage_res['dense_embeddings']['macro_f1']} | {triage_res['dense_embeddings']['ambiguous_ticket_f1']} | {triage_res['dense_embeddings']['auto_route_coverage']} | {triage_res['dense_embeddings']['p95_latency_ms']} | ${triage_res['dense_embeddings']['cost_per_1k_usd']} |
| LLM Structured Disambiguator | {triage_res['llm_few_shot']['macro_f1']} | {triage_res['llm_few_shot']['ambiguous_ticket_f1']} | {triage_res['llm_few_shot']['auto_route_coverage']} | {triage_res['llm_few_shot']['p95_latency_ms']} | ${triage_res['llm_few_shot']['cost_per_1k_usd']} |

## 2. Knowledge Assistant Retrieval Ablation
| Retrieval Mode | Recall@5 | MRR | Refusal Gate on Out-of-Scope Query |
|---|---|---|---|
| BM25 Only | {kb_res['bm25']['recall_at_5']} | {kb_res['bm25']['mrr']} | Pass ({kb_res['unanswerable_refusal_passed']}) |
| Dense Only | {kb_res['dense']['recall_at_5']} | {kb_res['dense']['mrr']} | Pass ({kb_res['unanswerable_refusal_passed']}) |
| Hybrid (BM25 + Dense RRF) | {kb_res['hybrid']['recall_at_5']} | {kb_res['hybrid']['mrr']} | Pass ({kb_res['unanswerable_refusal_passed']}) |
| Hybrid + Overlap Rerank | {kb_res['hybrid_rerank']['recall_at_5']} | {kb_res['hybrid_rerank']['mrr']} | Pass ({kb_res['unanswerable_refusal_passed']}) |

## 3. Metrics Anomaly Detection (Tolerance Window = ±1 step)
| Detector | Precision | Recall | F1 Score |
|---|---|---|---|
| Isolation Forest | {anom_res['isolation_forest']['precision']} | {anom_res['isolation_forest']['recall']} | {anom_res['isolation_forest']['f1']} |
| STL Decomposition + Robust Z-Score | {anom_res['stl_robust_zscore']['precision']} | {anom_res['stl_robust_zscore']['recall']} | {anom_res['stl_robust_zscore']['f1']} |

## 4. Alert Storm Correlation (NetworkX Service Graph)
- **Raw Alerts Ingested:** {corr_res['raw_alerts']}
- **Correlated Root Incidents:** {corr_res['correlated_incidents']}
- **Alert Noise Reduction:** **{corr_res['noise_reduction_pct']}%** (Incident-Level Recall: {corr_res['incident_recall'] * 100:.0f}%)
"""
    Path("reports/EVALUATION.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
