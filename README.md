# ⚡ AIOps Root Cause Correlator

[Try Incident Studio without signing in](https://aiops-recovery-production.up.railway.app/) · [Three-minute interview guide](docs/STUDIO.md) · [60-item release review](docs/STUDIO-STATUS.md)

> **Autonomous Distributed Incident Correlation & Causal Inference Platform** 
> *Isolating microservice root causes from cascading alert storms in under 800ms with deterministic graph theory, EWMA anomaly baselines, gRPC diagnostic verification, and Kafka event streaming.*

<div align="center">

[![Live Production UI](https://img.shields.io/badge/Production%20UI-Vercel%20Live-000000?style=for-the-badge&logo=vercel&logoColor=white)](https://ai-ops-root-cause-correlator.vercel.app)
[![Live Backend API](https://img.shields.io/badge/Backend%20API-Render%20Live-46E3B7?style=for-the-badge&logo=render&logoColor=black)](https://aiops-root-cause-correlator.onrender.com)
[![Swagger API Docs](https://img.shields.io/badge/Swagger%20Docs-Interactive%20REST-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)](https://aiops-root-cause-correlator.onrender.com/docs)
[![GraphQL Control Plane](https://img.shields.io/badge/GraphQL-Strawberry%20Endpoint-E10098?style=for-the-badge&logo=graphql&logoColor=white)](https://aiops-root-cause-correlator.onrender.com/graphql)

<br />

[![Version 1.2.0](https://img.shields.io/badge/Release-v1.2.0-blue.svg?logo=git&logoColor=white)]()
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React 18](https://img.shields.io/badge/React-18.3-61DAFB.svg?logo=react&logoColor=black)](https://react.dev)
[![Three.js](https://img.shields.io/badge/Three.js-WebGL%203D-000000.svg?logo=three.js&logoColor=white)](https://threejs.org)
[![Apache Kafka](https://img.shields.io/badge/Kafka-KRaft%20Mode-231F20.svg?logo=apachekafka&logoColor=white)](https://kafka.apache.org)
[![gRPC](https://img.shields.io/badge/gRPC-Protobuf%20Mesh-244c5a.svg?logo=grpc&logoColor=white)](https://grpc.io)
[![CI Pipeline](https://img.shields.io/badge/CI%20Pipeline-100%25%20Passing-brightgreen.svg?logo=githubactions&logoColor=white)](https://github.com/kartik-012/AIOps---Root-Cause-Correlator/actions)
[![Top-1 Accuracy](https://img.shields.io/badge/Top--1%20Accuracy-100%25%20(30%2F30)-gold.svg)]()

</div>

---

## 🌐 Live Production Deployments

Experience the live system running in production:

| Deployment Component | Platform | Live URL | Purpose |
| :--- | :---: | :--- | :--- |
| **Frontend Web Console** | **Vercel** | [https://ai-ops-root-cause-correlator.vercel.app](https://ai-ops-root-cause-correlator.vercel.app) | Real-time SRE command center, 3D WebGL mesh, topology graph & live EWMA telemetry |
| **Distributed Engine API** | **Render** | [https://aiops-root-cause-correlator.onrender.com](https://aiops-root-cause-correlator.onrender.com) | FastAPI orchestration engine, Kafka publisher, EWMA detector & correlation pipeline |
| **Interactive OpenAPI Docs** | **Render** | [https://aiops-root-cause-correlator.onrender.com/docs](https://aiops-root-cause-correlator.onrender.com/docs) | Swagger UI for testing detection, chaos injection, runbooks, and predictions |
| **GraphQL Control Plane** | **Render** | [https://aiops-root-cause-correlator.onrender.com/graphql](https://aiops-root-cause-correlator.onrender.com/graphql) | Strawberry GraphQL IDE querying unified multi-service incident graphs |

---

## 📸 System Visual Gallery

### 1. Operations Command Center & Streaming Telemetry
*Interactive Directed Acyclic Dependency Graph (DAG) visualizing upstream/downstream blast radius, causal propagation sequence, and real-time EWMA adaptive baseline anomaly deviation.*

![Operations Dashboard](docs/images/01_operations_dashboard.png)

---

### 2. 3D Spatial Neural Topology Mesh
*WebGL-accelerated Three.js spatial view with 360° auto-orbit, dynamic node clustering, and glowing spherical wavefronts tracking real-time fault propagation through microservice clusters.*

![3D Spatial Neural Topology](docs/images/02_3d_spatial_mesh.png)

---

### 3. Executive Incident Post-Mortem & AI RCA Document Generator
*Generates executive summaries, financial impact estimates, Mean Time to Detect (MTTD), causal graph proofs, and downloadable Markdown reports within seconds of incident isolation.*

![Executive RCA Post-Mortem](docs/images/03_executive_rca_report.png)

---

### 4. gRPC Diagnostic Mesh (Port 50051)
*Sub-millisecond remote procedure call health verification across services using Protocol Buffers (`diagnostics.proto`) to confirm suspect telemetry and boost causal confidence before alerting.*

![gRPC Diagnostic Mesh](docs/images/05_grpc_diagnostic_mesh.png)

---

### 5. Apache Kafka Event Backbone (KRaft Mode 9092)
*High-throughput event streaming architecture with 7 partitioned topics handling telemetry feeds, unhandled exceptions, incident lifecycle events, and compliance audit trails.*

![Kafka Event Bus](docs/images/06_kafka_event_bus.png)

---

### 6. GraphQL Control Plane (`/graphql`)
*Unified multi-service incident investigation gateway powered by Strawberry GraphQL, allowing SREs to query topology, blast radius, telemetry, and evidence in a single network round-trip.*

![GraphQL Control Plane](docs/images/07_graphql_control_plane.png)

---

### 7. Multi-Channel Webhook Alerts (Slack & Discord)
*Instant incident dispatch with rich Block Kit formatting, root cause isolation summaries, confidence metrics, and one-click runbook remediation actions.*

![Slack Integration Modal](docs/images/04_slack_webhook_alerts.png)

---

### 8. 30-Scenario Ground-Truth Synthetic Benchmark Suite
*Rigorous automated evaluation testing single root-cause cascades, multi-root-cause separation, false-positive suppression, and converging dependency cascades.*

![Benchmark Evaluation](docs/images/08_benchmark_evaluation.png)

---

### 9. Out-of-Band Smartphone QR Dossier & Linux eBPF CO-RE Kernel Telemetry
*Real-time WebSocket synchronization between the SRE Command Center (Linux eBPF `sys_enter_futex` / `tcp_retransmit_skb` probes + OpenTelemetry `/v1/traces` waterfall) and the Principal Admin's smartphone via scannable QR code (`?mode=mobile-admin`) and HMAC-SHA256 Magic Links.*

![Smartphone Mobile Dossier & eBPF Telemetry](docs/images/09_mobile_governance_ebpf_showcase.jpg)

> 📖 **Preparing for a Staff / Principal / Senior SRE Interview?** Read the [**Principal SRE Demo Script, Resume Bullets & System Design Q&A Playbook**](docs/PRINCIPAL_SRE_INTERVIEW_PLAYBOOK.md).

---

## 🚨 The Operational Problem

> *"When a core microservice degrades, 50+ dependent services trigger cascading alerts simultaneously. On-call engineers spend 1 to 4 hours combing through logs to identify what actually broke."*

```
  Postgres Connection Pool Saturation           ← [ORIGINATING ROOT CAUSE]
                 │
                 ▼
       Payment Service (Latency spike: 920ms)
                 │
                 ▼
       Order Service (Timeouts & 504 errors)     ← ALERT FIRES
                 │
                 ▼
       API Gateway (Upstream error flood)       ← ALERT FIRES
                 │
                 ▼
       Frontend Checkout (Customer churn)       ← ALERT FIRES
```

### The Solution
Instead of guessing or passing alerts to an LLM without architectural context, **AIOps Root Cause Correlator** applies:
1. **Dynamic EWMA Anomaly Detection** to flag statistical variance without manual threshold tuning.
2. **Deterministic Graph Causality (NetworkX)** to trace propagation through directed service dependency topology.
3. **gRPC Protocol Buffer Diagnostics** to verify the hardware and connection state of the suspect service.
4. **Cosine Signature Memory** to suppress false alarms from recurring cron jobs or batch spikes.
5. **Counterfactual What-If Simulation** to prove what configuration change would prevent recurrence.

---

## 📊 Benchmark Results (30 Ground-Truth Scenarios)

All evaluation metrics are generated from automated execution across 30 synthetic and real-world failure patterns:

| Evaluation Metric | Target SLA | Benchmark Result | Status |
| :--- | :---: | :---: | :---: |
| **Top-1 Root Cause Accuracy** | $\ge 90.0\%$ | **100.0%** (30 / 30, 95% Wilson CI: `[88.6%, 100%]`) | ✅ **PASSED** |
| **Top-3 Root Cause Accuracy** | $\ge 95.0\%$ | **100.0%** (30 / 30, 95% Wilson CI: `[88.6%, 100%]`) | ✅ **PASSED** |
| **Multi-Root-Cause Separation** | $\ge 85.0\%$ | **100.0%** (12 scenarios) | ✅ **PASSED** |
| **False-Positive Suppression Precision & F1** | $\ge 90.0\%$ | **100.0%** (F1 = `1.000`) | ✅ **PASSED** |
| **Forward Blast Radius Accuracy** | $\ge 85.0\%$ | **100.0%** (8 scenarios) | ✅ **PASSED** |
| **100-Node DAG Correlation Latency ($p_{95} / p_{99}$)** | $< 800\text{ms}$ | **$< 45\text{ms}$** | ✅ **PASSED** |
| **Automated Unit & Integration Test Suite** | 100% Green | **127 / 127 Passed** | ✅ **PASSED** |

---

<!-- Quick Navigation: OTel Tracing, eBPF Kernel Probes, MicroRCA++ Personalization -->
## 🧠 Principal SRE Architectural Capabilities

1. **MicroRCA++ Dynamic Edge-Weighted Personalized PageRank (`CorrelationEngine`)**: Replaces static uniform transition probabilities with log-scaled request-rate (`log1p(RPS)`) and empirical metric covariance edge weights, preventing hub-bias false positives on API Gateways.
2. **24-Hour Fourier Harmonic Diurnal EWMA (`DiurnalSeasonalBaseline`)**: Models daily traffic seasonality ($\mu + \sum [a_k \sin(k\omega t) + b_k \cos(k\omega t)]$) so expected 9:00 AM morning traffic surges do not trigger false alarms, while off-peak 3:00 AM spikes of the same magnitude immediately page on-call SREs.
3. **OpenTelemetry Distributed Trace Critical-Path Attribution (`TraceAttributionEngine`)**: Decomposes multi-hop distributed traces into interval-merged exclusive span execution times (`exclusive_time = duration - merged_children_wait`), isolating the exact SQL query or gRPC method responsible for tail latency.
4. **Lock-Free Streaming Ring Buffer with Backpressure (`StreamingRingBuffer`)**: Bounded `10,000`-event ingestion ring buffer with an `80%` high-watermark backpressure circuit that downsamples stationary nominal metrics by `75%` during alert storms while preserving `100%` of anomalous spikes.
5. **Canary Remediation Safety Circuit-Breaker (`execute_canary_with_safety_circuit_breaker`)**: Executes high-risk runbook actions on a `5%` canary slice, verifies post-remediation gRPC health telemetry, and triggers an automatic rollback (`ABORTED_ROLLED_BACK`) if error rates fail to recover.
6. **Online Thompson Sampling Bandit Runbook Ranking (`ThompsonSamplingRunbookBandit`)**: Maintains Beta-Bernoulli $(\alpha, \beta)$ posteriors and rolling MTTR per `(root_cause_type, action_id)`, learning online from production remediation outcomes.
7. **Multi-Tenant HNSW Vector Signature Partitioning (`SuppressionEngine` & `pgvector`)**: Scopes 7D cyclical cosine-similarity false-positive suppression across `(tenant_id, environment)` partitions.
8. **Automated Chaos GameDay Scenario Runner (`ChaosGameDayEngine`)**: Orchestrates end-to-end 4-stage production crisis drills (Fault Injection $\to$ Streaming Detection $\to$ Graph & Trace Isolation $\to$ Canary Remediation), measuring real-time **MTTD**, **MTTI**, and **MTTR**.
9. **Progressive Trust, Admin Investigation Mode & Real-Phone Mobile Dossier (`RemediationEngine` & `AdminGovernanceModal`)**: Solves the out-of-office Principal SRE approval bottleneck using HMAC-SHA256 signed Magic-Link Dossiers, scannable **QR codes** (`?mode=mobile-admin`), instant Discord/Slack/SMTP phone push, an **Investigation Hold Timer** (`👀 Acknowledge & Pause Timer`), **1% Shadow Dry-Run Sandbox**, and an automatic **Unreachable-Admin 5% Canary Break-Glass** fallback.
10. **Zero-Instrumentation Linux eBPF CO-RE Kernel Probes & Standard OTLP `/v1/traces` Receiver (`EbpfKernelProbeEngine` & `OtlpTraceReceiver`)**: Ingests standard OpenTelemetry `resourceSpans` payloads over `/api/v1/diagnostics/otlp/v1/traces` and correlates them with Linux eBPF kernel tracepoints (`syscalls:sys_enter_futex`, `tcp:tcp_retransmit_skb`, `sched:sched_switch`) to distinguish DB socket lock waits from CFS CPU cgroup throttling.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph DataPlane ["Telemetry Ingestion & Event Backbone"]
        K1["Apache Kafka KRaft + RingBuffer Backpressure"] -->|service.telemetry| E1["Diurnal Fourier + Winsorized EWMA Detector"]
        K1 -->|service.errors| E1
        OT["OpenTelemetry OTLP /v1/traces"] -->|Critical-Path Span Tree| TA["TraceAttributionEngine"]
        EBPF["Linux eBPF CO-RE Probes (futex / tcp / sched)"] -->|Zero-Copy RingBuf| TA
    end

    subgraph AnalyticsEngine ["Causal Inference & Correlation"]
        E1 -->|Z-Score > 2.5σ| AG["Anomaly Graph Subgraph"]
        AG --> CE["MicroRCA++ Edge-Weighted PageRank Correlator"]
        TA -->|Exclusive Span Bottleneck| CE
        G_SVC["PostgreSQL / SQLite Topology"] -->|RPS + Covariance Graph| CE
        CE -->|Suspect Identified| GRPC["gRPC Diagnostic Mesh (:50051)"]
        GRPC -->|Adjust Confidence| CE
    end

    subgraph MemoryIntelligence ["Adaptive Memory & Closed-Loop Remediation"]
        CE --> SE["Multi-Tenant pgvector HNSW Suppression"]
        CE --> CF["Counterfactual What-If Simulator"]
        CE --> REM["Canary Circuit-Breaker + Thompson Sampling Bandit"]
        REM --> GOV["HMAC Mobile Dossier · Hold Timer · 1% Shadow Dry-Run"]
        CE --> LLM["Hallucination-Guarded RCA Post-Mortem Generator"]
    end

    subgraph PresentationPlane ["Real-time Observability UI"]
        CE -->|WebSocket Push| WS["Live Incident Streaming"]
        WS --> UI["React 18 / Three.js 3D WebGL Dashboard"]
        GOV -->|QR Code / Webhook / SMTP| PHONE["Smartphone Standalone Admin View"]
        CE --> GQL["Strawberry GraphQL Control Plane"]
        CE --> SLACK["Slack & Discord Block Kit Webhook"]
    end
```

### 🔄 End-to-End Incident Triage Sequence

```mermaid
sequenceDiagram
    autonumber
    participant App as Microservice Mesh
    participant Kernel as Linux eBPF CO-RE
    participant Kafka as Kafka KRaft Bus
    participant Engine as Causal Inference Engine
    participant Admin as Mobile Governance (Phone)

    App->>Kafka: Stream raw metrics (RPS, errors, latency)
    App->>Kernel: Socket contention & thread block
    Kernel->>Engine: sys_enter_futex + tcp_retransmit telemetry
    App->>Engine: OpenTelemetry OTLP /v1/traces payload
    Engine->>Engine: Decompose critical-path spans (<45ms)
    Engine->>Admin: Push HMAC-signed Mobile Incident Dossier
    Admin->>Engine: 1% Shadow Dry-Run & 5% Canary Approval
    Engine->>App: Apply rollback-guarded circuit breaker
```

---

## 🚀 Interactive Chaos Studio Walkthrough

Experience a simulated production outage directly in your browser:

1. Open the [Live Web Console](https://ai-ops-root-cause-correlator.vercel.app).
2. Click **🎯 1-Click Live Incident Demo** in the top Chaos Studio toolbar.
3. Watch the 4-stage automated triage sequence unfold in real time:
   - **Step 1:** Injects connection pool exhaustion into `payment-service` and publishes to Kafka.
   - **Step 2:** EWMA detector flags anomaly ($z = 5.4\sigma$) and turns `payment-service` gold.
   - **Step 3:** gRPC diagnostic client executes `GetHealthStatus` over `:50051`, confirming thread exhaustion.
   - **Step 4:** Causal engine isolates `payment-service` as root cause, boosts confidence to 94%, and proposes rollback runbook.
4. Click **📄 Executive RCA Report** to inspect and export the generated incident report.
5. Click **⚡ Kafka · gRPC · GraphQL** to test live gRPC diagnostics, inspect Kafka topics, and execute GraphQL queries.

---

## 💻 Local Quickstart

### Prerequisites
- Python 3.12+
- Node.js 18+ & npm
- Docker & Docker Compose (optional for full containerized stack)

### 1. Clone Repository
```bash
git clone https://github.com/kartik-012/AIOps---Root-Cause-Correlator.git
cd AIOps---Root-Cause-Correlator
```

### 2. Backend Setup
```bash
cd backend
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Backend will be live at `http://localhost:8001` with Swagger docs at `http://localhost:8001/docs`.

### 3. Frontend Setup
```bash
cd ../aiops-frontend
npm install
npm run dev
```

Frontend will open at `http://localhost:5173`.

### 4. Running Verification Test Suite
```bash
cd ../backend
python -m pytest tests/ -v
```

---

## 🔌 API & Integration Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/services/graph` | Returns nodes and dependency edges for the topology graph |
| `POST` | `/api/v1/correlation/run` | Triggers causal correlation, gRPC verification, and incident clustering |
| `GET` | `/api/v1/correlation/incidents/{id}` | Full incident detail including affected cascade paths and linked anomalies |
| `POST` | `/api/v1/chaos/inject` | Injects synthetic failure scenarios (`db_pool_exhaustion`, `memory_leak`, `reset`) |
| `POST` | `/api/v1/chaos/gameday` | Executes automated 4-stage Chaos GameDay drill and returns MTTD, MTTI, and MTTR |
| `POST` | `/api/v1/chaos/trace-critical-path` | Runs OpenTelemetry distributed trace critical-path span attribution |
| `POST` | `/api/v1/runbook/{id}/execute-canary` | Executes remediation in 5% canary mode with automatic safety circuit-breaker rollback |
| `GET` | `/api/v1/runbook/{type}/bandit-rankings` | Ranks runbook actions via online Beta-Bernoulli Thompson Sampling bandit |
| `POST` | `/api/v1/eval/benchmark-100-node` | Runs 100-node microservice DAG correlation scalability benchmark ($p_{50}/p_{95}/p_{99}$) |
| `GET` | `/api/v1/diagnostics/all` | Queries gRPC diagnostic mesh for real-time CPU, memory, and p95 latency |
| `GET` | `/api/v1/diagnostics/ebpf/{id}` | Inspects Linux eBPF CO-RE kernel probes (sys_enter_futex, tcp_retransmit_skb) |
| `POST` | `/api/v1/diagnostics/otlp/v1/traces` | Standards-compliant OpenTelemetry OTLP/HTTP JSON /v1/traces trace receiver |
| `GET` | `/api/v1/kafka/status` | Returns Kafka KRaft connection status and bootstrap server endpoints |
| `POST` | `/api/v1/kafka/publish-telemetry` | Publishes telemetry metrics directly into the Kafka `service.telemetry` topic |
| `POST` | `/graphql` | GraphQL control plane query and remediation mutation endpoint |
| `POST` | `/api/v1/integrations/slack/webhook` | Formats and delivers incident cards to Slack / Discord via Block Kit |
| `POST` | `/api/v1/integrations/llm/post-mortem` | Generates comprehensive AI root-cause analysis post-mortem document |
| `WS` | `/api/v1/ws/incidents` | Real-time WebSocket stream pushing anomaly and correlation events |
| `GET` | `/metrics` | Prometheus metrics scraping endpoint for SRE monitoring & alerting |

---

## 🛡️ SRE Incident Governance & Safety Guarantees
All automated remediations run under a 5% canary gate with sub-second gRPC health rollback circuits.

## 📜 License

This project is open-source under the [MIT License](LICENSE).

