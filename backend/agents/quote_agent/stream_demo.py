import asyncio
import os

from langchain_core.messages import HumanMessage

# API-only stream_mode="messages": talks to a running `langgraph dev` server
# (start it first with `langgraph dev` from backend/) over the SDK client, instead of
# calling the compiled graph in-process like quote_agent.py's own demo.


def format_tool_calls(tool_calls: list) -> str:
    if not tool_calls:
        return "No tool calls"
    return "\n".join(
        f"Tool Call ID: {call['id']}, Function: {call['name']}, Arguments: {call['args']}"
        for call in tool_calls
    )


async def stream_via_sdk() -> None:
    from langgraph_sdk import get_client

    client = get_client(url=os.environ.get("LANGGRAPH_DEV_URL", "http://127.0.0.1:2028"))
    thread = await client.threads.create()
    async for event in client.runs.stream(
        thread["thread_id"],
        assistant_id="quote_agent",
        input={
            "messages": [HumanMessage(content="Quote a BMW X5 at 900")],
            "summary": "",
        },
        stream_mode="messages",
    ):
        if event.event == "metadata":
            print(f"Metadata: Run ID - {event.data['run_id']}")
            print("-" * 50)

        elif event.event == "messages/partial":
            for data_item in event.data:
                if data_item.get("type") == "human":
                    print(f"Human: {data_item['content']}")
                    continue

                tool_calls = data_item.get("tool_calls", [])
                invalid_tool_calls = data_item.get("invalid_tool_calls", [])
                content = data_item.get("content", "")
                response_metadata = data_item.get("response_metadata", {})

                if content:
                    print(f"AI: {content}")

                if tool_calls:
                    print("Tool Calls:")
                    print(format_tool_calls(tool_calls))

                if invalid_tool_calls:
                    print("Invalid Tool Calls:")
                    print(format_tool_calls(invalid_tool_calls))

                if response_metadata:
                    finish_reason = response_metadata.get("finish_reason", "N/A")
                    print(f"Response Metadata: Finish Reason - {finish_reason}")
            print("-" * 50)


if __name__ == "__main__":
    asyncio.run(stream_via_sdk())
