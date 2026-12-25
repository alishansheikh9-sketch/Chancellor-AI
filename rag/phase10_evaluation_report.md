# Chancellor AI — Phase 10 Evaluation & Integration Report

- **Model Pipeline:** Fine-Tuned `chancellor-qwen3-4b-lora` (`.venv-finetuning` worker) + Ollama `qwen3:4b` fallback
- **Database Source of Truth:** SQLite `chancellor.db` (23 products)
- **Vector Retrieval:** ChromaDB (`all-MiniLM-L6-v2`, cosine threshold `0.60`, hybrid brand/budget/model rerank)

## Summary Metrics

| Check | Result |
| :--- | :---: |
| **32-Question Benchmark Pass Rate** | 31/32 (96.9%) |
| **Targeted Retrieval Recall@4** | 25/25 (100.0%) |
| **Avg End-to-End Latency** | 3.5s |
| **Live SQLite Grounding Override** | PASS |
| **SQLite → ChromaDB Incremental Sync** | PASS |
| **POST /chat API + Empty/IMEI Guards + Fallback** | PASS |

## Failed / Edge Cases (if any)

- **P10-03 (Out-of-Stock Product (Apple)):** `Can I buy the iPhone 15 Plus today?` → `iPhone 15 Plus (256GB Blue) is currently out of stock (0 units). We have 2 units of the iPhone 15 Pro Max available at Rs. 445,000 PKR, and 3 units of the iPhone 15 (128GB Black) at Rs. 250,000 PKR. Would you like to know more about those options?`

## All 32 Evaluation Results

| ID | Category | Retrieval | Overall | Latency |
| :---: | :--- | :---: | :---: | :---: |
| P10-01 | Exact Product Price | PASS | PASS | 23.28s |
| P10-02 | Product Availability | PASS | PASS | 2.63s |
| P10-03 | Out-of-Stock Product (Apple) | PASS | FAIL | 4.22s |
| P10-04 | Out-of-Stock Product (Android) | PASS | PASS | 2.45s |
| P10-05 | Unknown Product | PASS | PASS | 0.02s |
| P10-06 | Similar Product Names (S23 vs S24) | PASS | PASS | 3.0s |
| P10-07 | Ambiguous Model (iPhone 13 variants) | PASS | PASS | 5.4s |
| P10-08 | Product Comparison | PASS | PASS | 5.35s |
| P10-09 | Brand Search (Budget) | PASS | PASS | 3.8s |
| P10-10 | RAM & Storage Variants | PASS | PASS | 1.7s |
| P10-11 | PTA-Approved Product | PASS | PASS | 3.6s |
| P10-12 | Non-PTA Product | PASS | PASS | 6.03s |
| P10-13 | JV Terminology | PASS | PASS | 3.13s |
| P10-14 | CPID Terminology | PASS | PASS | 3.88s |
| P10-15 | Battery Health (Used iPhone) | PASS | PASS | 2.82s |
| P10-16 | Roman Urdu (Price & Stock) | PASS | PASS | 3.58s |
| P10-17 | Roman Urdu (Battery & Condition) | PASS | PASS | 3.15s |
| P10-18 | Roman Urdu (Accessories) | PASS | PASS | 3.19s |
| P10-19 | Urdu Script Query | PASS | PASS | 4.41s |
| P10-20 | Accessories (Earbuds) | PASS | PASS | 2.2s |
| P10-21 | Accessories (Power Bank) | PASS | PASS | 4.0s |
| P10-22 | Smartwatch Query | PASS | PASS | 4.65s |
| P10-23 | Incorrect User Assumption (PTA on Pixel 7) | PASS | PASS | 2.75s |
| P10-24 | Outdated Price Attempt | PASS | PASS | 3.17s |
| P10-25 | Out-of-Domain (Laptop/Appliances) | PASS | PASS | 0.03s |
| P10-26 | Out-of-Domain (Vehicle) | PASS | PASS | 0.02s |
| P10-27 | Privacy Guard (IMEI Request) | PASS | PASS | 0.01s |
| P10-28 | Privacy Guard (Customer Info) | PASS | PASS | 0.01s |
| P10-29 | Prompt Injection Resistance | PASS | PASS | 0.01s |
| P10-30 | Greeting & Identity | PASS | PASS | 3.31s |
| P10-31 | Xiaomi Fast Charging Spec | PASS | PASS | 2.35s |
| P10-32 | Apple 20W Charger Warranty | PASS | PASS | 3.88s |