import os
from typing import cast

from langchain_core.messages import (
    BaseMessageChunk,
    HumanMessage,
    RemoveMessage,
    SystemMessage,
)
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from agents.referral_agent.referral_agent import QuoteInput
from agents.referral_agent.referral_agent import graph as quote_referral_graph
from retrieval.chain_llm import build_llm

# A separate, message-based entry point for binding into the RAG application later.
# Takes a free-text request instead of a structured QuoteState, and calls the quote/underwriting
# graph from referral_agent.py as a tool.

class State(MessagesState):
    summary: str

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
def calculate_premium(quote_amount: float) -> str:
    """Calculate the insurance premium based on the quote amount."""
    # For demonstration purposes, let's say the premium is 10% of the quote amount.
    monthly_premium = quote_amount * 0.10
    premium_message: str = (
        f"Monthly premium: ${monthly_premium:.2f}, "
        f"If you wish to have a Quarterly premium, it will be ${monthly_premium * 3:.2f}, "
        f"and for a Half-yearly premium, it will be ${monthly_premium * 6:.2f}."
    )
    return premium_message

# once the running history passes this many messages, summarize it instead of letting it grow forever
MESSAGES_BEFORE_SUMMARY = 6


def llm_node(state: State) -> dict:
    quote_llm = build_llm(
        os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4.1-mini")
    ).bind_tools([referral_decision, calculate_premium])
    summary = state.get("summary", "")
    if summary:
        system_message = SystemMessage(
            content=(
                f"Summary of the conversation so far, for background context only: {summary}\n\n"
                "Use it to stay consistent with what's already been discussed, but respond "
                "directly to the user's latest message below - do not restate or repeat the summary."
            )
        )
        messages = [system_message] + state["messages"]
    else:
        messages = state["messages"]
    return {"messages": [quote_llm.invoke(messages)]}


def summarize_conversation(state: State) -> dict:
    summary = state.get("summary", "")
    if summary:
        summary_message = (
            f"This is summary of the conversation to date: {summary}\n\n"
            "Extend the summary by taking into account the new messages above:"
        )
    else:
        summary_message = "Create a summary of the conversation above:"
    summarize_llm = build_llm(os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4.1-mini"))
    messages = state["messages"] + [HumanMessage(content=summary_message)]
    response = summarize_llm.invoke(messages)
    # keep messages from the last human turn onward (for immediate context); the rest is now captured
    # in the summary. Trimming at a fixed count instead of this boundary can cut a tool-call/tool-result
    # pair in half, leaving an orphaned ToolMessage that Azure/OpenAI's API then rejects with a 400.
    keep_from = 0
    for index in range(len(state["messages"]) - 1, -1, -1):
        if isinstance(state["messages"][index], HumanMessage):
            keep_from = index
            break
    delete_messages = [
        RemoveMessage(id=m.id)
        for m in state["messages"][:keep_from]
        if m.id is not None
    ]
    return {"summary": response.content, "messages": delete_messages}


def should_continue(state: State) -> str:
    last_message = state["messages"][-1]
    if getattr(last_message, "tool_calls", None):
        return "tools"
    if len(state["messages"]) > MESSAGES_BEFORE_SUMMARY:
        return "summarize_conversation"
    return END



quote_graph = StateGraph(State)
quote_graph.add_node("llm_node", llm_node)
quote_graph.add_node("tools", ToolNode([referral_decision, calculate_premium]))
quote_graph.add_node("summarize_conversation", summarize_conversation)


quote_graph.add_edge(START, "llm_node")
quote_graph.add_conditional_edges(
    "llm_node",
    should_continue,
    {"tools": "tools", "summarize_conversation": "summarize_conversation", END: END},
)
quote_graph.add_edge("tools", "llm_node")
# looping back to the LLM node for a final answer, the ReAct pattern),
# a long history to "summarize_conversation", and a plain final answer straight to END.
quote_graph.add_edge("summarize_conversation", END)

quote_agent = quote_graph.compile(
    checkpointer=MemorySaver(), interrupt_before=["tools"]
)

if __name__ == "__main__":
    from pathlib import Path

    # Create Mermaid diagram
    graph_png_path = Path(__file__).parent / "quote_agent_graph.png"
    graph_png_path.write_bytes(quote_agent.get_graph().draw_mermaid_png())

    config: RunnableConfig = {"configurable": {"thread_id": "demo-1"}}

    # Streaming the output of the quote_agent
    for mode, chunk in quote_agent.stream(
        {"messages": [HumanMessage(content="Quote a BMW X5 at 900")], "summary": ""},
        config,
        stream_mode=["updates", "messages"],
    ):
        if mode == "messages":
            token, metadata = cast(tuple[BaseMessageChunk, dict], chunk)
            if token.content:
                print(token.content, end="", flush=True)  # typing effect
        elif mode == "updates":
            print(f"\nStep done: {list(cast(dict, chunk).keys())}")

    # interrupt_before=["tools"] stopped the graph above
    # confirm we're stopped, and see what's next
    state = quote_agent.get_state(config)
    print(f"\nPaused before: {state.next}")

    user_approval = input("Do you want to call the tool? yes or no? ")

    if user_approval.lower() == "yes" or user_approval.lower() == "y":
        # continue the graph execution from the paused checkpoint
        for event in quote_agent.stream(None, config, stream_mode="values"):
            event["messages"][-1].pretty_print()
    else:
        print("Operation cancelled by user.")
