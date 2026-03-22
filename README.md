# DevOps Incident Response Swarm

![Python 3.11](https://img.shields.io/badge/Python-3.11-blue) ![LangGraph](https://img.shields.io/badge/LangGraph-Swarm-green) ![Azure](https://img.shields.io/badge/Azure-Deployed-blue)

A **multi-agent AI system** where specialized agents (Triage, Diagnostics, Responder, Postmortem) collaborate to diagnose and resolve production incidents autonomously. Built with the **LangGraph Swarm** pattern for decentralized agent orchestration.

## Architecture

```
┌─────────────────────────┐         ┌──────────────────────────────┐
│  Frontend Container App │  HTTP   │  Backend Container App       │
│  (Streamlit)            │ ──SSE──►│  (FastAPI + LangGraph Swarm) │
│  Public ingress :8501   │         │  Internal ingress :8000      │
│                         │         │                              │
│  - Incident input form  │         │  - REST API + SSE streaming  │
│  - Real-time agent trace│         │  - LangGraph swarm engine    │
│  - Results display      │         │  - Azure OpenAI calls        │
│  - Incident history     │         │  - Structured logging        │
└─────────────────────────┘         └──────────────────────────────┘
                                              │
                                    ┌─────────┴──────────┐
                                    │                    │
                              Azure OpenAI         Azure Key Vault
                              (GPT-4o-mini)        (API key)
```

```mermaid
graph TD
    User[User / Webhook] --> Triage
    Triage -->|handoff| Diagnostics
    Triage -->|known issue| Responder
    Diagnostics -->|diagnosis| Responder
    Responder -->|resolved| Postmortem
    Triage -.->|search| Runbooks[(Runbook Knowledge Base)]
    Diagnostics -.->|search| Runbooks
    Diagnostics -.->|logs| Monitoring[Monitoring Tools]
    Responder -.->|rollback| Deployment[Deployment Tools]
    Responder -.->|ticket| Jira[Ticketing Tools]
    Responder -.->|alert| Slack[Communication Tools]
```

## Features

- **4 Specialized Agents** — Triage, Diagnostics, Responder, Postmortem with distinct roles and tool sets
- **Swarm Orchestration** — Agents hand off to each other based on expertise, not a central router
- **SSE Streaming** — Real-time agent progress via Server-Sent Events from FastAPI to Streamlit
- **Separated Architecture** — FastAPI backend + Streamlit frontend in separate containers
- **RAG-Powered Runbooks** — Semantic search via Azure AI Search (or mock runbooks in demo mode)
- **Real-Time UI** — Streamlit interface showing agent handoffs, tool calls, and reasoning
- **Multi-Turn Conversations** — Ask follow-up questions in the same thread
- **Mock Mode** — Full demo without external service credentials (tools are mocked, LLM still required)
- **Key Vault Integration** — API key fetched from Azure Key Vault at startup

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Agent Orchestration | LangGraph + langgraph-swarm |
| LLM | Azure OpenAI (GPT-4o-mini) |
| Backend API | FastAPI + Uvicorn |
| Frontend UI | Streamlit |
| Streaming | Server-Sent Events (SSE) |
| Vector Store | Azure AI Search (optional, mock available) |
| Hosting | Azure Container Apps |
| Auth | DefaultAzureCredential / API Key |
| Secrets | Azure Key Vault |
| Telemetry | OpenTelemetry + Azure Monitor |

## Project Structure

```
devops-incident-swarm/
├── backend/
│   ├── agents/             # Agent definitions (unchanged from original)
│   │   ├── swarm.py        # build_swarm() — assembles all 4 agents
│   │   ├── triage.py       # First responder — severity assessment
│   │   ├── diagnostics.py  # Deep investigation agent
│   │   ├── responder.py    # Mitigation and communication
│   │   └── postmortem.py   # Timeline and lessons learned
│   ├── tools/              # Tool implementations (unchanged from original)
│   │   ├── monitoring.py   # Health checks, logs, metrics
│   │   ├── deployment.py   # Deployments, rollback, diffs
│   │   ├── knowledge.py    # Runbook search (mock + RAG)
│   │   ├── ticketing.py    # Jira tickets, on-call schedule
│   │   └── communication.py # Slack, PagerDuty alerts
│   ├── core/               # Config, LLM, RAG, telemetry (unchanged)
│   ├── models/             # Pydantic request/response models
│   ├── routers/            # FastAPI route handlers
│   │   └── incidents.py    # POST /api/incidents (SSE), GET endpoints
│   ├── services/
│   │   ├── swarm_runner.py # Bridge: FastAPI ↔ LangGraph swarm
│   │   └── keyvault.py     # Azure Key Vault integration
│   ├── main.py             # FastAPI app entrypoint
│   ├── settings.py         # Pydantic-settings config
│   ├── config.yaml         # Agent prompts, mock data
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app.py              # Streamlit app — calls backend via SSE
│   ├── components/
│   │   ├── incident_form.py    # Input form component
│   │   ├── agent_trace.py      # Real-time agent progress
│   │   └── results_display.py  # Tabbed results summary
│   ├── Dockerfile
│   └── requirements.txt
├── deploy/
│   ├── deploy.sh           # One-script Azure Container Apps deployment
│   └── env.template        # Deployment variable template
├── docker-compose.yml      # Local development
├── .env.example            # Environment variable template
├── src/                    # Original monolithic app (preserved)
├── scripts/                # Indexing and seeding scripts
└── tests/                  # Unit and integration tests
```

## Quick Start (Local Development)

### Prerequisites
- Python 3.11+
- Docker & Docker Compose
- Azure OpenAI resource with GPT-4o-mini deployed

### Option 1: Docker Compose (recommended)

```bash
# Configure environment
cp .env.example .env
# Edit .env with your Azure OpenAI endpoint and API key

# Run both containers
docker-compose up --build

# Frontend: http://localhost:8501
# Backend:  http://localhost:8000/docs (Swagger UI)
# Health:   http://localhost:8000/health
```

### Option 2: Run directly

```bash
# Backend
cd backend
pip install -r requirements.txt
cp ../.env.example .env  # edit with your credentials
uvicorn main:app --host 0.0.0.0 --port 8000

# Frontend (separate terminal)
cd frontend
pip install -r requirements.txt
BACKEND_URL=http://localhost:8000 streamlit run app.py
```

### Using API Key

Set `AZURE_OPENAI_API_KEY` in your `.env` file. Alternatively, run `az login` to use DefaultAzureCredential.

## Deploy to Azure Container Apps

The deployment uses a shell script with Azure CLI (`az`) commands — no `azd` or Bicep required.

### Prerequisites
- Azure CLI installed and logged in (`az login`)
- A resource group
- Pre-provisioned Azure OpenAI resource
- Pre-provisioned Azure Key Vault with the OpenAI API key

### Deploy

```bash
# 1. Configure variables
cp deploy/env.template deploy/.env
# Edit deploy/.env with your resource group, ACR name, etc.

# 2. Source the variables
source deploy/.env

# 3. Run deployment (provisions ACR, Container Apps Environment, both containers)
bash deploy/deploy.sh
```

This will:
1. Create an Azure Container Registry
2. Build and push both Docker images
3. Create a Container Apps Environment
4. Deploy backend (internal ingress — not publicly accessible)
5. Deploy frontend (external ingress — public URL)

### What gets provisioned

| Resource | SKU / Size | Purpose |
|----------|-----------|---------|
| Container Registry | Basic | Docker image storage |
| Container Apps Environment | — | Shared networking for containers |
| Backend Container App | 1 CPU, 2GB RAM | FastAPI + LangGraph swarm |
| Frontend Container App | 0.5 CPU, 1GB RAM | Streamlit UI |

**Pre-existing resources used (not provisioned by the script):**
- Azure OpenAI (GPT-4o-mini) — required, powers agent reasoning
- Azure Key Vault — optional, for API key management

## Demo Scenarios

Open the frontend URL and try these scenarios:

1. **Payment API Down:** "Payment API is down, checkout failing for all customers"
2. **Slow Queries:** "Order service is slow, queries taking 5+ seconds"
3. **Redis Issues:** "Inventory service Redis connection pool exhausted"

## Configuration

### config.yaml

The `backend/config.yaml` file is the single source of truth for:
- Agent prompts and behavior
- Model parameters (temperature, max_tokens)
- Mock data for tools (set `mock_mode: true/false`)
- UI settings

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI endpoint URL | Yes |
| `AZURE_OPENAI_DEPLOYMENT` | Model deployment name | Yes |
| `AZURE_OPENAI_API_VERSION` | API version | Yes |
| `AZURE_OPENAI_API_KEY` | API key (alt: use `az login`) | Yes* |
| `USE_KEYVAULT` | Fetch key from Key Vault | No |
| `AZURE_KEYVAULT_NAME` | Key Vault name | If USE_KEYVAULT=true |
| `AZURE_KEYVAULT_SECRET_NAME` | Secret name in vault | If USE_KEYVAULT=true |
| `AZURE_SEARCH_ENDPOINT` | Azure AI Search endpoint | If mock_mode=false |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | App Insights | For telemetry |
| `BACKEND_URL` | Backend URL (frontend only) | Yes (frontend) |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/incidents` | Submit incident — returns SSE stream of agent events |
| `GET` | `/api/incidents` | List all incidents |
| `GET` | `/api/incidents/{id}` | Get a specific incident result |
| `GET` | `/health` | Backend health check |
| `GET` | `/docs` | Swagger UI (auto-generated) |

## Testing

```bash
pip install pytest

# Run tests
python -m pytest tests/ -v
```

## Architecture Decisions

See [DESIGN_DECISIONS.md](DESIGN_DECISIONS.md) for detailed rationale on:
- Why LangGraph Swarm over Supervisor pattern
- Why LangGraph over CrewAI / Microsoft Agent Framework
- Why RAG for runbooks
- How to add human-in-the-loop
- How to evaluate agent quality
