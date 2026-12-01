# Data Model: Quote & Underwriting Referral Agent

This is the graph state (`QuoteState`), matching spec.md's Key Entities.

| Field | Type | Notes |
|---|---|---|
| `vehicle_make` | string | From the Quote Request (FR-001). Compared against underwriting rules case-insensitively (FR-006). |
| `vehicle_model` | string | From the Quote Request (FR-001). |
| `quote_amount` | float | Set by `create_quote` (FR-002); placeholder pricing per spec Assumptions. |
| `referral_required` | boolean or null | Set by `check_underwriting_rules` (FR-003); null until that node runs. Defaults to `true` when retrieval finds nothing relevant (FR-007), never silently `false`. |
| `referral_reason` | string or null | Set alongside `referral_required` when `true`; the underwriting consideration that triggered it (FR-005). Null when not referred. |
| `decision` | enum: `auto-approved`, `referred to underwriter`, or null | Set by `auto_approve` or `refer_to_underwriter` (FR-004); null until the routed node runs. |

## Flow

```
create_quote → check_underwriting_rules → route_decision → { auto_approve | refer_to_underwriter } → END
```

`route_decision` reads `referral_required` and returns `"approve"` or `"refer"`; the conditional edge maps those to the two terminal nodes, mirroring the pasted example's `route_decision`/`add_conditional_edges` pattern.
