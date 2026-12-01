---
description: "Task list for the Quote & Underwriting Referral Agent feature"
---

# Tasks: Quote & Underwriting Referral Agent

**Input**: Design documents from `specs/001-referral-agent/`

**Tests**: Included per the constitution's Principle I (Test-First, NON-NEGOTIABLE) — written before/with the implementation, using a fake chat model and fake retriever, no Azure calls.

**Note**: Owner is implementing this by hand as a single file, `backend/agents/referral_agent/referral_agent.py` (state + all nodes + compiled graph together), rather than one file per node. Tasks below are kept at the same granularity as before so progress is still trackable, but they all now point at that one file.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [x] T001 Create `backend/agents/referral_agent/` package (`__init__.py`, `referral_agent.py`) under the existing `backend/agents/` parent package
- [ ] T002 [P] Create `backend/tests/test_referral_agent.py` with a fake chat model and fake retriever fixture, no Azure calls (reused by every test below)

---

## Phase 2: User Story 1 - Get an instant quote decision for a straightforward vehicle (Priority: P1) 🎯 MVP

**Goal**: Price a quote and auto-approve it when underwriting rules don't flag anything.

**Independent Test**: Call the graph with an unflagged vehicle make/model; expect `decision: "auto-approved"` and a `quote_amount`.

### Tests for User Story 1 ⚠️

- [ ] T003 [P] [US1] Write `test_create_quote_sets_amount` (FR-002)
- [ ] T004 [P] [US1] Write `test_check_underwriting_rules_uses_existing_retriever` (asserts it calls `retrieval.retrieval.get_retriever()`, per FR-003)
- [ ] T005 [P] [US1] Write `test_route_decision_approves_when_not_flagged` (FR-004)
- [ ] T006 [P] [US1] Write `test_no_relevant_content_defaults_to_referral` (FR-007: empty retrieval result still routes to refer, not approve)
- [ ] T007 [P] [US1] Write `test_make_model_matching_is_case_insensitive` (FR-006)

### Implementation for User Story 1 (all in `referral_agent.py`)

- [x] T008 [P] [US1] Define `QuoteState` TypedDict in `referral_agent.py` per data-model.md
- [ ] T009 [US1] Implement `create_quote` (placeholder pricing, per spec Assumptions) (depends on T008, T003) — currently a fixed placeholder amount, not yet make/model-based
- [ ] T010 [US1] Implement `check_underwriting_rules`: retrieve via `retrieval.retrieval.get_retriever()` with a query built from the vehicle make/model (case-insensitive, FR-006); one `AzureChatOpenAI` call (same construction pattern as `chain_llm.py::build_llm`) judges `referral_required`/`referral_reason` from the retrieved content; defaults to `referral_required=True` with a generic reason when retrieval returns nothing (FR-007); its span sets `gen_ai.operation.name`/`gen_ai.provider.name` per Constitution Principle II (depends on T008, T004, T006, T007) — currently a hardcoded rule (`vehicle_make == "BMW" and quote_amount > 800`), no retrieval or LLM call yet
- [ ] T011 [US1] Implement `route_decision` (reads `referral_required`, returns `"approve"`/`"refer"`) (depends on T008, T005) — done, matches target behavior
- [ ] T012 [US1] Implement `auto_approve` (sets `decision = "auto-approved"`) — done
- [ ] T013 [US1] Implement `refer_to_underwriter` (sets `decision = "referred to underwriter"`) — done
- [ ] T014 [US1] Wire `StateGraph(QuoteState)`: `create_quote → check_underwriting_rules →(conditional)→ {auto_approve, refer_to_underwriter}`, compiled (depends on T009-T013) — wiring is written, but uses the literal strings `"START"`/`"END"` as node names in `add_edge` instead of the `START`/`END` sentinels imported from `langgraph.graph`; worth checking before relying on `builder.compile()` running correctly
- [ ] T015 [US1] Confirm T003-T007 pass against the implementation

**Checkpoint**: Graph works end to end for both the approve and refer paths.

---

## Phase 3: User Story 2 - Get referred with a named reason (Priority: P2)

**Goal**: Every referral names the triggering underwriting consideration (FR-005).

**Independent Test**: Call the graph with a flagged vehicle make/model; expect `decision: "referred to underwriter"` and a non-empty `referral_reason`.

### Tests for User Story 2 ⚠️

- [ ] T016 [P] [US2] Write `test_referral_names_a_reason` (FR-005: `referral_reason` is set and non-empty whenever `referral_required` is `true`)

### Implementation for User Story 2

- [ ] T017 [US2] Add a `referral_reason` field to `QuoteState` and have `check_underwriting_rules` set it whenever `referral_required` is `true` (depends on T010, T016) — not in the current `referral_agent.py` yet

**Checkpoint**: Both user stories pass independently.

---

## Phase 4: Polish

- [ ] T018 Add `POST /api/quotes/decision` route to `backend/api/ragapi.py` with a Pydantic request/response model, reusing `require_api_key` (FR-008)
- [ ] T019 Run `python -m pytest` in `backend/` and confirm the new test suite passes
- [ ] T020 Run `pip check` in `backend/`
- [ ] T021 Run the graph against the real retriever and a real Azure OpenAI call for one approve case and one refer case; record in README_LANGGRAPH.md exactly what was verified, per Constitution Principle VIII

---

## Dependencies

Setup → US1 (MVP) → US2 → Polish. US2 only adds a reason-naming field on top of US1's existing node, so it is a thin follow-up, not a separate build.
