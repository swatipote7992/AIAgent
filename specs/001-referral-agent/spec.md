# Feature Specification: Quote & Underwriting Referral Agent

**Feature Branch**: `001-referral-agent`

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "A LangGraph agent that prices a quote for a vehicle, then checks the quote against underwriting rules (via the existing retrieval stage over the policy documents) to decide whether it can be auto-approved or must be referred to a human underwriter, replacing the earlier, larger Claims Eligibility Agent idea as a smaller first LangGraph use case."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Get an instant quote decision for a straightforward vehicle (Priority: P1)

A user provides a vehicle make and model. The agent prices a quote and checks it against the underwriting rules found in the policy documents. When nothing about the combination needs a closer look, the agent auto-approves the quote and shows the amount.

**Why this priority**: This is the only path that delivers value by itself — pricing with no decision step would not be "underwriting," and there is nothing to refer without a quote to check first.

**Independent Test**: Can be fully tested by requesting a quote for a vehicle make/model that the underwriting rules do not flag, and confirming the response is an auto-approved decision with the quote amount.

**Acceptance Scenarios**:

1. **Given** a vehicle make and model that underwriting rules do not flag for review, **When** the user requests a quote, **Then** the agent returns an auto-approved decision together with the quote amount.
2. **Given** an auto-approved decision, **When** the user reviews the response, **Then** it is clear the amount shown is the approved quote, not an estimate awaiting further review.

---

### User Story 2 - Get referred to a human underwriter when the rules say so (Priority: P2)

The quote for a vehicle make/model matches something flagged in the underwriting rules (for example, a make or a price combination the rules single out). Rather than approving it automatically, the agent says the quote needs human review and why.

**Why this priority**: Protects the business from auto-approving quotes the underwriting rules exist specifically to catch; it only changes the outcome for a subset of requests, so it is secondary to the base quote-and-approve flow.

**Independent Test**: Can be fully tested by requesting a quote for a vehicle make/model known to be flagged by the underwriting rules, and confirming the response is a referred-to-underwriter decision, not an auto-approval.

**Acceptance Scenarios**:

1. **Given** a vehicle make and model that the underwriting rules flag for review, **When** the user requests a quote, **Then** the agent returns a referred-to-underwriter decision and names which underwriting consideration triggered it.
2. **Given** a referred decision, **When** the user reviews the response, **Then** it is clear the quote amount shown is not yet approved.

---

### Edge Cases

- What happens when the vehicle make/model is not recognized at all (not one of the sample policy brands)?
- What happens when the underwriting rule check cannot find any relevant content to decide with (the retrieval stage returns nothing useful)?
- What happens when the make/model is given with inconsistent casing or formatting (e.g. "bmw" vs "BMW")?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST accept a vehicle make and model from the user.
- **FR-002**: System MUST produce a quote amount for that vehicle make and model.
- **FR-003**: System MUST check the quote against underwriting-relevant content retrieved through the existing retrieval stage before returning a decision.
- **FR-004**: System MUST return exactly one of two decisions for a given quote: auto-approved or referred to underwriter.
- **FR-005**: When the decision is "referred to underwriter," System MUST state which underwriting consideration triggered the referral.
- **FR-006**: System MUST treat the make/model comparison against underwriting rules as case-insensitive (FR-001's edge case).
- **FR-007**: When the retrieval stage returns no relevant underwriting content for a request, System MUST default to referring the quote to a human underwriter rather than auto-approving without having checked anything.
- **FR-008**: System MUST require the same authentication already required for the existing question-answering capability before accepting a quote request.

### Key Entities

- **Quote Request**: The vehicle make and model a user asks to price.
- **Quote**: The priced amount for a Quote Request.
- **Underwriting Decision**: The outcome for one Quote — auto-approved or referred to underwriter — together with the quote amount and, when referred, the triggering consideration.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user requesting a quote for an unflagged vehicle receives an auto-approved decision with an amount in one call, with no additional back-and-forth.
- **SC-002**: 100% of quotes for vehicle makes/models the underwriting rules flag are referred rather than auto-approved, in test cases exercised.
- **SC-003**: Every referred decision names the specific consideration that triggered it, so a user never sees "referred" with no stated reason.

## Assumptions

- Quote pricing itself (the actual rating/pricing logic) is a placeholder for this feature — a simple, deterministic calculation stands in for real actuarial pricing, consistent with this being the project's sample/fictional data. Replacing it with real pricing logic is out of scope here.
- "Underwriting rules" means whatever underwriting-relevant content already exists in the sample policy documents (`backend/data/`); no new document is added for this feature.
- This feature reuses the existing application's authentication (the same key-based access already required to ask a question) rather than introducing a new sign-in method.
- Like the existing single-pass question-answering endpoint, one quote request is a single call with no multi-turn state — there is no clarification loop in this feature (unlike the superseded Claims Eligibility Agent idea).
