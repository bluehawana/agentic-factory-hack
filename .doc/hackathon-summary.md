# Agentic AI Factory Hackathon — Completion Summary

## What We Built

A 5-agent predictive maintenance pipeline for tire manufacturing:

```
Telemetry → Anomaly Classification → Fault Diagnosis → Repair Planner → Maintenance Scheduler → Parts Ordering
               (Foundry/Cloud)         (Foundry/Cloud)    (.NET/Local)      (Python/A2A)          (Python/A2A)
```

---

## Challenges Completed

| Challenge | What | Tech Stack |
|-----------|------|-----------|
| 0 | Environment setup, Cosmos DB seeding, Blob Storage wiki | Azure CLI, Python |
| 1 | Anomaly Classification + Fault Diagnosis agents | Foundry Agent Service, REST API |
| 2 | Repair Planner with Cosmos DB tools | C# / .NET, Azure OpenAI |
| 3 | Maintenance Scheduler + Parts Ordering with memory | Python, Cosmos DB, OpenTelemetry |
| 4 | End-to-end orchestration with Aspire | .NET Aspire, A2A protocol, SSE streaming |

---

## Real Issues We Faced

### 1. SSL / Corporate Proxy (Biggest blocker)
- Every Azure SDK call failed with `CERTIFICATE_VERIFY_FAILED`
- Fix: `verify=False` on requests, `UV_SYSTEM_CERTS=true` for uv, raw REST calls with SSL bypass

### 2. Missing tools not pre-installed
- `uv` — not found → installed via `irm https://astral.sh/uv/install.ps1`
- `aspire` — not found → installed via `dotnet tool install -g aspire.cli`
- `truststore` — missing dependency crashed agents → added to `pyproject.toml`

### 3. Python version mismatch
- Project required 3.13, we had 3.14 → updated `.python-version` and `pyproject.toml`

### 4. Agent registration mismatch
- Challenge 1 created agent by UUID, Challenge 4 looks up by **name**
- Got `404: Agent not found` → had to register as versioned Prompt Agents via REST
- API needed `"kind": "prompt"` not `"type": "prompt"` (undocumented)

### 5. Aspire subprocess isolation
- Env vars set in shell didn't propagate to Aspire child processes
- Fix: added `.WithEnvironment()` in `apphost.cs`

### 6. Secrets management
- Can't commit `.env` to GitHub
- Solution: GitHub Codespaces Secrets (encrypted, injected at runtime)

---

## Key Learnings

1. **Agents are capabilities, not the product** — traditional software engineering (APIs, databases, orchestration) is still the foundation

2. **Agent memory enables contextual decisions** — storing chat history per entity in Cosmos DB makes agents smarter over time

3. **Observability is non-negotiable** — when 5 agents run in sequence, one bad output cascades; tracing shows exactly where things break

4. **Different hosting models for different needs** — cloud agents for stateless reasoning, local agents for data access, A2A for cross-language communication

5. **The real work is infrastructure** — spent 30% on AI logic, 70% on environment, SSL, dependencies, and debugging

---

## Presentation Talking Points

### "What I Built"

> I built a complete multi-agent predictive maintenance system for a tire manufacturing factory. Five AI agents work together in a pipeline — from detecting an anomaly in machine telemetry, all the way to ordering replacement parts from suppliers.

### "What I Learned"

**Different agent hosting models serve different purposes**
> Not all agents are the same. Cloud-hosted agents (Foundry) are great for stateless reasoning. Local agents are needed when agents must access databases directly. A2A agents enable cross-language communication.

**Agent memory creates smarter agents**
> By storing conversation history per machine in Cosmos DB, agents reference previous maintenance discussions — leading to better recommendations over time.

**Agents enhance applications — they don't replace them**
> Agents are capabilities embedded in traditional software. You still need APIs, databases, service architecture. AI agents just make the decision-making parts smarter.

**Observability is critical for multi-agent systems**
> When five agents run in sequence, one bad output cascades. OpenTelemetry tracing shows exactly which agent failed, what it received, and what it returned.

**Sequential orchestration enforces logic**
> The pipeline order matters: you can't schedule maintenance without knowing the fault, and you can't order parts without knowing the schedule.

### "Challenges I Faced"

> - Corporate proxy intercepting SSL broke nearly every Azure SDK call
> - Working across Python and .NET required careful dependency management
> - Agent registration APIs had undocumented quirks
> - Missing tools (uv, aspire, truststore) not in the starter repo
> - These are real integration problems that don't show up in tutorials

### "If I Had More Time"

> - Add a feedback loop — when maintenance resolves, feed that back to improve predictions
> - Implement conditional routing — skip parts ordering if all parts are in stock
> - Add an executive summary agent for factory managers

---

## One-Liner

> "Building production AI agent systems is 20% prompt engineering and 80% software engineering — and that's the most realistic enterprise AI lesson."

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          ASPIRE WORKFLOW HOST                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  [Anomaly Agent]  →  [Fault Agent]  →  [Repair Planner]  →  [Scheduler]  → [Parts Order]
│   (Foundry)          (Foundry)         (.NET + Cosmos)     (Python/A2A)    (Python/A2A)
│                                              ↓                  ↓               ↓
│                                          Cosmos DB          Cosmos DB       Cosmos DB
│                                                                             │
├─────────────────────────────────────────────────────────────────────────────┤
│  OpenTelemetry → Application Insights → Aspire Dashboard                    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## PR

https://github.com/bluehawana/agentic-factory-hack/pull/1

---

*Completed: May 5, 2026*
*Team: hackuser33*
