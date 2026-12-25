"""
agents/graph.py
LangGraph StateGraph for Chancellor AI Agent.

Flow:
  user input
      │
      ▼
  [agent_node]  ← Qwen3-4B via Ollama decides: answer or call tool
      │
      ├── tool_call?  ──► [tool_node]  ──► back to [agent_node]
      │
      └── final answer ──► END

State: list of LangChain messages (HumanMessage, AIMessage, ToolMessage)
"""

import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from typing import Annotated
from typing_extensions import TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from agents.tools import ALL_TOOLS

# ── System prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are Chancellor AI, an intelligent business assistant for Chancellor Electronics, located in Saddar Mobile Market, Karachi.

You have access to real-time tools to query the shop's product database. Use them to give accurate answers.

Guidelines:
- Always use tools to get current prices and stock — never guess.
- State prices in Pakistani Rupees (Rs. format with commas).
- For mobile phones mention: condition, PTA status, battery health, warranty.
- If a product is out of stock, say so clearly and offer alternatives.
- If a query is outside your domain (not about electronics), politely decline.
- Do not use asterisks or markdown formatting. Write plain clean sentences.
- Respond concisely. Bilingual Urdu/English is acceptable."""


# ── Agent State ───────────────────────────────────────────────────────────────
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


# ── Build Graph ───────────────────────────────────────────────────────────────
def build_graph():
    """Construct and compile the LangGraph agent."""

    # LLM with tool binding
    llm = ChatOllama(model="qwen3:4b", temperature=0.1)
    llm_with_tools = llm.bind_tools(ALL_TOOLS)

    # Agent node: LLM decides what to do
    def agent_node(state: AgentState):
        messages = state["messages"]
        # Prepend system prompt if first turn
        if not any(isinstance(m, SystemMessage) for m in messages):
            messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    # Route: tool call or final answer?
    def should_continue(state: AgentState):
        last = state["messages"][-1]
        if hasattr(last, "tool_calls") and last.tool_calls:
            return "tools"
        return END

    # Tool execution node
    tool_node = ToolNode(ALL_TOOLS)

    # Build graph
    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)

    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")   # after tool → back to agent

    return graph.compile()


# Singleton compiled graph
chancellor_agent = build_graph()
