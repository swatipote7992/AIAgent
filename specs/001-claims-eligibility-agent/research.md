# Phase 0 Research: Claims Eligibility Agent

No `NEEDS CLARIFICATION` markers remained in the Technical Context — the project's existing stack, conventions and the spec's own Assumptions section settled most choices. This records the decisions that were still worth writing down, and the alternatives considered.

## Decision: Use LangGraph's `StateGraph` with a conditional edge, not a longer LangChain chain

**Rationale**: The feature needs to branch (verdict vs. clarify vs. escalate) and loop (up to 3 clarification rounds) based on runtime state. The existing `chain_llm.py` chain (`prompt | llm | StrOutputParser()`) is a fixed pipeline with no branching primitive. LangGraph's conditional edges express "ask again vs. decide" directly as graph routing instead of nested Python `if`/`while` logic spread across a chain, and it is already a pinned dependency.

**Alternatives considered**:
- A hand-rolled loop in a plain Python function calling the existing chain repeatedly. Rejected: re-implements exactly what LangGraph's conditional edges are for, and loses the graph's resumability (see next decision).
- `langgraph-prebuilt`'s `create_react_agent` (a general tool-calling ReAct loop). Rejected: this feature's flow is a fixed small set of steps (extract → retrieve → decide → clarify-or-verdict), not open-ended tool use; a hand-built graph is more predictable and easier to test node-by-node.

## Decision: Hold claim-session state in LangGraph's in-memory `MemorySaver` checkpointer, keyed by a session id

**Rationale**: The spec's Assumptions say session state is conversation-lifetime only, not persisted to a database. LangGraph's checkpointer is built exactly for "pause the graph mid-run, resume it on the next call with the same `thread_id`," which is what a clarifying question needs across two separate HTTP requests. No new storage dependency, no schema.

**Alternatives considered**:
- A new table/row per session in a database. Rejected: the spec explicitly puts persistence out of scope for this feature, and it would be the project's first real database dependency.
- Passing the entire conversation state back and forth in the HTTP request/response body (client-held state). Rejected: would require serializing internal graph state to the client and trusting it unchanged on the next call — more surface area than a server-side session id, and risks leaking internal state shape to the frontend.

**Known limitation to carry into tasks/implementation**: an in-memory checkpointer does not survive a process restart or a second replica. The existing backend already scales to zero and runs as a single revision without session affinity documented, so a claim session could be lost if the container restarts mid-conversation. Accepted for v1 (consistent with "session state is not persisted" in the spec); worth a note in `README_LANGGRAPH.md` once implemented, not a blocker for this plan.

## Decision: One new endpoint, `POST /api/claims/turn`, instead of reusing `/api/ask`

**Rationale**: `/api/ask` is a single-pass question-answer call with its own request/response shape (`AskRequest` → answer + followups + chunks). The claims flow needs an optional `claim_session_id` in and a `status` (`needs_clarification` / `verdict` / `escalate`) out, which does not fit the existing contract without overloading it. A separate endpoint keeps both simple and avoids changing a contract the frontend's existing single-turn UI already depends on.

**Alternatives considered**: Adding optional fields to `AskRequest`/the `/api/ask` response to carry clarification/verdict state. Rejected: would make the existing simple Q&A response shape conditional on a mode flag, complicating the frontend code that has nothing to do with claims.

## Decision: Reuse `retrieval/retrieval.py`'s `get_retriever()` unchanged for policy clause lookup

**Rationale**: FR-003 explicitly calls for retrieving "the policy clauses relevant to the extracted claim details" using the existing retrieval stage (same index, same embedding model). No new retrieval code is needed; the claims graph's retrieval node simply calls `get_retriever().invoke(...)` with a query built from the extracted claim details, the same way `chain_llm.py`'s `retrieve_chunks()` does for a raw question.

**Alternatives considered**: A separate, claims-specific retriever/index. Rejected: no requirement calls for different documents or a different embedding model, and the spec's Assumptions say the agent uses "whichever policy document(s) are relevant" from the existing corpus.
