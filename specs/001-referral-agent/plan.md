# Implementation Plan: Quote & Underwriting Referral Agent

**Branch**: `001-referral-agent` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-referral-agent/spec.md`

## Summary

A small LangGraph `StateGraph`: price a quote for a vehicle make/model, check it against underwriting-relevant content retrieved through the existing retrieval stage, and route to auto-approve or refer-to-underwriter with one conditional edge. Chosen to replace the earlier, abandoned Claims Eligibility Agent idea (its spec files removed; see README_LANGGRAPH.md's "Superseded options") as a first LangGraph use case small enough to finish in one pass: one linear step into one branch, no multi-turn state.

## Technical Context

**Language/Version**: Python 3.13 (backend, matches `backend/.venv`)

**Primary Dependencies**: `langgraph` 1.2.18 (already pinned), the existing `retrieval/retrieval.py` retriever, `langchain-openai`'s `AzureChatOpenAI` (same pattern as `chain_llm.py`) for the underwriting-rules judgment call, Pydantic 2 for the API request/response

**Storage**: N/A — one quote request is a single call with no session state (per spec Assumptions), unlike the abandoned Claims Eligibility Agent

**Testing**: pytest; graph nodes tested with a fake chat model and a fake retriever (no Azure calls), per Constitution Principle I

**Target Platform**: Azure Container Apps (existing backend), same as today

**Project Type**: Web application (existing FastAPI backend + React/TypeScript frontend), extended with one new backend capability

**Performance Goals**: Same budget as the existing `/api/ask` endpoint; no new hard target

**Constraints**: Must reuse the existing `X-API-Key` auth (FR-008); make/model matching against underwriting rules is case-insensitive (FR-006); no relevant retrieval content defaults to referral, never a silent auto-approval (FR-007); every Azure OpenAI call sets `gen_ai.operation.name`/`gen_ai.provider.name` (Constitution Principle II)

**Scale/Scope**: Same visitor scale as the existing app; one quote is a single short-lived graph run, no bulk workload

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Test-First**: Node and endpoint tests written alongside the code, fake LLM/retriever, no Azure calls by default. PASS.
- **II. FastAPI Backend Conventions**: New Pydantic request/response models with length limits; reuses `require_api_key`; explicit status codes; endpoint body thin, logic in `backend/agents/quote_referral_agent/`; the underwriting-check node's span sets `gen_ai.operation.name`/`gen_ai.provider.name`. PASS.
- **III. React/TypeScript Frontend Conventions**: Deferred — this plan covers the backend agent only; a frontend surface is a follow-up task, not required for the agent itself to exist and be tested.
- **IV. Secrets Never Printed/Logged**: No new secrets; nothing sensitive to log beyond what `/api/ask` already avoids. PASS.
- **V. No Credentials in Git**: No new secrets. PASS.
- **VI. Pinned pip Dependencies**: `langgraph` already pinned; no new dependency. PASS.
- **VII. Every Step Documented in README**: Logged in `README_LANGGRAPH.md`. PASS (ongoing).
- **VIII. Honest Reporting**: Implementation will be checked against fakes first; a real Azure run is a separate, clearly-labeled step, not claimed until done. PASS.
- **IX. Deployment Safety**: No deploy in this plan.

No violations requiring justification.

## Project Structure

### Documentation (this feature)

```text
specs/001-referral-agent/
├── plan.md              # This file
├── data-model.md        # Phase 1 output
└── tasks.md             # Task list
```

(No `research.md`/`contracts/`/`quickstart.md` — the feature is small enough that research decisions and the one endpoint's contract are folded into this plan and data-model.md instead of separate files.)

### Source Code (repository root)

```text
backend/
├── agents/
│   └── referral_agent/
│       └── referral_agent.py            # QuoteState TypedDict, all nodes (create_quote, check_underwriting_rules,
│                                         # auto_approve, refer_to_underwriter), route_decision, and the compiled StateGraph
├── api/
│   └── ragapi.py                        # Gets one new route, POST /api/quotes/decision (thin: calls into referral_agent.py)
└── tests/
    └── test_referral_agent.py           # Unit tests for pricing/routing/decision logic with a fake LLM and fake retriever
```

**Structure Decision**: New sibling subpackage `backend/agents/referral_agent/` under the `backend/agents/` parent package (created for the earlier Claims Eligibility Agent attempt, kept as the home for LangGraph agents generally). Owner-authored as one file (`referral_agent.py`) holding the state, all nodes, and the compiled graph, rather than one file per node — a deliberate deviation from the rest of the backend's one-concern-per-file convention, acceptable at this size. No frontend changes in this plan; the agent is reachable via its own endpoint for now.

## Complexity Tracking

Not applicable — no Constitution Check violations.
