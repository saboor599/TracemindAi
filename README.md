# 🔍 TraceMind AI

> **AI-Driven Automated Root Cause Analysis for Distributed Microservices Using Execution Traces**

[![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111.0-009688.svg)](https://fastapi.tiangolo.com/)
[![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-1.5.0-orange.svg)](https://scikit-learn.org/)
[![NetworkX](https://img.shields.io/badge/NetworkX-3.3-blueviolet.svg)](https://networkx.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](#license)

---

## 📌 Problem Statement

In modern distributed microservices architectures, an individual user transaction often traverses dozens of services (e.g., `API Gateway -> Order Service -> Payment Service / Inventory Service`). When a failure occurs:

1. **Cascading Domino Failures**: A database timeout deep in the `payment-service` bubbles upward, causing `order-service` and `gateway` to also log HTTP 500 errors.
2. **The "Blame the Gateway" Fallacy**: Traditional monitoring tools alert on the user-facing API Gateway because that is where the 500 error surfaces, misleading engineers and delaying incident resolution.
3. **High MTTR (Mean Time to Resolution)**: Engineers spend an average of 4+ hours manually correlating unindexed logs and distributed traces across disparate dashboards.

**TraceMind AI** ingests OpenTelemetry execution traces, isolates service **self-duration**, applies **Machine Learning (Isolation Forest)** for latency outlier detection, uses **Linear Regression** for temporal drift/leak detection, and performs **Reverse Causal Graph Traversal** to automatically isolate the true originating root cause with high confidence and actionable remediation steps.

---

## 🏗️ System Architecture

```
[ Client / User Request ]
         │
         ▼
 ┌─────────────────┐
 │   API Gateway   │  (POST /checkout)
 └────────┬────────┘
          │
          ▼
 ┌─────────────────┐
 │  Order Service  │  (CreateOrder)
 └────┬───────┬────┘
      │       │
      ▼       ▼
┌──────────┐ ┌───────────────────┐
│ Payment  │ │ Inventory Service │
│ Service  │ │  (DeductStock)    │
└──────────┘ └───────────────────┘
```

### End-to-End Processing Pipeline:

```mermaid
flowchart LR
    A[Raw Trace Telemetry] --> B[Span Normalization & Indexing]
    B --> C[Self-Duration Isolation]
    C --> D[Isolation Forest ML Model]
    C --> E[Temporal Drift Regression]
    D & E --> F[NetworkX DAG Graph Traversal]
    F --> G[Root Cause & Remediation API]
```

---

## 🧠 Core Engineering Principles

### 1. Self-Duration Isolation
In a distributed call tree, a parent's total duration includes the time spent waiting for all child services. 

$$\text{Self Duration}(S) = \text{Total Duration}(S) - \sum_{C \in \text{Children}(S)} \text{Total Duration}(C)$$

*Example*: If `Payment Service` takes 2000ms, the `Gateway` will report 2010ms. By subtracting child durations:
* **Gateway Self-Duration**: $2010\text{ms} - 2000\text{ms} = 10\text{ms}$ (Normal!)
* **Payment Self-Duration**: $2000\text{ms} - 0 = 2000\text{ms}$ (Anomalous!)

This mathematically prevents false alarms on upstream caller services.

### 2. Isolation Forest Outlier Detection
Network and microservice latencies are right-skewed with long exponential tails, violating standard Gaussian/Normal distribution assumptions. TraceMind AI trains an unsupervised `IsolationForest` ensemble per microservice on historical healthy baselines to detect statistical outliers without arbitrary hardcoded thresholds.

### 3. Temporal Drift Detection (Memory Leaks)
Fits a 1st-degree polynomial ($y = mx + c$) across a moving window ($k=15$) of historical spans to compute the latency slope. If latency steadily climbs ($m > 1.0\text{ ms/trace}$) and exceeds $1.5\times$ the historical median, it flags a progressive resource leak before a hard crash occurs.

### 4. Reverse Causal Graph Traversal
Reconstructs the trace spans into a Directed Acyclic Graph (DAG) using `networkx`. It evaluates failing nodes using `nx.descendants()` to locate the **deepest node with no failing children**, pinpointing the true origin of cascading failures.

---

## 🚀 Quickstart Guide

### 1. Clone the Repository
```bash
git clone https://github.com/<your-username>/TraceMind-AI.git
cd TraceMind-AI
```

### 2. Set Up a Virtual Environment (Recommended)
```bash
# Windows PowerShell
python -m venv venv
.\venv\Scripts\Activate.ps1

# Linux / macOS
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r backend/requirements.txt
```

### 4. Run the Backend Server
```bash
cd backend
python main.py
```
The server will start at **`http://localhost:8000`**.

---

## 📡 API Reference & Interactive Swagger UI

Once running, access the interactive API playground at **[http://localhost:8000/docs](http://localhost:8000/docs)**.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service and dataset health check |
| `GET` | `/api/traces` | Returns all traces classified as `Success`, `Error`, or `Anomaly` |
| `GET` | `/api/traces/{trace_id}/rca` | Reconstructed call tree, root cause service, confidence score, and remediation steps |
| `GET` | `/api/stats` | Aggregated system health metrics (success %, error %, anomaly %, avg latencies) |

---

## 🧪 Simulated Verification Scenarios

The included dataset (`backend/mock_traces.json`) includes 150 real-world trace scenarios:

1. **Normal Flow (85%)**: Base latencies across all services, all status `OK`.
2. **Payment Latency Spike (8%)**: Sudden 2000ms delay in Payment; detected by Isolation Forest.
3. **Database Connection Exception (7%)**: Order Service throws SQL connection timeout; reverse graph traversal pinpoints Order Service instead of Gateway.
4. **Inventory Memory Leak Drift**: Gradual latency climb over time detected by linear slope regression.

To regenerate or customize the dataset:
```bash
python backend/generate_mock_traces.py
```

---

## 📂 Repository Structure

```
TraceMind-AI/
├── backend/
│   ├── analyzer.py               # ML Engine (Isolation Forest, Drift, Graph Traversal)
│   ├── generate_mock_traces.py   # Synthetic Trace Telemetry Generator
│   ├── main.py                   # FastAPI Server & REST Endpoints
│   ├── mock_traces.json          # Pre-generated 150-trace benchmark dataset
│   └── requirements.txt          # Python Dependencies
├── .gitignore                    # Git Ignore rules for Python/Node
└── README.md                     # Project Documentation
```

---

## 🗺️ Roadmap

- [x] **Phase 1**: Synthetic OpenTelemetry Trace Generator & Schema Modeling
- [x] **Phase 2**: Machine Learning Anomaly Detection, Graph Traversal & FastAPI Backend
- [ ] **Phase 3**: React Dashboard (Waterfall trace charts, dependency graph, RCA drawer)
- [ ] **Phase 4**: Real Dockerized Microservices & OpenTelemetry Collector Integration

---

## 📄 License
MIT License. Free for academic and commercial use.
