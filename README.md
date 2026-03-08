# GEX Tool — Multi-Agent Coding System

## What This Is

A complete coordination system for building the GEX Tool using multiple AI agents in parallel. Each agent owns one vertical slice of the codebase, works independently, and communicates through clearly defined contracts.

**Why multi-agent:** The GEX Tool has ~18 backend modules, a full frontend, PostgreSQL schema, Redis schema, and a FastAPI layer. One agent working sequentially would take weeks and hit rate limits constantly. With 4–6 agents working in parallel, you can complete Phase 1–4 in days.

---

## Agent Roster

| Agent | LLM | Tool | Owns | Phase |
|---|---|---|---|---|
| **ARCH** | Claude Opus | Claude Projects | Architecture, contracts, integration | All |
| **DATA** | Claude Sonnet / Gemini 1.5 Pro | Cursor / Aider | Providers, ProviderRouter, chain cache | 1–2 |
| **CALC** | Claude Sonnet | Cursor / Aider | All computation engines (GEX, Greeks, Flip, Regime, Skew) | 1–3 |
| **STATE** | Gemini 1.5 Flash / Claude Haiku | Aider / Copilot | Redis schema, Postgres schema, event bus | 1–2 |
| **API** | Claude Sonnet / GPT-4o | Cursor | FastAPI routes, WebSocket, scheduler | 2–3 |
| **FRONT** | Claude Sonnet | Cursor | React components, TradingView overlays, Zustand | 3–4 |

**ARCH is you + Claude.** The other agents are AI coding sessions you spawn per module. You coordinate between them.

---

## Directory Structure

```
gex-agents/
├── README.md                    ← This file
├── COORDINATION_LOG.md          ← Track what each agent has built / what's pending
│
├── schemas/
│   ├── data_contracts.py        ← All Pydantic models — the contract between agents
│   ├── redis_schema.md          ← Every Redis key, type, TTL
│   ├── postgres_schema.sql      ← All tables, indexes, constraints
│   └── event_bus_events.py      ← All event types with payloads
│
├── context-slices/
│   ├── SLICE_DATA.md            ← What DATA agent needs to know
│   ├── SLICE_CALC.md            ← What CALC agent needs to know
│   ├── SLICE_STATE.md           ← What STATE agent needs to know
│   ├── SLICE_API.md             ← What API agent needs to know
│   └── SLICE_FRONT.md           ← What FRONT agent needs to know
│
├── agent-prompts/
│   ├── PROMPT_DATA.md           ← Opening system prompt for DATA agent
│   ├── PROMPT_CALC.md           ← Opening system prompt for CALC agent
│   ├── PROMPT_STATE.md          ← Opening system prompt for STATE agent
│   ├── PROMPT_API.md            ← Opening system prompt for API agent
│   └── PROMPT_FRONT.md          ← Opening system prompt for FRONT agent
│
└── coordination/
    ├── BUILD_ORDER.md           ← What to build first, dependencies
    ├── INTEGRATION_CHECKLIST.md ← How to wire completed modules together
    └── HANDOFF_TEMPLATE.md      ← Template for passing output from one agent to next
```

---

## How To Use This System

### Step 1 — Set up Claude Projects (ARCH base)
1. Create a Claude Project called "GEX Tool ARCH"
2. Upload `GEX_Tool_Master_Context_v1.3.docx` as project knowledge
3. Upload `schemas/data_contracts.py` as project knowledge
4. This is your coordination hub — all architectural decisions happen here

### Step 2 — Start agents in order (see BUILD_ORDER.md)
For each agent:
1. Open a fresh Cursor / Aider / Claude session
2. Paste the agent's PROMPT file as the system prompt
3. Paste the agent's SLICE file as the first user message
4. Give the agent its specific task from BUILD_ORDER.md
5. Agent builds its module, you review, log completion in COORDINATION_LOG.md

### Step 3 — Integration
When two agents have completed modules that need to talk to each other:
1. Run the integration checklist for that interface
2. If there's a mismatch, bring both outputs to ARCH agent for resolution
3. ARCH never writes code — it only resolves contract mismatches

### Rate Limit Strategy
- **Claude (Anthropic):** Use for CALC and ARCH — these need the best reasoning for complex math
- **Gemini 1.5 Pro/Flash:** Use for DATA and STATE — large context, fast, good at boilerplate
- **GPT-4o:** Use for API and FRONT — excellent at FastAPI/React patterns
- **Aider (local):** Use for any agent doing pure file editing — no API rate limits
- Stagger sessions: don't run CALC + ARCH on Claude simultaneously if on same tier

---

## The Golden Rule

**Agents never invent contracts. They implement contracts.**

All Pydantic models, Redis key formats, Postgres table schemas, and event types live in `schemas/`. No agent ever defines a new shared data structure without it being in `schemas/` first. If an agent needs a new contract, it outputs a PR to `schemas/` and waits for ARCH approval before implementing.
