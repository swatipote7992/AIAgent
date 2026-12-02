from typing import TypedDict, Optional
from langgraph.graph import END, START, StateGraph

class QuoteState(TypedDict):
    vehicle_make: str
    vehicle_model: str
    quote_amount: float
    referral_required: Optional[bool]
    decision: Optional[str]

def create_quote(state: QuoteState) -> dict:
    # pricing logic for the given make/model
    quote_amount = 850.00  # placeholder
    return {"quote_amount": quote_amount}


def check_underwriting_rules(state: QuoteState) -> dict:
    # LLM/RAG step: decide whether a referral is needed,
    # using underwriting rules as context
    referral_required = (
        state["vehicle_make"] in ("BMW",) and state["quote_amount"] > 800
    )
    return {"referral_required": referral_required}


def auto_approve(state: QuoteState) -> dict:
    return {"decision": "auto-approved"}


def refer_to_underwriter(state: QuoteState) -> dict:
    return {"decision": "referred to underwriter"}


def route_decision(state: QuoteState) -> str:
    return "refer" if state["referral_required"] else "approve"

builder = StateGraph(QuoteState)
builder.add_node("create_quote", create_quote)
builder.add_node("check_underwriting_rules", check_underwriting_rules)
builder.add_node("auto_approve", auto_approve)
builder.add_node("refer_to_underwriter", refer_to_underwriter)

builder.add_edge(START, "create_quote")
builder.add_edge("create_quote", "check_underwriting_rules")
builder.add_conditional_edges("check_underwriting_rules", route_decision, {
    "approve": "auto_approve",
    "refer": "refer_to_underwriter"
})
builder.add_edge("auto_approve", END)
builder.add_edge("refer_to_underwriter", END)

graph = builder.compile()
