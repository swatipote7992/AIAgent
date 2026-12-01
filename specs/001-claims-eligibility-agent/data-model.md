# Phase 1 Data Model: Claims Eligibility Agent

Entities as named in [spec.md](spec.md)'s Key Entities section, translated into the fields the graph state and API need. None of this is persisted (see `research.md`); it lives only in LangGraph's in-memory checkpointer for the life of one claim session.

## Claim Session

One user's end-to-end attempt to get eligibility verdict(s) for the incident(s) described in one opening message.

| Field | Type | Notes |
|---|---|---|
| `session_id` | string | Generated server-side on first turn; the client must send it back on every following turn. |
| `original_description` | string | The first free-text message. Never logged (FR-012). |
| `incidents` | list of `Claim Incident` | One or more, detected from the original description (FR-013). |
| `clarification_round_count` | integer | Shared across the whole session; capped at 3 (spec Assumption). Incremented on every clarifying question asked, including ones raised to resolve a contradiction (FR-014). |
| `status` | enum: `in_progress`, `concluded` | `concluded` once every incident has a verdict or an escalation. |

## Claim Incident

A single distinct incident detected within the session (usually one, sometimes more per FR-013).

| Field | Type | Notes |
|---|---|---|
| `incident_id` | string | Stable within the session; used to match a verdict back to its incident. |
| `claim_details` | list of `Claim Detail` | Grows as the user answers clarifying questions. |
| `pending_question` | string or null | The clarifying question currently waiting on an answer, if any. |
| `outcome` | `Eligibility Verdict` or null | Set once this incident reaches a conclusion. |

## Claim Detail

A single structured fact extracted from the original description or a clarification answer.

| Field | Type | Notes |
|---|---|---|
| `kind` | enum: `incident_type`, `date`, `damaged_item`, `other` | What the fact is about (FR-002's "what happened, when, what's damaged", plus a catch-all). |
| `value` | string | The extracted fact itself. Never logged. |
| `source_turn` | integer | Which turn in the session supplied it (0 = original description); used to detect contradictions (FR-014) by comparing new facts of the same `kind` against earlier ones. |

**Validation rule**: a new `Claim Detail` whose `kind` matches an existing one for the same incident, with a materially different `value`, is a contradiction — handled per FR-014 rather than silently overwritten.

## Policy Clause Citation

A specific passage relied on for a verdict or named in an escalation.

| Field | Type | Notes |
|---|---|---|
| `source` | string | Document file name, same field already used by the existing retrieval chunks (`metadata.source`). |
| `page` | string | Same as the existing `page_label` metadata. |
| `excerpt` | string | The cited passage text, for display next to the verdict. |

## Eligibility Verdict

The outcome for one `Claim Incident`.

| Field | Type | Notes |
|---|---|---|
| `result` | enum: `likely_covered`, `likely_not_covered`, `unclear` | Exactly one of the three (FR-007). |
| `citations` | list of `Policy Clause Citation` | At least one when `result` is `likely_covered` or `likely_not_covered` (FR-008); may be empty when escalating. |
| `escalate` | boolean | True when the policy language was ambiguous/contradictory (FR-009); `result` is still set (typically `unclear`) alongside it. |
| `advisory_notice` | string | Fixed text confirming the verdict is advisory, not a binding decision (FR-010); same wording on every verdict. |

## State Transitions (per Claim Incident)

```
extracted → (missing/contradictory detail) → awaiting_clarification → extracted   [loops, capped by session-wide round count]
extracted → (enough detail, clear policy match) → verdict_reached
extracted → (enough detail, ambiguous/contradictory policy language) → escalated
awaiting_clarification → (round cap reached) → verdict_reached (result = unclear)
```

A `Claim Session` is `concluded` once every one of its `Claim Incident`s has reached `verdict_reached` or `escalated`.
