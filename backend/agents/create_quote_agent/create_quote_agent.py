import os

from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from agents.referral_agent.referral_agent import graph as quote_referral_graph
from retrieval.chain_llm import build_llm

# A separate, message-based entry point for binding into the RAG application later.
# Takes a free-text request instead of a structured QuoteState, and calls the quote/underwriting
# graph from referral_agent.py as a tool.


@tool
def get_quote_decision(vehicle_make: str, vehicle_model: str, quote_amount: float) -> str:
    """Price a vehicle quote and decide whether it is auto-approved or needs referral to an underwriter."""
    result = quote_referral_graph.invoke(
        {
            "vehicle_make": vehicle_make,
            "vehicle_model": vehicle_model,
            "quote_amount": quote_amount,
            "referral_required": None,
            "decision": None,
            "messages": [],
        }
    )
    return f"Quote for {vehicle_make} {vehicle_model} at {result['quote_amount']}: {result['decision']}"


create_quote_llm = build_llm(os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4.1-mini")).bind_tools(
    [get_quote_decision]
)


def create_quote_agent_node(state: MessagesState) -> dict:
    return {"messages": [create_quote_llm.invoke(state["messages"])]}


create_quote_agent_builder = StateGraph(MessagesState)
create_quote_agent_builder.add_node("create_quote_agent_node", create_quote_agent_node)
create_quote_agent_builder.add_node("tools", ToolNode([get_quote_decision]))


create_quote_agent_builder.add_edge(START, "create_quote_agent_node")
# tools_condition routes to "tools" when the LLM asked for a tool call, otherwise straight to END;
# looping "tools" back to the LLM node lets it turn the tool's result into a final natural-language answer.
create_quote_agent_builder.add_conditional_edges("create_quote_agent_node", tools_condition)
create_quote_agent_builder.add_edge("tools", "create_quote_agent_node")
# Checkpointer keeps each thread_id's message history, so repeat calls with the same thread_id remember earlier turns.
create_quote_agent = create_quote_agent_builder.compile(checkpointer=MemorySaver())

if __name__ == "__main__":
    config = {"configurable": {"thread_id": "demo-1"}}
    result = create_quote_agent.invoke({"messages": [{"role": "user", "content": "Quote a BMW X5 at 900"}]}, config)
    print(result["messages"][-1].content)
