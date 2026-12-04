from typing import Annotated

from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel

class QuoteInput(BaseModel):
    vehicle_make: str
    vehicle_model: str
    quote_amount: float


class QuoteOutput(BaseModel):
    quote_amount: float
    decision: str | None = None
    premium: float | None = None
    # add_messages appends each node's message to the list instead of overwriting it, so this is a running history.
    messages: Annotated[list, add_messages] = []


class QuoteState(BaseModel):
    vehicle_make: str
    vehicle_model: str
    quote_amount: float
    referral_required: bool | None = None
    decision: str | None = None
    premium: float | None = None
    messages: Annotated[list, add_messages] = []

def create_quote(state: QuoteState) -> dict:
    # pricing logic for the given make/model; for now, use the quote_amount the caller passed in
    quote_amount = state.quote_amount
    return {
        "quote_amount": quote_amount,
        "messages": [{"role": "assistant", "content": f"Priced the quote at {quote_amount}."}],
    }


def check_underwriting_rules(state: QuoteState) -> dict:
    # LLM/RAG step: decide whether a referral is needed,
    # using underwriting rules as context
    referral_required = state.quote_amount > 800
    return {
        "referral_required": referral_required,
        "messages": [{"role": "assistant", "content": f"Referral required: {referral_required}."}],
    }


def auto_approve(state: QuoteState) -> dict:
    return {"decision": "auto-approved", "messages": [{"role": "assistant", "content": "Auto-approved."}]}


def calculate_premium(state: QuoteState) -> dict:
    # premium calc placeholder, same spirit as create_quote: a stand-in until real pricing rules exist
    premium = state.quote_amount * 0.1
    return {
        "premium": premium,
        "messages": [{"role": "assistant", "content": f"Calculated premium: {premium}."}],
    }


def refer_to_underwriter(state: QuoteState) -> dict:
    return {
        "decision": "referred to underwriter",
        "messages": [{"role": "assistant", "content": "Referred to underwriter."}],
    }


def route_decision(state: QuoteState) -> str:
    return "refer" if state.referral_required else "approve"

builder = StateGraph(QuoteState, input_schema=QuoteInput, output_schema=QuoteOutput)
builder.add_node("create_quote", create_quote)
builder.add_node("check_underwriting_rules", check_underwriting_rules)
builder.add_node("auto_approve", auto_approve)
builder.add_node("calculate_premium", calculate_premium)
builder.add_node("refer_to_underwriter", refer_to_underwriter)

builder.add_edge(START, "create_quote")
builder.add_edge("create_quote", "check_underwriting_rules")
builder.add_conditional_edges("check_underwriting_rules", route_decision, {
    "approve": "auto_approve",
    "refer": "refer_to_underwriter"
})
# calculate_premium only runs after auto_approve, so a referred quote never gets a premium
builder.add_edge("auto_approve", "calculate_premium")
builder.add_edge("calculate_premium", END)
builder.add_edge("refer_to_underwriter", END)

graph = builder.compile()

if __name__ == "__main__":
    # Visualize
    from pathlib import Path

    graph_png_path = Path(__file__).parent / "referral_agent_graph.png"
    graph_png_path.write_bytes(graph.get_graph().draw_mermaid_png())

    initial_input = QuoteInput(vehicle_make="BMW", vehicle_model="X5", quote_amount=900.00)
    result = graph.invoke(initial_input)
    print(result)
    print("\nMessage history:")
    for message in result["messages"]:
        print("-", message.content)