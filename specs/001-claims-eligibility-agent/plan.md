# Implementation Plan: Claims Eligibility Agent

**Branch**: `001-claims-eligibility-agent` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-claims-eligibility-agent/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Add a second, stateful way to ask about coverage, alongside the existing single-pass `/api/ask`: a LangGraph agent that takes a free-text incident description, extracts claim details, retrieves relevant policy clauses through the existing retrieval stage, loops through up to 3 targeted clarifying questions when information is missing or contradictory, and returns one eligibility verdict (likely covered / likely not covered / unclear) per distinct incident, with citations, or a flagged recommendation to escalate to a human reviewer when the policy language is genuinely ambiguous. LangGraph's `StateGraph` with a conditional edge covers the branching/looping that the existing linear LangChain chain in `chain_llm.py` cannot, and its built-in in-memory checkpointer gives each multi-turn claim session its state without a new database.

## Technical Context

**Language/Version**: Python 3.13 (backend, matches `backend/.venv`), TypeScript 5 / React 19 (frontend, matches existing `frontend/`)

**Primary Dependencies**: FastAPI, `langgraph` 1.2.18 (new graph), `langchain-core` / `langchain-openai` (same `AzureChatOpenAI` pattern as `chain_llm.py`), the existing `retrieval/retrieval.py` retriever, Pydantic 2

**Storage**: N/A for persistence — one claim session's state lives in LangGraph's in-process `MemorySaver` checkpointer, keyed by a `claim_session_id` the client holds and sends back; nothing is written to a database (per spec Assumptions)

**Testing**: pytest, same as the rest of the backend; graph nodes and routing logic are tested with a fake chat model and a fake retriever (no Azure calls), consistent with Constitution Principle I — paid-service calls stay out of the default test run

**Target Platform**: Azure Container Apps (same backend image/revision as today), Azure Static Web Apps (frontend)

**Project Type**: Web application (existing FastAPI backend + React/TypeScript frontend), extended with a new backend capability and a new frontend view

**Performance Goals**: No new hard target beyond what `/api/ask` already meets; each turn (one clarifying exchange or one verdict) stays inside the existing per-request time budget (`REQUEST_TIMEOUT_SECONDS`)

**Constraints**: Must not log incident text or clarification answers (FR-012); must reuse the existing `X-API-Key` auth (FR-011); clarification rounds capped at 3 (spec Assumption); every verdict must carry at least one citation unless it is an escalation (FR-008/FR-009); every new span calling Azure OpenAI must set `gen_ai.operation.name` / `gen_ai.provider.name` (Constitution Principle II)

**Scale/Scope**: Same visitor scale as the existing app (per-visitor and total daily rate limits already in `api/rate_limiter.py` apply here too); one claim session is a handful of in-memory messages, not a bulk workload

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Test-First**: New graph nodes and the FastAPI endpoint get unit tests written alongside the code, using a fake LLM/retriever (no Azure OpenAI calls in the default run). PASS (planned, see Phase 1 `quickstart.md`).
- **II. FastAPI Backend Conventions**: New request/response bodies are Pydantic models with length limits; the same `require_api_key` dependency is reused (no inline auth); explicit status codes (422 for a bad/unknown session, 502 for an upstream failure, 503 reuses existing `/ready`); endpoint body stays thin, with all logic in `backend/claims/`; every Azure OpenAI call inside the graph sets `gen_ai.operation.name`/`gen_ai.provider.name` like `chain_llm.py` does. PASS.
- **III. React/TypeScript Frontend Conventions**: New calls go through `frontend/src/api.ts` with shared types in `frontend/src/types.ts`; no `any`; `npm run build` must pass. PASS (planned).
- **IV. Secrets Never Printed/Logged**: Incident text and clarification answers are never logged (FR-012), same discipline as the existing question text. PASS.
- **V. No Credentials in Git**: No new secrets introduced; reuses existing `.env` settings. PASS.
- **VI. Pinned pip Dependencies**: `langgraph` and friends are already pinned in `requirements.txt`; no new dependency needed. PASS.
- **VII. Every Step Documented in README**: Logged in `README_LANGGRAPH.md` per the owner's working rule for this feature. PASS (ongoing).
- **VIII. Honest Reporting**: Plan calls out what is designed vs. what still needs a real Azure check once implemented (see Phase 1 `quickstart.md`). PASS.
- **IX. Deployment Safety**: No deploy is part of this plan; when the feature is implemented, it follows the same targeted-rebuild and ask-first rules as any other backend change.

No violations requiring justification. Complexity Tracking table is not needed.

## Project Structure

### Documentation (this feature)

```text
specs/001-claims-eligibility-agent/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
backend/
├── claims/                         # NEW: the LangGraph claims eligibility agent
│   ├── claims_state.py             # Graph state: description, detected incidents, claim details, clarification history, round count, verdicts
│   ├── claims_graph.py             # Builds and compiles the StateGraph; exposes run_claim_turn(session_id, message)
│   ├── extract_claim_details.py    # Node: pulls claim details out of the user's text (what happened, when, what's damaged)
│   ├── retrieve_policy_clauses.py  # Node: reuses retrieval/retrieval.py's get_retriever() per incident
│   ├── decide_next_step.py         # Node: routes to another clarifying question, a verdict, or an escalation
│   ├── produce_verdict.py          # Node: builds the eligibility verdict(s) with citations, or the escalation message
│   ├── claims_session_store.py     # Wraps LangGraph's MemorySaver; session lookup, round-cap enforcement
│   └── claims_exceptions.py        # ClaimSessionNotFoundError, ClaimSessionExpiredError
├── api/
│   ├── claims_schemas.py           # NEW: ClaimTurnRequest/ClaimTurnResponse Pydantic models
│   └── ragapi.py                   # Gets one new route, POST /api/claims/turn (thin: calls claims_graph.run_claim_turn)
└── tests/
    └── test_claims_graph.py        # NEW: unit tests for routing/looping/verdict logic with a fake LLM and fake retriever

frontend/
└── src/
    ├── api.ts                      # Gets one new function, askClaimsAgent(), alongside the existing askQuestion()
    ├── types.ts                    # Gets ClaimTurnResponse and related types, alongside the existing AskResponse
    └── components/
        └── ClaimsAssistant.tsx     # NEW: a second view (not the existing single-turn Ask UI) for the clarify/verdict conversation
```

**Structure Decision**: Extends the existing web-application layout (Option 2: `backend/` + `frontend/`) rather than introducing a new top-level project. The agent is a new sibling package `backend/claims/` next to `indexing/`, `retrieval/`, `guardrails/` and `observability/` — same pattern, same conventions (one node/concern per file, `@traced` spans, no business logic in `ragapi.py`). The frontend gets one new component and typed API/function additions rather than a new app.

## Complexity Tracking

> Not applicable — no Constitution Check violations.
