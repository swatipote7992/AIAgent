---
description: "Task list for the Claims Eligibility Agent feature"
---

# Tasks: Claims Eligibility Agent

**Input**: Design documents from `specs/001-claims-eligibility-agent/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/claims_turn_api.md, quickstart.md (all present)

**Tests**: Included for every phase. The project constitution's Principle I (Test-First, NON-NEGOTIABLE) requires tests to be written before or with the implementation and seen to fail for the right reason first, so test tasks are not optional here even though the spec did not separately request TDD. Tests use a fake chat model and a fake retriever — no Azure OpenAI or Azure AI Search calls (Principle I also forbids that in non-integration tests).

**Organization**: Tasks are grouped by user story (from spec.md) to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)

## Path Conventions

Web app per plan.md: `backend/claims/`, `backend/api/`, `backend/tests/`, `frontend/src/`.

---

## Phase 1: Setup

**Purpose**: Create the new package skeletons. No new dependencies — `langgraph` and friends are already pinned in `backend/requirements.txt`.

- [ ] T001 Create the `backend/claims/` package (empty `__init__.py`) alongside `backend/indexing/`, `backend/retrieval/`, `backend/guardrails/`
- [ ] T002 [P] Create `backend/tests/test_claims_graph.py` and `backend/tests/test_claims_api.py` as empty test files (test-first: filled in within each story phase below, before that story's implementation)
- [ ] T003 [P] Create `frontend/src/components/` entry point `ClaimsAssistant.tsx` as an empty component shell, matching the existing component style in `frontend/src/`

**Checkpoint**: Package skeletons exist; nothing functional yet.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The shared state, session store, error types and API schemas every user story needs. No user story can be implemented until this phase is done.

**⚠️ CRITICAL**: Blocks Phase 3, 4 and 5.

- [ ] T004 [P] Define the `Claim Session`, `Claim Incident`, `Claim Detail`, `Policy Clause Citation` and `Eligibility Verdict` state shapes in `backend/claims/claims_state.py`, per data-model.md: `Claim Session.clarification_round_count` capped at 3 and shared across the whole session (spec Assumption); `Claim Detail.kind` restricted to the enum `incident_type`, `date`, `damaged_item`, `other`; `Eligibility Verdict.result` restricted to the enum `likely_covered`, `likely_not_covered`, `unclear`; `Eligibility Verdict.citations` required to be non-empty when `escalate` is `False` (FR-008)
- [ ] T005 [P] Define `ClaimSessionNotFoundError` and `ClaimSessionExpiredError` in `backend/claims/claims_exceptions.py`
- [ ] T006 Implement `backend/claims/claims_session_store.py` wrapping LangGraph's `MemorySaver` checkpointer, keyed by `session_id` (generated with `uuid4` on first turn); raises `ClaimSessionNotFoundError` for an unknown `session_id` (depends on T004, T005)
- [ ] T007 [P] Define `ClaimTurnRequest` (`session_id: str | None`, `message: str` with `min_length=1, max_length=1000` per the contract) and `ClaimTurnResponse` (`session_id`, `status` enum `needs_clarification`/`concluded`, optional `question`, optional `verdicts` list) Pydantic models in `backend/api/claims_schemas.py`, per contracts/claims_turn_api.md
- [ ] T008 [P] Write `backend/tests/test_claims_graph.py::test_session_store_roundtrip` (save then load a session by id; loading an unknown id raises `ClaimSessionNotFoundError`) and confirm it fails before T006 exists, per Principle I
- [ ] T009 [P] Add a fake chat model and a fake retriever fixture to `backend/tests/test_claims_graph.py` (no Azure calls), reused by every story's node tests below

**Checkpoint**: State, store, errors and schemas exist and are tested; user story implementation can begin.

---

## Phase 3: User Story 1 - Get a coverage verdict from a clear incident description (Priority: P1) 🎯 MVP

**Goal**: A user describes a clear incident; the agent extracts the details, retrieves the relevant policy clauses, and returns a verdict with at least one citation and the fixed advisory notice, with no clarifying question needed.

**Independent Test**: `POST /api/claims/turn` with a well-documented incident (per quickstart.md Scenario 1) returns `status: "concluded"` with one verdict, a citation, and the advisory notice — no `session_id` round-trip needed.

### Tests for User Story 1 ⚠️

> Write these tests FIRST, confirm they FAIL before the matching implementation task.

- [ ] T010 [P] [US1] Write `backend/tests/test_claims_graph.py::test_extract_claim_details_single_incident` (expects `incident_type`, `date`, `damaged_item` facts extracted from a clear description, per FR-002)
- [ ] T011 [P] [US1] Write `backend/tests/test_claims_graph.py::test_retrieve_policy_clauses_uses_existing_retriever` (asserts it calls the same `get_retriever()` as `retrieval/retrieval.py`, per FR-003 and research.md)
- [ ] T012 [P] [US1] Write `backend/tests/test_claims_graph.py::test_produce_verdict_cites_sources` (verdict has `result` in the FR-007 enum, `citations` non-empty, and `advisory_notice` set, per FR-008/FR-010)
- [ ] T013 [P] [US1] Write `backend/tests/test_claims_graph.py::test_produce_verdict_multiple_incidents` (a description with two distinct incidents yields two `Claim Incident` entries, each with its own verdict and citations, per FR-013)
- [ ] T014 [P] [US1] Write `backend/tests/test_claims_api.py::test_claims_turn_concluded_on_first_call` (contract test: posts a clear incident with `session_id: null`, expects the `status: "concluded"` shape from contracts/claims_turn_api.md, and a 401 when `X-API-Key` is missing/wrong, per FR-011)

### Implementation for User Story 1

- [ ] T015 [US1] Implement `extract_claim_details` node in `backend/claims/extract_claim_details.py`: one Azure OpenAI chat call (reusing the `AzureChatOpenAI` construction pattern from `backend/retrieval/chain_llm.py::build_llm`) that extracts `Claim Detail`s, detecting one or more distinct incidents per FR-013; the span sets `gen_ai.operation.name`/`gen_ai.provider.name` per Constitution Principle II, same as `chain_llm.py` (depends on T004, T010, T013)
- [ ] T016 [US1] Implement `retrieve_policy_clauses` node in `backend/claims/retrieve_policy_clauses.py`, calling `retrieval.retrieval.get_retriever()` per incident's claim details, wrapped in a `@traced("claims_retrieval")` span like `chain_llm.py::retrieve_chunks` (depends on T011)
- [ ] T017 [US1] Implement `produce_verdict` node in `backend/claims/produce_verdict.py`: builds one `Eligibility Verdict` per incident with `result`, `citations` (mapped from retrieved chunks' `source`/`page_label`/text per data-model.md's Policy Clause Citation) and the fixed `advisory_notice` text, per FR-007/FR-008/FR-010 (depends on T004, T012, T013)
- [ ] T018 [US1] Implement `backend/claims/claims_graph.py`: build the `StateGraph` wiring `extract_claim_details → retrieve_policy_clauses → produce_verdict` for the straight-through (no clarification needed) path, compiled with the `MemorySaver` from T006, and expose `run_claim_turn(session_id, message)` (depends on T006, T015, T016, T017)
- [ ] T019 [US1] Add `POST /api/claims/turn` route to `backend/api/ragapi.py`, reusing the `require_api_key` dependency (FR-011) and the existing rate limiter decorators, delegating to `claims_graph.run_claim_turn`, using the schemas from T007 (depends on T007, T018)
- [ ] T020 [US1] Confirm T014's contract test and T010-T013's node tests pass against the new implementation

**Checkpoint**: User Story 1 is independently functional — a clear single- or multi-incident description gets a cited verdict in one call.

---

## Phase 4: User Story 2 - Answer a clarifying question when details are missing (Priority: P2)

**Goal**: An incomplete description gets one targeted clarifying question at a time, looping (capped at 3 rounds total) until there's enough information for a verdict; a contradictory answer gets flagged instead of silently applied.

**Independent Test**: Per quickstart.md Scenarios 2, 2b and 2c — a vague description gets a `needs_clarification` response; answering it reaches `concluded`; a contradicting answer gets another `needs_clarification` naming the conflict; running out the round cap still reaches `concluded` with `result: "unclear"`.

### Tests for User Story 2 ⚠️

- [ ] T021 [P] [US2] Write `backend/tests/test_claims_graph.py::test_decide_next_step_asks_when_detail_missing` (missing `date` or `damaged_item` routes to a clarifying question, not a verdict, per FR-004/FR-005)
- [ ] T022 [P] [US2] Write `backend/tests/test_claims_graph.py::test_decide_next_step_flags_contradiction` (a new `Claim Detail` of the same `kind` with a materially different `value` than an earlier one, per data-model.md's validation rule, routes to a clarifying question naming the contradiction, per FR-014)
- [ ] T023 [P] [US2] Write `backend/tests/test_claims_graph.py::test_round_cap_forces_unclear_verdict` (after 3 clarification rounds without enough information, routes to `produce_verdict` with `result: "unclear"` instead of asking again, per FR-006 and the Edge Cases section)
- [ ] T024 [P] [US2] Write `backend/tests/test_claims_api.py::test_claims_turn_round_trip_with_session_id` (contract test: first call returns `needs_clarification` with a `session_id`; second call with that `session_id` and an answer returns `concluded`)

### Implementation for User Story 2

- [ ] T025 [US2] Implement `decide_next_step` node in `backend/claims/decide_next_step.py`: routes each incident to another clarifying question (missing detail or contradiction per FR-014), to `produce_verdict` (enough information, no contradiction), or forces `produce_verdict` with `result: "unclear"` once `clarification_round_count` reaches 3 (FR-006) (depends on T004, T021, T022, T023)
- [ ] T026 [US2] Extend `backend/claims/claims_graph.py`'s `StateGraph` with the conditional edge from `decide_next_step` back to `extract_claim_details` (to absorb the clarifying answer) or forward to `produce_verdict`, and increment `clarification_round_count` on every clarifying question asked including contradiction follow-ups (FR-014) (depends on T018, T025)
- [ ] T027 [US2] Extend `backend/api/ragapi.py`'s `POST /api/claims/turn` handler to accept a non-null `session_id` on the request and route it through the existing session store (T006) instead of starting a new session, returning 422 for an unknown `session_id` per contracts/claims_turn_api.md (depends on T019, T006)
- [ ] T028 [US2] Confirm T021-T024's tests pass against the new implementation

**Checkpoint**: User Stories 1 and 2 both work independently; the agent can now hold a multi-turn conversation.

---

## Phase 5: User Story 3 - Flag ambiguous policy language for human review (Priority: P3)

**Goal**: When the retrieved policy clauses for an incident are genuinely ambiguous or contradict each other, the agent says so and recommends escalation instead of guessing a verdict.

**Independent Test**: Per quickstart.md Scenario 3 — an incident mapping to a known-ambiguous policy clause returns a verdict entry with `escalate: true` and no confident `likely_covered`/`likely_not_covered` claim.

### Tests for User Story 3 ⚠️

- [ ] T029 [P] [US3] Write `backend/tests/test_claims_graph.py::test_decide_next_step_detects_ambiguous_policy_clauses` (retrieved clauses that disagree route to escalation, not to another clarifying question or a confident verdict, per FR-009)
- [ ] T030 [P] [US3] Write `backend/tests/test_claims_graph.py::test_produce_verdict_escalation_shape` (an escalated verdict has `escalate: true`, `result: "unclear"`, and may have empty `citations`, per FR-009 and data-model.md)
- [ ] T031 [P] [US3] Write `backend/tests/test_claims_api.py::test_claims_turn_escalation_response` (contract test: the `verdicts` entry in the response includes `escalate: true` for this case)

### Implementation for User Story 3

- [ ] T032 [US3] Extend `decide_next_step` in `backend/claims/decide_next_step.py` to detect ambiguous/contradictory policy clauses among the chunks retrieved for an incident, routing to escalation rather than to a clarifying question or a confident verdict (FR-009) (depends on T025, T029)
- [ ] T033 [US3] Extend `produce_verdict` in `backend/claims/produce_verdict.py` to build the escalation form of `Eligibility Verdict` (`escalate: true`, `result: "unclear"`) per data-model.md (depends on T017, T030)
- [ ] T034 [US3] Confirm T029-T031's tests pass against the new implementation

**Checkpoint**: All three user stories are independently functional.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Frontend surface, documentation, and the honest-reporting check that nothing here has touched Azure yet.

- [ ] T035 [P] Add `askClaimsAgent()` to `frontend/src/api.ts`, calling `POST /api/claims/turn` the same way `askQuestion()` calls `/api/ask` (shared `API_URL`/`API_KEY`), per Constitution Principle III
- [ ] T036 [P] Add `ClaimTurnResponse` and related types to `frontend/src/types.ts`, matching contracts/claims_turn_api.md, with no implicit `any`
- [ ] T037 Implement `frontend/src/components/ClaimsAssistant.tsx`: a conversation view distinct from the existing single-turn Ask UI — holds the `session_id` across turns, shows the clarifying question or the verdict(s)/escalation notice, per User Stories 1-3 (depends on T003, T035, T036)
- [ ] T038 Run `npm run build` in `frontend/` and confirm it passes (type check + build), per Constitution Principle III
- [ ] T039 Run `python -m pytest` in `backend/` and confirm the full `backend/tests/test_claims_graph.py` and `backend/tests/test_claims_api.py` suites pass
- [ ] T040 Run `pip check` in `backend/` and confirm no dependency conflicts, per Constitution Principle VI
- [ ] T041 Work through quickstart.md's scenarios against a real local run (real Azure OpenAI/Azure AI Search, not the fakes used in T008-T034) and record in README_LANGGRAPH.md exactly what was verified and what was not, per Constitution Principle VIII (Honest Reporting) — ask the owner before any step that would call Azure OpenAI in bulk or touch the deployed app

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories.
- **User Story 1 (Phase 3)**: Depends on Foundational only.
- **User Story 2 (Phase 4)**: Depends on Foundational; extends the graph and endpoint US1 built (T018, T019), so build after US1.
- **User Story 3 (Phase 5)**: Depends on Foundational; extends `decide_next_step`/`produce_verdict` from US2/US1, so build after US2.
- **Polish (Phase 6)**: Depends on whichever user stories are in scope for the release.

### User Story Dependencies

- **US1 (P1)**: No dependency on US2/US3; independently testable and demoable as the MVP.
- **US2 (P2)**: Builds on US1's graph and endpoint (adds the clarification loop); independently testable via its own scenarios once US1 exists.
- **US3 (P3)**: Builds on US2's `decide_next_step` (adds the escalation branch); independently testable via its own scenario once US1 and US2 exist.

### Parallel Opportunities

- T002, T003 (Setup) in parallel.
- T004, T005, T007, T008, T009 (Foundational) in parallel once T001 is done; T006 depends on T004/T005.
- Within US1: T010-T014 (tests) in parallel; then T015-T017 in parallel (different files), T018 after all three, T019 after T018.
- Within US2: T021-T024 (tests) in parallel; T025 after, T026 after T025, T027 after T026.
- Within US3: T029-T031 (tests) in parallel; T032 then T033.
- T035, T036 (Polish, different files) in parallel.

---

## Parallel Example: User Story 1

```bash
# Tests together:
Task: "Write test_extract_claim_details_single_incident in backend/tests/test_claims_graph.py"
Task: "Write test_retrieve_policy_clauses_uses_existing_retriever in backend/tests/test_claims_graph.py"
Task: "Write test_produce_verdict_cites_sources in backend/tests/test_claims_graph.py"
Task: "Write test_produce_verdict_multiple_incidents in backend/tests/test_claims_graph.py"

# Nodes together (different files):
Task: "Implement extract_claim_details node in backend/claims/extract_claim_details.py"
Task: "Implement retrieve_policy_clauses node in backend/claims/retrieve_policy_clauses.py"
Task: "Implement produce_verdict node in backend/claims/produce_verdict.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 (Setup) → Phase 2 (Foundational) → Phase 3 (US1).
2. **STOP and VALIDATE**: run quickstart.md Scenario 1 for real, confirm a verdict with a citation.
3. That alone is a demoable MVP: single-turn coverage verdicts, no clarification loop yet.

### Incremental Delivery

1. Setup + Foundational → foundation ready.
2. US1 → validate → optional demo (MVP).
3. US2 → validate Scenarios 2/2b/2c → demo (adds the clarification loop).
4. US3 → validate Scenario 3 → demo (adds escalation).
5. Phase 6 → frontend surface, full test run, honest real-Azure check before calling anything "done."

Deploying any of this to Azure follows the project's existing rule: ask the owner first, every time, even for a small targeted rebuild.
