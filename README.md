# 🚗 Automotive Support Agent

**LangGraph-powered multi-agent customer support system for automotive and manufacturing — with n8n deterministic automation.**

> Built by IntelligenzIT — open-source multi-agent support platform

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **🤖 Multi-Agent Orchestration** | 6 specialized LangGraph agents: Router, KB Retrieval, Clarification, SIM Lifecycle, Order Management, Escalation |
| **📚 RAG Knowledge Base** | AWS Bedrock Knowledge Bases for retrieval-augmented generation on the's KB articles |
| **🔧 n8n Automation** | 5 deterministic workflows: Order Ingestion, Outlet Changes, Product/PNO18 Changes, SIM Lifecycle (Vodafone IoT), Data Consistency |
| **🇪🇺 GDPR Compliant** | Full EU data residency (eu-central-1), audit logging, data subject rights, Art. 22 human intervention |
| **📱 FastAPI Server** | Production-ready API endpoints for chat, health, audit logs, data export |
| **🎮 Fully Working Demo** | Run it right now without any external APIs — `python -m automotive_agent.demo` |
| **🔌 Bedrock + Claude Sonnet** | Intent classification, RAG, and response generation via AWS Bedrock (eu-central-1) |

---

## 🏗 Architecture

```
User Message
    │
    ▼
┌──────────────────────────────┐
│      ROUTER AGENT             │  ← Intent classification
│  (Bedrock Claude or keyword)  │
└───────┬───────┬───────┬───────┘
        │       │       │
   ┌────┘   ┌───┘   ┌───┘
   ▼        ▼       ▼
┌──────┐ ┌──────┐ ┌──────┐
│ KB   │ │ SIM  │ │Order │
│ RAG  │ │Life  │ │Mgmt  │
│Agent │ │cycle │ │Agent │
└──┬───┘ └──┬───┘ └──┬───┘
   │        │        │
   │   ┌────┘        │
   │   ▼             │
   │  n8n WF#4      n8n WF#1/3
   │  (Vodafone IoT) (the APIs)
   │        │        │
   └────────┴────────┘
            │
            ▼
┌──────────────────────────────┐
│ Clarification Agent          │  ← Multi-turn Q&A for ambiguous requests
└──────────────────────────────┘
            │
            ▼
┌──────────────────────────────┐
│ Escalation Agent             │  ← Human handoff (GDPR Art. 22)
└──────────────────────────────┘
```

### Agent Flow Diagram

```
                ┌─────────┐
                │  ENTRY  │
                └────┬────┘
                     ▼
               ┌──────────┐
               │  ROUTER  │←────────────┐
               └───┬──┬───┘              │
              ┌────┘  └────┐             │
              ▼             ▼             │
      ┌────────────┐ ┌──────────────┐    │
      │ CLARIFY    │ │  KB / SIM /  │    │
      │ (questions)│ │  ORDER / ESC │    │
      └─────┬──────┘ └──────┬───────┘   │
            │               │           │
            └───────┬───────┘           │
                    ▼                   │
               ┌──────────┐             │
               │  ROUTER  │──(reclassify)┘
               │ (re-entry)│
               └────┬─────┘
                    │ (done)
                    ▼
                   END
```

---

## 🚀 Quick Start (Demo Mode)

No external dependencies needed — runs entirely on your machine with mock data.

```bash
# Clone the repo
git clone https://github.com/phanindraintelligenzit-afk/automotive-agent.git
cd automotive-agent

# Run the interactive demo (no install needed)
python -m automotive_agent.demo
```

```
🚗  SMART EUROPE AI ASSISTANT — DEMO MODE

🤖 Type your questions below. Type 'quit' to exit.
📌 Example: "activate my sim", "check order SMART-12345",
   "tell me about smart #1", "talk to human"

🤖 👋 Welcome to Automotive Support Support!...

👤 activate my sim
🤖 Could you please provide your VIN?

👤 My VIN is WME1234567890ABC
🤖 ✅ SIM request processed successfully!
```

---

## 🏭 Production Setup

### Prerequisites
- Python 3.11+
- AWS account with Bedrock access in **eu-central-1** (Frankfurt)
- n8n self-hosted on ECS or Hetzner (Germany)
- Automotive Support API credentials (Vodafone IoT, Order API, etc.)

### 1. Install

```bash
pip install -e .            # Basic install
pip install -e ".[prod]"    # With production DB deps
pip install -e ".[dev]"     # With dev/test deps
```

### 2. Configure

```bash
# AWS Region (GDPR: eu-central-1)
export AWS_REGION=eu-central-1

# Bedrock
export BEDROCK_MODEL_ID=anthropic.claude-sonnet-4-20250514
export BEDROCK_KB_ID=your-knowledge-base-id

# n8n (self-hosted in EU)
export N8N_BASE_URL=https://n8n.smarteurope.com
export N8N_API_KEY=your-n8n-api-key

# Database (for persistence)
export DATABASE_URL=postgresql://user:***@host:5432/automotive_agent
```

### 3. Deploy API Server

```bash
# Start FastAPI server
python -m automotive_agent.main
# → http://localhost:8000/docs (Swagger UI)
# → http://localhost:8000/health
```

### 4. Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install -e ".[prod]"
CMD ["uvicorn", "automotive_agent.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 🔧 n8n Workflows

| WF# | Name | Trigger | Description |
|-----|------|---------|-------------|
| 1 | **Order Ingestion** | Webhook from Agent | Validate → transform → push to ERP |
| 2 | **Outlet Change Requests** | Webhook from Agent | Approval chain → update outlet DB |
| 3 | **Product/PNO18 Changes** | Webhook from Agent | Impact analysis → propagate to systems |
| 4 | **SIM Lifecycle** | Webhook from Agent | Activate/deactivate/pair via Vodafone IoT API |
| 5 | **Data Consistency** | Cron (every 6h) | Cross-system reconciliation |

Import JSON workflow files from `n8n_workflows/` into your n8n instance.

### Why n8n replaces Groovy

Automotive Support uses SAP CPI (Cloud Platform Integration) with **Groovy scripting** for data transformation. n8n replaces this entirely:

| SAP CPI Groovy | n8n Equivalent |
|---------------|----------------|
| XML/JSON transformation | Code node (JS/Python) + Set node |
| Field mapping | Mapping UI + Function node |
| Custom validation | Code node + IF node |
| Date/format conversion | Date & Time node |
| API orchestration | HTTP Request node |

---

## 🇪🇺 GDPR Compliance

This system is designed for **GDPR compliance from day one**:

- **Data residency**: All AWS services in `eu-central-1` (Frankfurt)
- **Bedrock data**: Anthropic DOES NOT train on customer data (confirmed DPA)
- **n8n**: Self-hosted in EU (not n8n Cloud)
- **Audit logging**: Every AI decision logged with timestamp, intent, routing, data accessed
- **Data retention**: Configurable (default 90 days), automated deletion
- **Data subject rights**: Endpoints for access, rectification, erasure, portability
- **Right to human intervention**: Escalation agent (GDPR Art. 22)
- **Right to explanation**: Decision trace via `/audit/{session_id}`

See [gdpr/GDPR_COMPLIANCE.md](automotive_agent/gdpr_cli/GDPR_COMPLIANCE.md) for the full checklist.

---

## 🧪 Project Structure

```
automotive-agent/
├── automotive_agent/
│   ├── __init__.py
│   ├── demo.py              ← Interactive demo (run this first!)
│   ├── graph.py             ← LangGraph state machine
│   ├── main.py              ← FastAPI server
│   ├── agents/
│   │   ├── router.py        ← Intent classification
│   │   ├── kb_retrieval.py  ← RAG agent
│   │   ├── clarification.py ← Multi-turn Q&A
│   │   ├── sim_lifecycle.py ← SIM management
│   │   ├── order_agent.py   ← Order management
│   │   └── escalation.py    ← Human handoff
│   ├── state/
│   │   └── agent_state.py   ← Shared state schema
│   ├── tools/
│   │   ├── kb_tools.py      ← Bedrock KB client
│   │   └── n8n_tools.py     ← n8n workflow client
│   ├── config/
│   │   └── settings.py      ← Environment config
│   ├── n8n_workflows/
│   │   ├── WORKFLOW_DESIGNS.md
│   │   └── wf4-sim-lifecycle.json
│   └── gdpr_cli/
│       └── GDPR_COMPLIANCE.md
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## 🛣 Roadmap

| Phase | Timeline | What |
|-------|----------|------|
| **P1** | Week 1-2 | PRD + architecture sign-off with the |
| **P2** | Week 3-4 | AWS eu-central-1 infra + n8n deployment |
| **P3** | Week 5-8 | 5 n8n workflows implementation |
| **P4** | Week 6-10 | LangGraph agent (parallel with P3) |
| **P5** | Week 9-11 | GDPR hardening + security review |
| **P6** | Week 11-13 | Testing + UAT with the team |
| **P7** | Week 14 | Go-live |

---

## 🧑‍💻 Team

| Role | Person | Focus |
|------|--------|-------|
| AI Agent Lead | Phani | Architecture, design, client comms |
| LangGraph Engineer | Siva | Agent implementation |
| n8n Automation | Nagendra | Workflow implementation |
| DevOps / AWS | Maheswar | EU infra, Bedrock, CI/CD |
| QA / Docs | Deeksha/Rahul | Testing, compliance docs |

---

## 📄 License

MIT — IntelligenzIT

---

*Built for Automotive Support GmbH — Mercedes-Benz × Geely Joint Venture*