# Feature Specification: Quote & Underwriting Referral Agent

**Feature Branch**: `001-referral-agent`

**Created**: 2026-12-01

**Status**: Draft (matches the current implementation in `backend/agents/referral_agent/referral_agent.py`)

**Input**: User description: "A LangGraph agent that prices a quote for a vehicle, then checks the quote against an underwriting rule to decide whether it can be auto-approved or must be referred to a human underwriter. Replaces the earlier, larger Claims Eligibility Agent idea as a smaller first LangGraph use case, and is implemented as a single file with a placeholder pricing step and a simple hardcoded underwriting rule rather than real retrieval."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Get an instant quote decision for a straightforward vehicle (Priority: P1)

A user provides a vehicle make and model. The agent prices a quote and checks it against the underwriting rule. When the combination doesn't trip that rule, the agent auto-approves the quote and shows the amount.

**Why this priority**: This is the only path that delivers value by itself — pricing with no decision step would not be "underwriting," and there is nothing to refer without a quote to check first.

**Independent Test**: Call the graph with a vehicle make/model the rule does not flag (anything other than `"BMW"` at the current quote amount), and confirm the result is `decision: "auto-approved"` with a `quote_amount`.

**Acceptance Scenarios**:

1. **Given** a vehicle make and model the underwriting rule does not flag, **When** the user requests a quote, **Then** the agent returns `decision: "auto-approved"` together with the quote amount.

---

### User Story 2 - Get referred to a human underwriter when the rule says so (Priority: P2)

The quote for a vehicle make/model matches the underwriting rule. Rather than approving it automatically, the agent marks it as needing human review.

**Why this priority**: Protects against auto-approving the one case the rule exists to catch; it only changes the outcome for a subset of requests, so it is secondary to the base quote-and-approve flow.

**Independent Test**: Call the graph with `vehicle_make: "BMW"` and a quote amount over 800, and confirm the result is `decision: "referred to underwriter"`.

**Acceptance Scenarios**:

1. **Given** `vehicle_make == "BMW"` and `quote_amount > 800`, **When** the user requests a quote, **Then** the agent returns `decision: "referred to underwriter"` rather than an approval.

---

### Edge Cases

- Make matching is an exact string match against `"BMW"` today — `"bmw"` or `" BMW "` would not match. Not yet handled (see Assumptions).
- There is no handling yet for an unrecognized make/model; the rule simply doesn't trigger, so anything other than `"BMW"` over the threshold is auto-approved by default.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST accept a vehicle make and model from the user.
- **FR-002**: System MUST produce a quote amount for that vehicle make and model.
- **FR-003**: System MUST check the quote against an underwriting rule before returning a decision.
- **FR-004**: System MUST return exactly one of two decisions for a given quote: `auto-approved` or `referred to underwriter`.

### Key Entities

- **Quote Request**: The vehicle make and model a user asks to price.
- **Quote**: The priced amount for a Quote Request (currently a fixed placeholder, see Assumptions).
- **Underwriting Decision**: The outcome for one Quote — `auto-approved` or `referred to underwriter`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user requesting a quote for a make/model the rule does not flag receives an auto-approved decision with an amount in one call.
- **SC-002**: Every quote for `vehicle_make == "BMW"` with `quote_amount > 800` is referred rather than auto-approved.

## Assumptions

- **Pricing is a fixed placeholder** (`850.00` for every request), not real rating logic. Making it vary by make/model is a known follow-up, not yet done.
- **The underwriting check is a hardcoded rule** (`vehicle_make in ("BMW",) and quote_amount > 800`), not the retrieval-backed RAG check originally envisioned. Replacing it with a real retrieval/LLM-based check (using the existing `retrieval/retrieval.py` stage over the policy documents) is a known follow-up, not yet done.
- Make/model matching is case-sensitive today; this is a known gap, not a deliberate decision.
- There is no API endpoint yet — the graph is called directly (`graph.invoke(...)`), not through FastAPI. Wiring it to an endpoint, with the same `X-API-Key` auth as the rest of the backend, is a known follow-up.
- Like the existing single-pass question-answering endpoint, one quote request is a single call with no multi-turn state.
