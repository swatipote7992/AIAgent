# Quickstart: Validating the Claims Eligibility Agent

This is a validation guide for once the feature is implemented (tasks not yet written). It proves the three user stories in [spec.md](spec.md) end to end, without duplicating the contract or data model — see [contracts/claims_turn_api.md](contracts/claims_turn_api.md) and [data-model.md](data-model.md) for the exact shapes.

## Prerequisites

- Backend running locally per [README.md](../../README.md)'s Setup section (`uvicorn api.ragapi:app --port 8000`), with the existing Azure AI Search index already populated — this feature reuses that index, it does not need re-indexing.
- `API_KEY` set the same way `/api/ask` already needs it (or unset for local dev, same as today).

## Scenario 1 — clear incident, no clarification needed (User Story 1, P1)

1. `POST /api/claims/turn` with a well-documented incident description that maps clearly to an existing policy clause (e.g. a straightforward collision claim, same kind of incident already used in the golden eval data) and `session_id: null`.
2. Expect `status: "concluded"` on the first call, one entry in `verdicts`, `result` of `likely_covered` or `likely_not_covered`, at least one citation, and the fixed advisory wording present.

## Scenario 2 — missing detail, one clarification round (User Story 2, P2)

1. `POST /api/claims/turn` with a vague description (e.g. "my car got damaged") and `session_id: null`.
2. Expect `status: "needs_clarification"` and a `session_id` to reuse.
3. `POST /api/claims/turn` again with that `session_id` and an answer supplying the missing detail.
4. Expect `status: "concluded"` with a verdict, same as Scenario 1.

## Scenario 2b — contradictory answers (FR-014)

1. Start a session, answer a clarifying question with one date/detail.
2. On the next clarifying answer, give a contradicting value for the same detail.
3. Expect `status: "needs_clarification"` again, with a `question` that names the contradiction and asks the user to confirm or correct it — not a silent switch to the new value, and not an immediate verdict.

## Scenario 2c — clarification round cap (Edge Case)

1. Keep answering with still-vague information for 3 rounds.
2. Expect that by the 4th server turn, the session reaches `status: "concluded"` with `result: "unclear"` rather than asking a 4th question.

## Scenario 3 — ambiguous policy language, escalate (User Story 3, P3)

1. `POST /api/claims/turn` with an incident description known to map to a policy clause that is ambiguous or self-contradictory in the sample policy documents.
2. Expect a verdict entry with `escalate: true` and `result: "unclear"`, and no claim that the incident is definitely covered or not.

## Scenario 4 — multiple incidents in one message (FR-013)

1. `POST /api/claims/turn` with a message describing two clearly distinct incidents.
2. Expect `verdicts` (once concluded) to contain one entry per incident, each with its own `citations`.

## What this does not cover yet

- No UI walkthrough — `ClaimsAssistant.tsx` is planned (see `plan.md`'s Project Structure) but not built; scenarios above are backend-only until then.
- No real Azure OpenAI/Azure AI Search run has been performed for any of this — it is all still at the planning stage. Running these scenarios for real, and recording the result, is tracked for the implementation phase (`/speckit-tasks`, then `/speckit-implement`), consistent with Constitution Principle VIII (Honest Reporting).
