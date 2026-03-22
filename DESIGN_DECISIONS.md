# Design Decisions

This document captures the key architectural and technology decisions made for the DevOps Incident Response Swarm.

---

## 1. Why LangGraph Swarm over Supervisor?

**Decision:** Use the **Swarm** (decentralized handoff) pattern, not Supervisor (centralized routing).

**Swarm pattern:** Agents hand off directly to each other based on expertise. Each agent decides who should handle the next step.

**Supervisor pattern:** A central coordinator agent decides which specialized agent to route each task to.

**Rationale:**
- Incidents are unpredictable — the flow isn't always Triage → Diagnostics → Responder → Postmortem. Diagnostics might hand back to Triage if it needs more context. Responder might loop back to Diagnostics if the fix didn't work.
- Swarm gives each agent autonomy to decide handoffs based on the current state, which maps naturally to how human incident response teams work.
- Supervisor adds a bottleneck — every routing decision goes through one agent, which increases latency and token usage.
- Swarm is more resilient — if the routing agent in a Supervisor pattern hallucinates, it can send work to the wrong agent. In Swarm, domain experts make their own routing decisions.

**Trade-off:** Swarm can sometimes create loops if agents disagree on who should handle something. We mitigate this with clear handoff criteria in each agent's prompt.

---

## 2. Why LangGraph over CrewAI / Microsoft Agent Framework?

**Decision:** Use **LangGraph** for agent orchestration.

| Framework | Pros | Cons |
|-----------|------|------|
| **LangGraph** | Explicit control over state, tool loops, conditional routing. Production-ready with checkpointing, human-in-the-loop, and streaming. Strong ecosystem. | Lower-level abstraction, more code to write. |
| **CrewAI** | Higher-level, faster to prototype. Good for simple sequential/parallel workflows. | Less control over execution. No built-in checkpointing. Harder to customize routing logic. |
| **Microsoft Agent Framework** | Native Azure integration, enterprise features. | Newer, less mature Python ecosystem. Fewer community examples. |

**Rationale:**
- LangGraph's `create_react_agent` + `langgraph-swarm` gives us the right abstraction level — high enough for rapid development, low enough for custom behavior.
- Checkpointing with `InMemorySaver` enables multi-turn conversations out of the box.
- LangGraph's streaming support is critical for the Streamlit UI to show real-time agent progress.
- For a production Azure deployment, we'd evaluate Microsoft Agent Framework once its Python SDK matures.

---

## 3. Why RAG for Runbooks?

**Decision:** Index operational runbooks in Azure AI Search and retrieve them via semantic search during incident response.

**Rationale:**
- Without RAG, the LLM gives generic DevOps advice. With runbooks, agents retrieve procedures specific to the team's services, escalation paths, and known failure modes.
- Azure AI Search provides semantic ranking (beyond keyword matching), which is critical for matching symptoms like "ConnectionTimeout to payment-provider.com" to the right runbook section.
- Runbooks are living documents — indexing them separately means they can be updated without retraining or redeploying the agents.
- The RAG pipeline uses chunking (500 tokens, 50 overlap) to keep retrieved context focused and within token limits.

**Alternative considered:** Fine-tuning the LLM on runbooks. Rejected because runbooks change frequently, and fine-tuning is expensive and slow to update.

---

## 4. Why Mock Tools Instead of Real APIs?

**Decision:** All tools support `mock_mode: true` in `config.yaml`, returning realistic simulated data.

**Rationale:**
- **Demo-ability:** The system works out of the box without Jira, Slack, Datadog, or PagerDuty credentials. Anyone can clone the repo and see the full agent workflow.
- **Development speed:** Developers can iterate on agent prompts and swarm logic without setting up external services.
- **Testing:** Unit tests run against mock data without external dependencies.
- **Production path:** The tool interface is identical for mock and real implementations. To go to production, set `mock_mode: false` and implement the real API calls — the agents don't need to change.

**Configuration:** Each tool category has its own `mock_mode` flag in `config.yaml`, allowing gradual migration (e.g., connect real monitoring first, keep ticketing mocked).

---

## 5. Why Azure Web App over Container Apps?

**Decision:** Deploy the Streamlit UI to **Azure App Service** (Web App), not Container Apps.

| Option | Pros | Cons |
|--------|------|------|
| **App Service** | Direct Python support, no Dockerfile needed. Simple deployment with `azd`. B1 SKU is cost-effective. | Limited auto-scaling. Single container. |
| **Container Apps** | Auto-scaling, multi-container, Dapr integration. | Requires Dockerfile. More complex setup. Higher cost at low traffic. |

**Rationale:**
- For a demo/small team, App Service is the simplest and cheapest option.
- The Streamlit app is a single process — it doesn't need multi-container orchestration.
- `azd deploy` to App Service is a one-command operation.
- **Production recommendation:** Move to Container Apps when auto-scaling is needed or when deploying multiple services (e.g., separate the API from the UI).

---

## 6. How Would You Add Human-in-the-Loop?

**Approach:** Use LangGraph's `interrupt_before` on the Responder node.

**Implementation:**
1. Configure the Responder agent with `interrupt_before=["rollback_deployment"]` — the agent pauses before executing the rollback tool.
2. When interrupted, the system sends a Slack message to the on-call channel: "Rollback proposed for payment-api (PR #456). Approve? Reply `/approve` or `/deny`."
3. The webhook endpoint receives the approval response and resumes the LangGraph workflow with `app.update_state(thread_id, ...)`.
4. If denied, the Responder skips the rollback and proceeds with documentation and communication only.

**Why this works:** LangGraph's checkpointing preserves the full agent state during interruption, so the workflow resumes exactly where it paused — no state is lost.

---

## 7. How Would You Evaluate Agent Quality?

### Debugging & Tracing
- **LangSmith:** Trace every agent invocation, tool call, and handoff. Inspect token usage, latency, and the exact prompts/responses at each step.
- **OpenTelemetry + App Insights:** Production observability — track end-to-end incident resolution time, agent participation, and error rates.

### Offline Evaluation
- **LLM-as-a-Judge:** Use a strong model (GPT-4o or Claude) to grade agent responses against criteria:
  - Did Triage correctly identify severity?
  - Did Diagnostics provide evidence-based root cause analysis?
  - Did Responder take appropriate action?
  - Is the Postmortem complete and accurate?
- **Golden dataset:** Create 20-30 incident scenarios with expected agent actions. Run the swarm against these and score automatically.

### RAG Evaluation
- **RAGAS metrics:** Evaluate the runbook RAG pipeline on:
  - Faithfulness: Are agent responses grounded in retrieved runbook content?
  - Answer relevancy: Do retrieved runbooks match the incident symptoms?
  - Context precision: Are the top-K results actually relevant?

### Production Metrics
- Incident resolution time (time from alert to postmortem)
- Rollback success rate (did the rollback actually fix the issue?)
- False positive rate (how often does the system recommend rollback when it shouldn't?)
- Agent handoff efficiency (how many handoffs per incident — fewer is better)

---

## 8. Authentication Strategy

**Decision:** Use `DefaultAzureCredential` everywhere. No API keys in configuration.

**Rationale:**
- **Local development:** `az login` provides credentials automatically.
- **Azure deployment:** System-assigned Managed Identities on Web App and Function App authenticate via RBAC role assignments.
- **No secrets management needed:** RBAC roles are assigned in Bicep, so no keys need to be stored in Key Vault or App Settings.
- **Fallback:** If `DefaultAzureCredential` fails (e.g., testing in CI without Azure), the system falls back to `AZURE_OPENAI_API_KEY` from environment variables.

---

## 9. Configuration Architecture

**Decision:** Two-layer configuration — `.env` for secrets/endpoints, `config.yaml` for agent behavior.

**Rationale:**
- `.env` contains environment-specific values (endpoints, connection strings) that change per deployment.
- `config.yaml` contains agent prompts, tool settings, and UI configuration that are version-controlled and shared across environments.
- Agent prompts live in `config.yaml`, not in Python code, so non-developers (e.g., SREs) can tweak agent behavior without code changes.
- The config loader merges both sources, with environment variables taking precedence.
