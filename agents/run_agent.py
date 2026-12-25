"""
agents/run_agent.py
Interactive CLI for Chancellor AI Agent (Phase 6 — LangGraph).

Usage:
    python agents/run_agent.py

The agent uses tools (DB search, RAG, stock check) to answer
customer queries with real-time data, not static prompts.
"""

import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import re
from langchain_core.messages import HumanMessage

BOLD  = "\033[1m"
RESET = "\033[0m"


def clean(text: str) -> str:
    """Strip markup tags, think blocks, asterisks."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"\[/?[a-zA-Z][^\]]*\]", "", text)
    text = re.sub(r"\*\*(.*?)\*\*", rf"{BOLD}\1{RESET}", text)
    text = text.replace("*", "")
    return text.strip()


def run():
    print("=" * 65)
    print("Chancellor AI — Agentic Mode (Phase 6 | LangGraph + Qwen3)")
    print("Real-time tools: DB Search, RAG, Stock Check")
    print("Type 'exit' to quit.")
    print("=" * 65 + "\n")

    # Lazy import — Ollama must be running
    from agents.graph import chancellor_agent

    while True:
        try:
            question = input("Customer: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nChancellor AI: Goodbye! Thank you for visiting Chancellor Electronics.")
            break

        if not question:
            continue
        if question.lower() in ["exit", "quit", "bye"]:
            print("\nChancellor AI: Goodbye! Thank you for visiting Chancellor Electronics.")
            break

        try:
            result = chancellor_agent.invoke(
                {"messages": [HumanMessage(content=question)]}
            )
            # Last message is the agent's final answer
            final = result["messages"][-1]
            answer = clean(final.content if hasattr(final, "content") else str(final))

            print(f"\n{BOLD}Chancellor AI:{RESET}")
            print(answer)
            print()

        except Exception as e:
            print(f"\n[Error] {e}")
            print("Make sure Ollama is running: Start-Process 'ollama' -ArgumentList 'serve'\n")


if __name__ == "__main__":
    run()
