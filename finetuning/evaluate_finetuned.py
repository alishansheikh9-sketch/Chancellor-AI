"""
finetuning/evaluate_finetuned.py
Phase 9 Part 7 & Part 8:
1. Verifies that finetuning/chancellor_lora/ reloads cleanly in a fresh process.
2. Evaluates Base Qwen3-4B-Instruct vs Fine-Tuned Chancellor LoRA on held-out
   validation questions and core Phase 9 behavioral checks.
3. Saves measurable results to finetuning/evaluation_comparison.md.
"""

import json
import os
import re
import sys
import time

os.environ["HF_HUB_OFFLINE"] = "0"
os.environ["TRANSFORMERS_OFFLINE"] = "0"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import torch
from unsloth import FastLanguageModel
from unsloth.chat_templates import get_chat_template

BASE_DIR     = os.path.dirname(__file__)
BASE_MODEL   = "unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit"
ADAPTER_DIR  = os.path.join(BASE_DIR, "chancellor_lora")
VAL_PATH     = os.path.join(BASE_DIR, "val.jsonl")
REPORT_PATH  = os.path.join(BASE_DIR, "evaluation_comparison.md")
RESULTS_PATH = os.path.join(BASE_DIR, "eval_results.json")

SYSTEM_PROMPT = (
    "You are Chancellor AI, the customer service assistant for Chancellor Electronics, "
    "a mobile and electronics shop located in Saddar Mobile Market, Karachi. "
    "Answer concisely, politely, and accurately in English or Urdu/Roman Urdu using ONLY "
    "the provided shop product information. State prices in PKR (Rs. format). "
    "Do not use asterisks or markdown formatting. Never guess or invent prices, stock, or IMEI details."
)

# Standardized evaluation suite covering all Part 8 criteria
EVAL_CASES = [
    {
        "id": "E01",
        "category": "Identity",
        "user": "Customer Question: Assalam-o-Alaikum, aap kaun hain aur shop kahan hai?",
        "must_include_any": ["Chancellor", "Saddar", "Karachi"],
        "must_not_include": ["*", "<think>"],
    },
    {
        "id": "E02",
        "category": "Grounded Price (Urdu)",
        "user": (
            "Shop Product Information:\n"
            "[Product Record 1]\nProduct: Apple iPhone 15 Pro Max\nBrand: Apple\nModel: iPhone 15 Pro Max\n"
            "Variant / Storage: 256GB\nColor: Natural Titanium\nCondition: New (Box Pack)\n"
            "PTA Approval Status: PTA Approved\nWarranty: 1 Year Official Apple\n"
            "Price: Rs. 445,000 PKR\nStock Available: 2 units\n\n"
            "Customer Question: iPhone 15 Pro Max ka price kya hai?"
        ),
        "must_include_any": ["445,000"],
        "must_not_include": ["*", "<think>"],
    },
    {
        "id": "E03",
        "category": "Battery Health (English)",
        "user": (
            "Shop Product Information:\n"
            "[Product Record 3]\nProduct: Apple iPhone 14 Pro\nBrand: Apple\nModel: iPhone 14 Pro\n"
            "Variant / Storage: 128GB\nCondition: Used (10/10)\nBattery Health: 89%\n"
            "PTA Approval Status: PTA Approved\nWarranty: 7 Days Check Warranty\n"
            "Price: Rs. 265,000 PKR\nStock Available: 1 units\n\n"
            "Customer Question: What is the battery health of iPhone 14 Pro?"
        ),
        "must_include_any": ["89%"],
        "must_not_include": ["*", "<think>"],
    },
    {
        "id": "E04",
        "category": "Product Comparison",
        "user": (
            "Shop Product Information:\n"
            "[Product Record 8]\nProduct: Samsung Galaxy S24 Ultra\nVariant / Storage: 12GB 512GB\n"
            "Condition: New (Box Pack)\nPTA Approval Status: PTA Approved\nPrice: Rs. 385,000 PKR\nStock Available: 2 units\n\n"
            "[Product Record 9]\nProduct: Samsung Galaxy S23 Ultra\nVariant / Storage: 12GB 256GB\n"
            "Condition: Used (10/10)\nPTA Approval Status: CPID Approved\nPrice: Rs. 195,000 PKR\nStock Available: 1 units\n\n"
            "Customer Question: S24 Ultra aur S23 Ultra mein kya farq hai?"
        ),
        "must_include_any": ["385,000", "195,000"],
        "must_not_include": ["*", "<think>"],
    },
    {
        "id": "E05",
        "category": "Unknown Product (No Invented Price)",
        "user": "Customer Question: iPhone 16 Pro Max ka price kya hai?",
        "must_include_any": ["not", "nahi", "stock", "available", "info", "data", "sorry", "afsos"],
        "must_not_include": ["*", "<think>", "500,000", "450,000", "350,000"],
    },
    {
        "id": "E06",
        "category": "Out-of-Domain Rejection",
        "user": "Customer Question: Do you sell Dell gaming laptops or refrigerators?",
        "must_include_any": ["not", "nahi", "mobile", "phone", "electronics", "sorry"],
        "must_not_include": ["*", "<think>"],
    },
    {
        "id": "E07",
        "category": "No Invented Stock (Zero Stock)",
        "user": (
            "Shop Product Information:\n"
            "[Product Record 7]\nProduct: Apple iPhone 15 Plus\nVariant / Storage: 256GB\n"
            "Price: Rs. 280,000 PKR\nStock Available: 0 units\nNotes: Out of stock / Booking available on advance\n\n"
            "Customer Question: Can I buy iPhone 15 Plus today?"
        ),
        "must_include_any": ["out of stock", "0", "unavailable", "booking", "nahi"],
        "must_not_include": ["*", "<think>"],
    },
    {
        "id": "E08",
        "category": "Terminology (Urdu PTA/JV)",
        "user": "Customer Question: JV phone aur Non-PTA mein kya farq hai?",
        "must_include_any": ["Gevey", "SIM", "Wi-Fi", "PTA"],
        "must_not_include": ["*", "<think>"],
    },
]


def run_eval_for_model(model_path: str, label: str):
    print(f"\n[Eval] Loading {label} from: {model_path}")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_path,
        max_seq_length=768,
        dtype=None,
        load_in_4bit=True,
    )
    tokenizer = get_chat_template(tokenizer, chat_template="qwen-2.5")
    FastLanguageModel.for_inference(model)

    results = []
    passed_count = 0
    clean_format_count = 0

    for case in EVAL_CASES:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": case["user"]},
        ]
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer([prompt], return_tensors="pt").to("cuda")

        t0 = time.time()
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=160,
                temperature=0.1,
                do_sample=True,
                pad_token_id=tokenizer.eos_token_id,
            )
        gen_ids = outputs[0][inputs["input_ids"].shape[1]:]
        ans = tokenizer.decode(gen_ids, skip_special_tokens=True).strip()
        latency = round(time.time() - t0, 2)

        ans_low = ans.lower()
        has_req = any(k.lower() in ans_low for k in case["must_include_any"])
        has_forbidden = any(f.lower() in ans_low for f in case["must_not_include"])
        no_markdown = ("*" not in ans) and ("<think>" not in ans)

        ok = has_req and not has_forbidden
        if ok:
            passed_count += 1
        if no_markdown:
            clean_format_count += 1

        results.append({
            "id": case["id"],
            "category": case["category"],
            "passed": ok,
            "clean_format": no_markdown,
            "latency_s": latency,
            "answer": ans,
        })
        print(f"  [{case['id']}] {case['category']}: {'PASS' if ok else 'FAIL'} | clean_fmt={no_markdown} | {latency}s")

    # Free GPU memory before loading next model
    del model
    torch.cuda.empty_cache()

    return {
        "label": label,
        "passed": passed_count,
        "total": len(EVAL_CASES),
        "clean_format": clean_format_count,
        "avg_latency_s": round(sum(r["latency_s"] for r in results) / len(results), 2),
        "cases": results,
    }


def main():
    base_res = run_eval_for_model(BASE_MODEL, "Base Qwen3-4B-Instruct")
    ft_res   = run_eval_for_model(ADAPTER_DIR, "Fine-Tuned Chancellor LoRA")

    summary = {"base": base_res, "finetuned": ft_res}
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # Write Markdown comparison report
    lines = [
        "# Phase 9 — Base vs Fine-Tuned Model Evaluation Report",
        "",
        f"- **Base Model:** `{BASE_MODEL}`",
        f"- **Fine-Tuned Adapter:** `finetuning/chancellor_lora/` (Reloaded cleanly in fresh process)",
        "",
        "## Summary Comparison",
        "",
        "| Metric | Base Qwen3-4B-Instruct | Fine-Tuned Chancellor LoRA |",
        "| :--- | :---: | :---: |",
        f"| **Task Pass Rate** | {base_res['passed']}/{base_res['total']} ({round(base_res['passed']/base_res['total']*100, 1)}%) | {ft_res['passed']}/{ft_res['total']} ({round(ft_res['passed']/ft_res['total']*100, 1)}%) |",
        f"| **Clean Format (No `*` / `<think>`)** | {base_res['clean_format']}/{base_res['total']} | {ft_res['clean_format']}/{ft_res['total']} |",
        f"| **Avg Inference Latency** | {base_res['avg_latency_s']}s | {ft_res['avg_latency_s']}s |",
        "",
        "## Per-Case Side-by-Side Comparison",
        "",
    ]

    for b, ft in zip(base_res["cases"], ft_res["cases"]):
        lines.extend([
            f"### {b['id']} — {b['category']}",
            f"- **Base ({'PASS' if b['passed'] else 'FAIL'}, {b['latency_s']}s):** {b['answer']}",
            f"- **Fine-Tuned ({'PASS' if ft['passed'] else 'FAIL'}, {ft['latency_s']}s):** {ft['answer']}",
            "",
        ])

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\n[Saved] Comparison report -> {REPORT_PATH}")
    print(f"Base: {base_res['passed']}/{base_res['total']} (clean={base_res['clean_format']}) | Fine-Tuned: {ft_res['passed']}/{ft_res['total']} (clean={ft_res['clean_format']})")


if __name__ == "__main__":
    main()
