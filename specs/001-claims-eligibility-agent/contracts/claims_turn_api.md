# Contract: POST /api/claims/turn

One endpoint carries the whole conversation: the first call starts a claim session, later calls continue it by sending the same `session_id` back. Reuses the same `X-API-Key` header auth as the existing `/api/ask` (FR-011).

## Request

```json
{
  "session_id": "string or null — null/omitted on the first call",
  "message": "string, 1 to 1000 characters — the incident description, or the answer to the agent's last clarifying question"
}
```

## Response — needs more information

```json
{
  "session_id": "string — echo this back on the next call",
  "status": "needs_clarification",
  "question": "string — one targeted question"
}
```

## Response — one or more incidents concluded

```json
{
  "session_id": "string",
  "status": "concluded",
  "verdicts": [
    {
      "incident_id": "string",
      "result": "likely_covered | likely_not_covered | unclear",
      "citations": [
        { "source": "string", "page": "string", "excerpt": "string" }
      ],
      "escalate": false,
      "advisory_notice": "string — fixed wording, see data-model.md"
    }
  ]
}
```

`verdicts` has one entry per distinct incident detected in the session (FR-013); each entry's `citations` is non-empty unless `escalate` is true.

## Error responses

| Status | When |
|---|---|
| 401 | Missing or wrong `X-API-Key` (same `require_api_key` dependency as `/api/ask`). |
| 422 | `message` fails validation (empty or over 1000 characters), or `session_id` does not match any session the server still holds (e.g. the process restarted — see `research.md`'s known limitation). |
| 502 | An upstream failure answering the turn (same pattern as `/api/ask`'s catch-all). |
| 429 | Visitor or total daily rate limit reached (same limiter as `/api/ask`). |

## Notes

- A contradiction caught under FR-014 is delivered as an ordinary `needs_clarification` response; the `question` text names the conflicting details and asks the user to confirm or correct one. It is not a separate status.
- This contract intentionally mirrors `/api/ask`'s existing conventions (same header, same 401/422/429/502 shape) rather than inventing new ones.
