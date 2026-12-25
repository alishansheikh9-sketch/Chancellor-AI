"""
finetuning/prepare_dataset.py
Audits, cleans, grounds, and splits finetuning/dataset.jsonl into:
  - finetuning/dataset_original_backup.jsonl (untouched backup)
  - finetuning/train.jsonl (training split)
  - finetuning/val.jsonl   (validation split, held out from training)

Key rule: Never train the model to memorize changing prices or stock counts
from thin air. Any example mentioning prices/stock/battery/PTA includes the
retrieved [Product Record] context block in the user prompt, matching chat_rag.py.
"""

import csv
import json
import os
import random
import shutil

BASE_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))

RAW_PATH = os.path.join(BASE_DIR, "dataset.jsonl")
BACKUP_PATH = os.path.join(BASE_DIR, "dataset_original_backup.jsonl")
TRAIN_PATH = os.path.join(BASE_DIR, "train.jsonl")
VAL_PATH = os.path.join(BASE_DIR, "val.jsonl")
CSV_PATH = os.path.join(ROOT_DIR, "dataset", "products.csv")

SYSTEM_PROMPT = (
    "You are Chancellor AI, the customer service assistant for Chancellor Electronics, "
    "a mobile and electronics shop located in Saddar Mobile Market, Karachi. "
    "Answer concisely, politely, and accurately in English or Urdu/Roman Urdu using ONLY "
    "the provided shop product information. State prices in PKR (Rs. format). "
    "Do not use asterisks or markdown formatting. Never guess or invent prices, stock, or IMEI details."
)


def load_products_context():
    with open(CSV_PATH, "r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    records = {}
    for r in rows:
        pid = int(r["product_id"])
        lines = [
            f"Product: {r['brand']} {r['model']}",
            f"Brand: {r['brand']}",
            f"Model: {r['model']}",
            f"Category: {r['category']}",
            f"Variant / Storage: {r['variant']}",
            f"Color: {r['color']}",
            f"Condition: {r['condition']}",
        ]
        if r["battery_health"] != "N/A":
            lines.append(f"Battery Health: {r['battery_health']}")
        if r["pta_status"] != "N/A":
            lines.append(f"PTA Approval Status: {r['pta_status']}")
        lines.extend([
            f"Warranty: {r['warranty']}",
            f"Box & Accessories: {r['box_accessories']}",
            f"Price: Rs. {int(r['price']):,} PKR",
            f"Stock Available: {r['stock']} units",
            f"Notes: {r['notes']}",
        ])
        records[pid] = {
            "row": r,
            "text": f"[Product Record {pid}]\n" + "\n".join(lines),
        }
    return records


def match_relevant_records(question: str, answer: str, records: dict) -> list[str]:
    """Attach matching product records whenever the example references shop products/prices/stock."""
    q_low = (question + " " + answer).lower()
    matched = []
    keywords_map = [
        (1, ["15 pro max"]),
        (2, ["iphone 15 (", "iphone 15 ka", "iphone 15 (128gb)"]),
        (3, ["14 pro"]),
        (4, ["non-pta iphone 13", "iphone 13 non-pta", "115,000"]),
        (5, ["jv iphone 13", "iphone 13 jv", "88,000"]),
        (6, ["iphone 11"]),
        (7, ["15 plus"]),
        (8, ["s24 ultra"]),
        (9, ["s23 ultra"]),
        (10, ["a55"]),
        (11, ["a15"]),
        (12, ["s22"]),
        (13, ["pixel 8 pro"]),
        (14, ["pixel 7"]),
        (15, ["note 13", "xiaomi"]),
        (16, ["airpods pro"]),
        (17, ["redmi buds"]),
        (18, ["buds 2 pro"]),
        (19, ["watch 6"]),
        (20, ["watch series 9", "apple watch"]),
        (21, ["25w"]),
        (22, ["20w"]),
        (23, ["anker", "power bank"]),
    ]
    for pid, kws in keywords_map:
        if any(kw in q_low for kw in kws):
            matched.append(records[pid]["text"])
    return matched[:4]


def main():
    # 1. Backup original dataset if not already backed up
    if not os.path.exists(BACKUP_PATH):
        shutil.copy2(RAW_PATH, BACKUP_PATH)
        print(f"[Backup] Original dataset preserved at {BACKUP_PATH}")

    records = load_products_context()

    with open(BACKUP_PATH, "r", encoding="utf-8") as f:
        raw_lines = [l.strip() for l in f if l.strip()]

    print(f"[Audit] Raw examples count: {len(raw_lines)}")

    seen_users = set()
    cleaned = []
    skipped_dups = 0
    skipped_malformed = 0
    grounded_count = 0

    for idx, line in enumerate(raw_lines, 1):
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            skipped_malformed += 1
            continue

        msgs = obj.get("messages", [])
        if len(msgs) != 3 or [m.get("role") for m in msgs] != ["system", "user", "assistant"]:
            skipped_malformed += 1
            continue

        user_q = msgs[1]["content"].strip()
        assistant_a = msgs[2]["content"].strip()

        if not user_q or not assistant_a:
            skipped_malformed += 1
            continue

        # Fix minor formatting/typos
        assistant_a = assistant_a.replace("IPhone 11", "iPhone 11").replace("1,20,000", "120,000")
        assistant_a = assistant_a.replace("*", "")

        norm_q = user_q.lower()
        if norm_q in seen_users:
            skipped_dups += 1
            continue
        seen_users.add(norm_q)

        # Ground any product/price/stock answer with Shop Product Information context
        matched_ctx = match_relevant_records(user_q, assistant_a, records)
        if matched_ctx:
            context_str = "\n\n".join(matched_ctx)
            formatted_user = f"Shop Product Information:\n{context_str}\n\nCustomer Question: {user_q}"
            grounded_count += 1
        else:
            formatted_user = f"Customer Question: {user_q}"

        cleaned.append({
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": formatted_user},
                {"role": "assistant", "content": assistant_a},
            ]
        })

    # Add 2 clean greeting / identity / Urdu-English no-context examples to round out coverage
    extra_examples = [
        {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "Customer Question: Assalam-o-Alaikum, aap kaun hain?"},
                {"role": "assistant", "content": "Wa-Alaikum-Assalam! Main Chancellor AI hoon, Chancellor Electronics (Saddar Mobile Market, Karachi) ka customer service assistant. Aap mobile phones, earbuds, smartwatches, prices, PTA status ya battery health ke baare mein pooch sakte hain."},
            ]
        },
        {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "Customer Question: Hello, who are you and what does your shop sell?"},
                {"role": "assistant", "content": "Hello! I am Chancellor AI, the assistant for Chancellor Electronics in Saddar Mobile Market, Karachi. We sell new and used mobile phones (Apple, Samsung, Google Pixel, Xiaomi), earbuds, smartwatches, chargers, and power banks."},
            ]
        },
    ]
    for ex in extra_examples:
        q_low = ex["messages"][1]["content"].lower()
        if q_low not in seen_users:
            seen_users.add(q_low)
            cleaned.append(ex)

    # Deterministic 85/15 train/val split
    random.seed(42)
    shuffled = cleaned[:]
    random.shuffle(shuffled)
    val_size = 10
    val_data = shuffled[:val_size]
    train_data = shuffled[val_size:]

    with open(TRAIN_PATH, "w", encoding="utf-8") as f:
        for item in train_data:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    with open(VAL_PATH, "w", encoding="utf-8") as f:
        for item in val_data:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    print(f"[Audit] Malformed skipped: {skipped_malformed}")
    print(f"[Audit] Duplicates skipped: {skipped_dups}")
    print(f"[Audit] Grounded with live CSV context: {grounded_count}")
    print(f"[Audit] Total cleaned examples: {len(cleaned)}")
    print(f"[Split] Train: {len(train_data)} -> {TRAIN_PATH}")
    print(f"[Split] Val  : {len(val_data)} -> {VAL_PATH}")


if __name__ == "__main__":
    main()
