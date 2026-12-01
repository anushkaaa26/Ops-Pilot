import json
import random
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

CATEGORIES = [
    ("PAYMENTS_SEPA", "Payments-Core-Team", "P1"),
    ("SWIFT_GATEWAY", "CrossBorder-Settlement-Team", "P1"),
    ("CORE_LEDGER_DB", "DBA-Platform-Team", "P1"),
    ("AUTH_SSO_KEYCLOAK", "IAM-Security-Team", "P2"),
    ("KAFKA_EVENT_BUS", "Streaming-Infra-Team", "P2"),
    ("BATCH_EOD_RECON", "Batch-Ops-Team", "P2"),
    ("K8S_INGRESS_NET", "Cloud-Network-Team", "P3"),
    ("REPORTING_BI_ETL", "Data-Warehouse-Team", "P4"),
]

TEMPLATES = {
    "PAYMENTS_SEPA": [
        "SEPA instant credit transfer failing with HTTP 504 timeout on pacs.008 validation",
        "High latency on payment gateway API /v2/transfers; downstream ISO20022 parser stuck",
        "Customer wire transfer stuck in PENDING_AML_CHECK queue for over 45 minutes",
    ],
    "SWIFT_GATEWAY": [
        "SWIFT MT103 ACK/NAK listener disconnected from alliance access MQ channel",
        "Inbound cross-border settlement messages dropping due to TLS handshake error",
        "SWIFTNet link flapping on primary gateway node; failover not triggered",
    ],
    "CORE_LEDGER_DB": [
        "PostgreSQL primary replica lag exceeded 120 seconds on core-ledger-prod-01",
        "Deadlock detected on table account_balances during concurrent batch posting",
        "Connection pool exhausted (max_connections=500) on PgBouncer ledger cluster",
    ],
    "AUTH_SSO_KEYCLOAK": [
        "Keycloak OIDC token endpoint returning 500; Redis session cache unreachable",
        "LDAP federation sync failing for corporate trading desk users",
        "JWT signature validation error after automated key rotation on auth-service",
    ],
    "KAFKA_EVENT_BUS": [
        "Consumer group 'fraud-scorer-cg' lag spiked to 450,000 messages on topic tx-events",
        "Kafka broker-03 under-replicated partitions alert after disk I/O latency spike",
        "Schema registry rejecting Avro payload version v4 for payment-settled topic",
    ],
    "BATCH_EOD_RECON": [
        "Control-M job EOD_GL_RECON_04 failed with exit code 137 (OOMKilled)",
        "Nightly Nostro account reconciliation mismatch across EUR and GBP ledgers",
        "SFTP settlement file from clearing house missing at 02:00 UTC cutoff",
    ],
    "K8S_INGRESS_NET": [
        "NGINX ingress controller 502 Bad Gateway spikes across payments namespace",
        "CoreDNS resolution timeouts inside eks-prod-banking-01 cluster",
        "Calico BGP peer session down on worker node ip-10-42-18-9",
    ],
    "REPORTING_BI_ETL": [
        "Airflow DAG regulatory_basel3_liquidity_report missed SLA by 2 hours",
        "Snowflake warehouse load failed due to malformed UTF-8 character in audit export",
        "Tableau executive risk dashboard showing stale T-2 positions",
    ],
}

AMBIGUOUS_MULTI_ISSUE = [
    ("urgent!! payments failing with 504 because postgres connection pool is full on ledger db", "CORE_LEDGER_DB", "DBA-Platform-Team", "P1", True),
    ("users cant login to portal after cert update, oidc token endpoint returning 500 on keycloak", "AUTH_SSO_KEYCLOAK", "IAM-Security-Team", "P2", True),
    ("eod batch job crashed with OOM exit code 137 while reading from kafka topic tx-events", "BATCH_EOD_RECON", "Batch-Ops-Team", "P2", True),
    ("sepa transfer api returning timeout, customer complaining wire transfer is stuck in queue", "PAYMENTS_SEPA", "Payments-Core-Team", "P1", True),
]


def generate_tickets(n: int = 1200) -> pd.DataFrame:
    rows = []
    for i in range(n):
        if random.random() < 0.20:
            text, cat, team, prio, is_ambiguous = random.choice(AMBIGUOUS_MULTI_ISSUE)
            noisy_text = f"{text} (ref ticket #{random.randint(10000, 99999)}, user@bank.internal)"
        else:
            cat, team, prio = random.choice(CATEGORIES)
            base_text = random.choice(TEMPLATES[cat])
            noisy_text = f"{base_text} [host: prod-{cat.lower()}-{random.randint(1,5)}]"
            is_ambiguous = False

        rows.append({
            "ticket_id": f"INC-{100000 + i}",
            "title": noisy_text[:65],
            "description": noisy_text,
            "category": cat,
            "owning_team": team,
            "priority": prio,
            "is_ambiguous": is_ambiguous,
        })
    return pd.DataFrame(rows)


def generate_runbooks(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for cat, team, prio in CATEGORIES:
        content = f"""# Runbook: {cat} Incident Response
Owning Team: {team} | Default Severity: {prio}

## Symptoms & Alerts
- {TEMPLATES[cat][0]}
- {TEMPLATES[cat][1]}
- {TEMPLATES[cat][2]}

## Diagnosis & Triage Steps (Read-Only)
1. Check service health dashboard and p95 latency in Grafana for {cat}.
2. Verify upstream dependencies (`CORE_LEDGER_DB` and `KAFKA_EVENT_BUS`).
3. Query recent deployment logs in the last 60 minutes.

## Remediation (Requires Approver Role)
- For {cat}, drain stale connections or restart worker pods via controlled rolling update.
- If consumer lag exceeds threshold, scale read-replicas after verifying database CPU is below 70%.
"""
        (out_dir / f"{cat.lower()}_runbook.md").write_text(content, encoding="utf-8")


def generate_metrics(out_path: Path, n_points: int = 500) -> None:
    t = np.arange(n_points)
    seasonal = 15.0 * np.sin(2 * np.pi * t / 48.0)
    noise = np.random.normal(0, 2.5, size=n_points)
    cpu_pct = 45.0 + seasonal + noise
    labels = np.zeros(n_points, dtype=int)

    anomaly_indices = [85, 86, 210, 211, 212, 340, 420, 421]
    for idx in anomaly_indices:
        cpu_pct[idx] += 38.0
        labels[idx] = 1

    df = pd.DataFrame({"timestamp_idx": t, "cpu_pct": np.clip(cpu_pct, 0, 100), "is_anomaly": labels})
    df.to_csv(out_path, index=False)


def generate_alert_storm(out_path: Path) -> None:
    # 3 true root-cause incidents generating 120 raw noisy alerts across dependent services
    storm = []
    incidents = [
        ("GT-INC-1", 1000, ["CORE_LEDGER_DB", "PAYMENTS_SEPA", "K8S_INGRESS_NET"]),
        ("GT-INC-2", 2500, ["KAFKA_EVENT_BUS", "BATCH_EOD_RECON", "REPORTING_BI_ETL"]),
        ("GT-INC-3", 4200, ["AUTH_SSO_KEYCLOAK", "K8S_INGRESS_NET"]),
    ]
    alert_id = 1
    for gt_id, base_ts, services in incidents:
        for _ in range(40):
            svc = random.choice(services)
            storm.append({
                "alert_id": f"ALT-{alert_id:04d}",
                "timestamp": base_ts + random.randint(0, 180),
                "service": svc,
                "fingerprint": f"fp_{svc}_timeout",
                "ground_truth_incident": gt_id,
            })
            alert_id += 1
    out_path.write_text(json.dumps(storm, indent=2), encoding="utf-8")


if __name__ == "__main__":
    Path("data").mkdir(exist_ok=True)
    generate_tickets(1200).to_csv("data/tickets.csv", index=False)
    generate_runbooks(Path("data/runbooks"))
    generate_metrics(Path("data/metrics.csv"))
    generate_alert_storm(Path("data/alerts.json"))
    print("Generated synthetic tickets, runbooks, metrics, and alert storm successfully.")
