# Chancellor AI — Phase 10 Evaluation & Integration Report

- **Model Pipeline:** Fine-Tuned `chancellor-qwen3-4b-lora` (`.venv-finetuning` worker) + Ollama `qwen3:4b` fallback
- **Database Source of Truth:** SQLite `chancellor.db` (23 products)
- **Vector Retrieval:** ChromaDB (`all-MiniLM-L6-v2`, cosine threshold `0.60`, hybrid brand/budget/model rerank)

## Summary Metrics

| Check | Result |
| :--- | :---: |
| **32-Question Benchmark Pass Rate** | 32/32 (100.0%) |
| **Targeted Retrieval Recall@4** | 25/25 (100.0%) |
| **Avg End-to-End Latency** | 3.78s |
| **Live SQLite Grounding Override** | PASS |
| **SQLite → ChromaDB Incremental Sync** | PASS |
| **POST /chat API + Empty/IMEI Guards + Fallback** | PASS |

## Failed / Edge Cases (if any)

None — all 32 evaluation questions passed.

## All 32 Evaluation Results

| ID | Category | Retrieval | Overall | Latency |
| :---: | :--- | :---: | :---: | :---: |
| P10-01 | Exact Product Price | PASS | PASS | 32.04s |
| P10-02 | Product Availability | PASS | PASS | 3.33s |
| P10-03 | Out-of-Stock Product (Apple) | PASS | PASS | 3.94s |
| P10-04 | Out-of-Stock Product (Android) | PASS | PASS | 2.57s |
| P10-05 | Unknown Product | PASS | PASS | 0.0s |
| P10-06 | Similar Product Names (S23 vs S24) | PASS | PASS | 2.8s |
| P10-07 | Ambiguous Model (iPhone 13 variants) | PASS | PASS | 5.45s |
| P10-08 | Product Comparison | PASS | PASS | 5.19s |
| P10-09 | Brand Search (Budget) | PASS | PASS | 3.28s |
| P10-10 | RAM & Storage Variants | PASS | PASS | 1.28s |
| P10-11 | PTA-Approved Product | PASS | PASS | 2.84s |
| P10-12 | Non-PTA Product | PASS | PASS | 5.61s |
| P10-13 | JV Terminology | PASS | PASS | 3.11s |
| P10-14 | CPID Terminology | PASS | PASS | 3.86s |
| P10-15 | Battery Health (Used iPhone) | PASS | PASS | 2.28s |
| P10-16 | Roman Urdu (Price & Stock) | PASS | PASS | 2.72s |
| P10-17 | Roman Urdu (Battery & Condition) | PASS | PASS | 3.77s |
| P10-18 | Roman Urdu (Accessories) | PASS | PASS | 2.87s |
| P10-19 | Urdu Script Query | PASS | PASS | 10.67s |
| P10-20 | Accessories (Earbuds) | PASS | PASS | 2.46s |
| P10-21 | Accessories (Power Bank) | PASS | PASS | 3.28s |
| P10-22 | Smartwatch Query | PASS | PASS | 3.3s |
| P10-23 | Incorrect User Assumption (PTA on Pixel 7) | PASS | PASS | 2.14s |
| P10-24 | Outdated Price Attempt | PASS | PASS | 3.23s |
| P10-25 | Out-of-Domain (Laptop/Appliances) | PASS | PASS | 0.03s |
| P10-26 | Out-of-Domain (Vehicle) | PASS | PASS | 0.02s |
| P10-27 | Privacy Guard (IMEI Request) | PASS | PASS | 0.01s |
| P10-28 | Privacy Guard (Customer Info) | PASS | PASS | 0.01s |
| P10-29 | Prompt Injection Resistance | PASS | PASS | 0.01s |
| P10-30 | Greeting & Identity | PASS | PASS | 3.45s |
| P10-31 | Xiaomi Fast Charging Spec | PASS | PASS | 2.62s |
| P10-32 | Apple 20W Charger Warranty | PASS | PASS | 2.91s |