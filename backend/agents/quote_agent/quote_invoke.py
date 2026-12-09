from typing import TypedDict

from langgraph.graph import END, START, StateGraph


# Minimal example of building a graph from plain nodes and edges, no LLM or tools involved.
class GreetingState(TypedDict):
    name: str
    greeting: str


def say_hello(state: GreetingState) -> dict:
    return {"greeting": f"Hello, {state['name']}!"}


def shout(state: GreetingState) -> dict:
    return {"greeting": state["greeting"].upper()}


graph = StateGraph(GreetingState)

graph.add_node("say_hello", say_hello)
graph.add_node("shout", shout)

graph.add_edge(START, "say_hello")
graph.add_edge("say_hello", "shout")
graph.add_edge("shout", END)
greeting_agent = graph.compile()


if __name__ == "__main__":
    print(greeting_agent.invoke(GreetingState(name="Claude", greeting=""))["greeting"])
