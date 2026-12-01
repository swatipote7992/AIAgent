# Feature Specification: Claims Eligibility Agent

**Feature Branch**: `001-claims-eligibility-agent`

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "LangGraph Claims Eligibility Agent: an AI agent built with LangGraph that helps a user determine whether a described car-insurance incident is covered under their policy. The agent takes a free-text description of an incident, extracts the relevant claim details (what happened, when, what's damaged), retrieves the relevant policy clauses using the existing retrieval stage, and determines whether it has enough information to give an eligibility answer. If details are missing or ambiguous, the agent asks the user a targeted clarifying question and loops until it has enough information (or a reasonable number of clarification rounds is reached). Once it has enough information, it produces an eligibility verdict (likely covered / likely not covered / unclear) with citations to the specific policy clauses it relied on. If the policy language is genuinely ambiguous or contradictory, the agent says so explicitly and recommends escalation to a human reviewer rather than guessing. This is a new capability distinct from the existing single-pass question-answering endpoint; it requires multi-step state (tracking what's been asked and answered) and branching/looping logic, which is why it should be built as a LangGraph graph rather than the current LangChain chain."

## Clarifications

### Session 2026-12-01

- Q: When a single incident description describes more than one distinct incident, what should the agent do? → A: Attempt to produce a separate eligibility verdict (with its own citations) for each distinct incident it detects in the message.
- Q: When a user's answer to a clarifying question contradicts something they said earlier in the same session, what should the agent do? → A: Point out the contradiction and ask the user to confirm or correct it before continuing.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Get a coverage verdict from a clear incident description (Priority: P1)

A user describes a car-insurance incident in their own words. The agent extracts what happened, finds the relevant parts of the policy, and tells the user whether the incident is likely covered, likely not covered, or unclear — pointing to the exact policy clauses it relied on.

**Why this priority**: This is the core value of the feature. Without it, there is nothing to clarify or escalate.

**Independent Test**: Can be fully tested by describing a well-documented incident that maps clearly to an existing policy clause (e.g. a clear-cut collision claim) and confirming the agent returns a verdict with a citation, with no clarifying questions needed.

**Acceptance Scenarios**:

1. **Given** a user describes an incident with enough detail to match a specific policy clause, **When** they submit the description, **Then** the agent returns a verdict (likely covered or likely not covered) with a citation to the specific clause it used.
2. **Given** the agent has produced a verdict, **When** the user reviews the response, **Then** the response makes clear the verdict is advisory, not a binding claims decision.

---

### User Story 2 - Answer a clarifying question when details are missing (Priority: P2)

A user gives an incomplete or ambiguous description. The agent asks one targeted follow-up question at a time until it has enough information, then produces a verdict.

**Why this priority**: Most real incident descriptions are incomplete; without this, the agent can only handle already-complete descriptions, which is a small fraction of real use.

**Independent Test**: Can be fully tested by submitting a vague description (e.g. "my car got damaged"), confirming the agent asks a specific clarifying question rather than guessing, and confirming it reaches a verdict once the missing details are supplied.

**Acceptance Scenarios**:

1. **Given** a user's description is missing a detail needed to assess coverage, **When** they submit it, **Then** the agent asks one specific clarifying question about that missing detail rather than asking for everything at once.
2. **Given** the user answers the clarifying question, **When** the agent has enough information, **Then** it produces a verdict with citations; **When** it still lacks enough information after a reasonable number of rounds, **Then** it produces an "unclear" verdict rather than continuing to ask indefinitely.
3. **Given** a user's answer contradicts a detail they gave earlier in the same session, **When** the agent detects the contradiction, **Then** it points this out and asks the user to confirm or correct it before continuing, rather than silently picking one of the two answers.

---

### User Story 3 - Flag ambiguous policy language for human review (Priority: P3)

The agent finds that the policy language relevant to the incident is genuinely ambiguous or contradictory. Rather than guessing, it tells the user this plainly and recommends the claim be escalated to a human reviewer.

**Why this priority**: This protects users and the business from confidently wrong answers in the cases that matter most (genuinely unclear policy wording), but it only applies to a subset of cases, so it is lower priority than the core verdict flow.

**Independent Test**: Can be fully tested by submitting an incident that maps to a policy clause known to be ambiguous or self-contradictory, and confirming the agent states the ambiguity explicitly and recommends escalation instead of returning a confident verdict.

**Acceptance Scenarios**:

1. **Given** the policy clauses relevant to an incident are ambiguous or contradict each other, **When** the agent would otherwise need to guess, **Then** it states the ambiguity explicitly and recommends escalation to a human reviewer instead of returning "likely covered" or "likely not covered."

---

### Edge Cases

- What happens when the incident description is too vague to extract any claim details at all (e.g. a single word)?
- When the user's answers across clarification rounds contradict each other, the agent points out the contradiction and asks the user to confirm or correct it before continuing (see FR-014); this exchange still counts toward the clarification round cap.
- What happens when the clarification round limit is reached without enough information to decide? (The agent must still respond with an "unclear" verdict rather than stopping silently or looping forever.)
- When the incident description actually describes more than one distinct incident in a single message, the agent detects each one and produces a separate eligibility verdict for each, each with its own citations (see FR-013).
- What happens when no policy document in the system is relevant to the described incident at all?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST accept a free-text description of a car-insurance incident from the user.
- **FR-002**: System MUST extract the claim details needed to assess coverage from the description (at minimum: what happened, when, and what was damaged).
- **FR-003**: System MUST retrieve the policy clauses relevant to the extracted claim details.
- **FR-004**: System MUST determine, after each piece of information it has, whether it has enough detail and policy evidence to produce a verdict, or whether it must ask for more information.
- **FR-005**: When information is missing or ambiguous, System MUST ask the user one targeted clarifying question at a time, rather than requesting everything at once.
- **FR-006**: System MUST cap the number of clarification rounds and MUST produce a verdict (including "unclear") once that cap is reached, rather than continuing to ask indefinitely.
- **FR-007**: System MUST produce exactly one of three eligibility verdicts for a given incident: likely covered, likely not covered, or unclear.
- **FR-008**: System MUST cite the specific policy clause(s) it relied on for every verdict it produces, except when it is recommending escalation under FR-009.
- **FR-009**: When the policy language relevant to an incident is genuinely ambiguous or contradictory, System MUST say so explicitly and recommend escalation to a human reviewer instead of producing a "likely covered" or "likely not covered" verdict.
- **FR-010**: System MUST state in every verdict that the result is advisory and not a binding claims decision.
- **FR-011**: System MUST require the same authentication already required for the existing question-answering capability before accepting an incident description.
- **FR-012**: System MUST NOT log the user's incident description or any of their clarification answers, consistent with the existing rule that question text is never logged.
- **FR-013**: When a user's description contains more than one distinct incident, System MUST detect each incident separately and produce an independent eligibility verdict, with its own citations, for each one, rather than merging them into a single verdict.
- **FR-014**: When a user's answer contradicts a claim detail they provided earlier in the same session, System MUST point out the contradiction and ask the user to confirm or correct it before using that detail, rather than silently keeping either the old or the new value.

### Key Entities

- **Claim Session**: One user's end-to-end attempt to get an eligibility verdict for the incident(s) described in one message; holds the original description, the one or more distinct incidents detected within it, the clarification exchanges so far (per incident, if more than one), the current count of clarification rounds, and whether it has concluded.
- **Claim Detail**: A single structured fact extracted from the user's description or a clarification answer (e.g. incident type, date, what was damaged).
- **Policy Clause Citation**: A specific passage from a policy document that a verdict or an escalation recommendation is based on, identified by its source document and location.
- **Eligibility Verdict**: The outcome of a Claim Session — likely covered, likely not covered, or unclear — together with its citations and, when applicable, an escalation recommendation.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user describing a clear, well-documented incident receives a verdict with at least one supporting citation without needing more than one clarifying question.
- **SC-002**: When information is missing, the agent reaches a verdict (including "unclear") within a bounded number of clarifying questions rather than continuing indefinitely, in 100% of sessions.
- **SC-003**: At least 90% of "likely covered" or "likely not covered" verdicts include at least one policy clause citation.
- **SC-004**: 100% of incidents involving genuinely ambiguous or contradictory policy language, in test cases exercised, are flagged for human escalation rather than given a confident but unsupported verdict.
- **SC-005**: Users can identify, from the verdict text alone, that the result is advisory rather than an official claims decision.

## Assumptions

- The clarification round cap is a small fixed number (assumed 3) chosen to keep the conversation short; it can be tuned later without changing the feature's behavior from the user's point of view.
- This feature reuses the existing application's authentication (the same key-based access already required to ask a question) rather than introducing a new sign-in method.
- "Escalation to a human reviewer" means the agent's response clearly flags the case and recommends escalation; actually routing the case to a human team (ticketing, notifications) is a separate capability and out of scope for this feature.
- The agent assesses coverage against whichever policy document(s) are relevant to the details the user provides; it does not require the user to separately select a policy brand up front, but will ask a clarifying question if it cannot tell which policy applies.
- This feature covers the incident/claim types already represented in the existing policy documents; incident types with no related policy content simply result in an "unclear" verdict with no citation, rather than being treated as a separate error case.
- Claim Session state exists only for the life of the conversation; it is not persisted to a database or used for audit/reporting in this feature.
