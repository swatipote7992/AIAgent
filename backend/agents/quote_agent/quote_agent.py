import os

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from agents.referral_agent.referral_agent import QuoteInput, graph as quote_referral_graph
from retrieval.chain_llm import build_llm

# A separate, message-based entry point for binding into the RAG application later.
# Takes a free-text request instead of a structured QuoteState, and calls the quote/underwriting
# graph from referral_agent.py as a tool.


@tool
def referral_decision(
    vehicle_make: str, vehicle_model: str, quote_amount: float
) -> str:
    """Price a vehicle quote and decide whether it is auto-approved or needs referral to an underwriter."""
    result = quote_referral_graph.invoke(
        QuoteInput(vehicle_make=vehicle_make, vehicle_model=vehicle_model, quote_amount=quote_amount)
    )
    return f"Quote for {vehicle_make} {vehicle_model} at {result['quote_amount']}: {result['decision']}"

@tool
def calculate_premium(quote_amount: float) -> float:
    """Calculate the insurance premium based on the quote amount."""
    # For demonstration purposes, let's say the premium is 10% of the quote amount.
    monthly_premium = quote_amount * 0.10
    return f"Monthly premium: ${monthly_premium:.2f}, If you wish to have a Quaterly premium, it will be ${monthly_premium * 3:.2f}, and for a Half-yearly premium, it will be ${monthly_premium * 6:.2f}."

def llm_node(state: MessagesState) -> dict:
    quote_llm = build_llm(
        os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4.1-mini")
    ).bind_tools([referral_decision, calculate_premium])
    return {"messages": [quote_llm.invoke(state["messages"])]}


quote_builder = StateGraph(MessagesState)
quote_builder.add_node("llm_node", llm_node)
quote_builder.add_node("tools", ToolNode([referral_decision, calculate_premium]))


quote_builder.add_edge(START, "llm_node")
quote_builder.add_conditional_edges("llm_node", tools_condition)
quote_builder.add_edge("tools", "llm_node")
# the tools_condition routes to "tools" when the LLM asked for a tool call, otherwise straight to END;
# looping "tools" back to the LLM node, makes it a ReAct agent.

quote_agent = quote_builder.compile(checkpointer=MemorySaver())

if __name__ == "__main__":
    config: RunnableConfig = {"configurable": {"thread_id": "demo-1"}}
    result = quote_agent.invoke(
        {"messages": [HumanMessage(content="Quote a BMW X5 at 900")]}, config
    )
    for m in result["messages"]:
        print(f"{m.role}: {m.content}")
