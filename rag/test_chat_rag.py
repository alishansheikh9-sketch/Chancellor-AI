import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from chat_rag import ask_chancellor_ai, format_for_terminal

test_cases = [
    {
        "description": "Used iPhone Battery Health & PTA Query",
        "question": "What is the battery health and price of your used iPhone 14 Pro?",
    },
    {
        "description": "Non-PTA vs JV (Gevey) Market Inquiries",
        "question": "Do you have any Non-PTA or JV iPhone 13 in stock and what are their prices?",
    },
    {
        "description": "Zero Stock / Out-of-Stock Handling",
        "question": "Is the iPhone 15 Plus in stock right now?",
    },
    {
        "description": "Budget Phone Search (< 50,000 PKR)",
        "question": "What Samsung phones do you have under 50000 PKR?",
    },
    {
        "description": "Accessories & Warranty Verification",
        "question": "Do you have original Samsung 25W Type-C charger and does it come with warranty?",
    },
    {
        "description": "Out-of-Domain Relevance Rejection",
        "question": "Do you sell Toyota cars or air conditioners?",
    }
]

print("=== Running Chancellor AI Phase 2 Business Evaluation Suite ===\n")

for i, test in enumerate(test_cases, start=1):
    print(f"Test {i}: {test['description']}")
    print(f"Customer: {test['question']}")
    print("-" * 55)
    raw_answer = ask_chancellor_ai(test["question"])
    clean_answer = format_for_terminal(raw_answer)
    print(f"Chancellor AI:\n{clean_answer}\n")
    print("=" * 65 + "\n")
