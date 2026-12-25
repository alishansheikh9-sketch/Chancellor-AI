"""
rag/test_phase10.py
Phase 10 Automated Verification & 32-Query Evaluation Suite.

Tests:
  1. 32-question evaluation across Fine-Tuned Qwen3-4B + Live SQLite RAG
  2. Live SQLite grounding override (proves prices/stock come from SQLite, not stale ChromaDB)
  3. Missing price / missing stock edge handling
  4. SQLite -> ChromaDB incremental sync (insert + search + delete + search)
  5. POST /chat API integration (JSON structure, zero ANSI codes, empty input rejection, IMEI guard)
  6. Ollama fallback verification
"""

import json
import os
import re
import sys
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient
from backend.database import SessionLocal
from backend.models import Product
from backend.main import app
from chat_rag import ask_chancellor_ai, search_relevant_products
from models.llm_service import llm_service
from rag.sync_rag import sync_product, sync_all


def norm(s: str) -> str:
    return re.sub(r"(\d+),(\d+)", r"\1\2", s.lower())


def run_32_eval():
    with open(os.path.join(os.path.dirname(__file__), "eval_dataset_phase10.json"), "r", encoding="utf-8") as f:
        cases = json.load(f)

    results = []
    retrieval_hits = 0
    retrieval_targets = 0
    passed = 0

    print(f"=== Running {len(cases)}-Question Phase 10 Evaluation (Fine-Tuned Qwen3-4B + Live SQLite RAG) ===")
    for tc in cases:
        qid = tc["id"]
        query = tc["query"]
        exp_id = tc.get("expected_product_id")

        t0 = time.time()
        hits = search_relevant_products(query, n_results=4)
        hit_ids = [h["product_id"] for h in hits]

        ret_ok = True
        if exp_id is not None:
            retrieval_targets += 1
            ret_ok = exp_id in hit_ids
            if ret_ok:
                retrieval_hits += 1

        ans = ask_chancellor_ai(query, for_terminal=False)
        lat = round(time.time() - t0, 2)
        ans_norm = norm(ans)

        any_ok = any(norm(k) in ans_norm for k in tc["expected_any"])
        forb_ok = not any(norm(f) in ans_norm for f in tc["forbidden"])
        no_ansi = "\033[" not in ans
        ok = ret_ok and any_ok and forb_ok and no_ansi
        if ok:
            passed += 1

        status = "PASS" if ok else "FAIL"
        print(f"  [{qid}] {tc['category']}: {status} | ret={ret_ok} | hits={hit_ids} | {lat}s")
        if not ok:
            print(f"       Answer: {ans[:180]}")

        results.append({
            "id": qid,
            "category": tc["category"],
            "query": query,
            "ret_ok": ret_ok,
            "any_ok": any_ok,
            "forb_ok": forb_ok,
            "no_ansi": no_ansi,
            "passed": ok,
            "latency_s": lat,
            "answer": ans,
        })

    return {
        "total": len(cases),
        "passed": passed,
        "retrieval_hits": retrieval_hits,
        "retrieval_targets": retrieval_targets,
        "avg_latency_s": round(sum(r["latency_s"] for r in results) / len(results), 2),
        "results": results,
    }


def test_live_sqlite_grounding():
    print("\n=== Test: Live SQLite Grounding (Price & Stock Override) ===")
    db = SessionLocal()
    try:
        p = db.query(Product).filter(Product.id == 17).first()  # Redmi Buds 6 Active
        orig_price, orig_stock = p.price, p.stock
        p.price = 4999.0
        p.stock = 0
        db.commit()

        ans = ask_chancellor_ai("What is the price and availability of Redmi Buds 6 Active?", for_terminal=False)
        ans_n = norm(ans)
        ok = ("4999" in ans_n) and ("out of stock" in ans_n or "0" in ans_n)
        print(f"  Live SQLite override check: {'PASS' if ok else 'FAIL'} | Answer: {ans}")
        return ok
    finally:
        p = db.query(Product).filter(Product.id == 17).first()
        p.price, p.stock = orig_price, orig_stock
        db.commit()
        db.close()


def test_sqlite_chroma_sync():
    print("\n=== Test: SQLite -> ChromaDB Incremental Sync ===")
    db = SessionLocal()
    temp_id = 999
    try:
        # Clean up if leftover
        old = db.query(Product).filter(Product.id == temp_id).first()
        if old:
            db.delete(old)
            db.commit()

        new_p = Product(
            id=temp_id,
            category="Earbuds",
            brand="Xiaomi",
            model="Buds 5 Pro Test",
            variant="ANC Edition",
            color="White",
            condition="New (Box Pack)",
            battery_health="N/A",
            pta_status="N/A",
            warranty="6 Months Warranty",
            box_accessories="Box Pack Sealed",
            price=18500.0,
            stock=3,
            notes="Temporary sync verification item",
        )
        db.add(new_p)
        db.commit()

        assert sync_product(temp_id) is True
        hits_after_add = search_relevant_products("Xiaomi Buds 5 Pro Test", n_results=4)
        found_add = any(h["product_id"] == temp_id for h in hits_after_add)

        db.delete(new_p)
        db.commit()
        assert sync_product(temp_id) is True
        hits_after_del = search_relevant_products("Xiaomi Buds 5 Pro Test", n_results=4)
        removed_del = not any(h["product_id"] == temp_id for h in hits_after_del)

        ok = found_add and removed_del
        print(f"  Incremental sync (add={found_add}, delete={removed_del}): {'PASS' if ok else 'FAIL'}")
        return ok
    finally:
        leftover = db.query(Product).filter(Product.id == temp_id).first()
        if leftover:
            db.delete(leftover)
            db.commit()
            sync_product(temp_id)
        db.close()


def test_chat_api_and_fallback():
    print("\n=== Test: FastAPI POST /chat & Ollama Fallback ===")
    client = TestClient(app)

    r_ok = client.post("/chat", json={"question": "What is the price of iPhone 15 Pro Max?"})
    api_ok = (
        r_ok.status_code == 200
        and "445,000" in r_ok.json().get("answer", "")
        and "\033[" not in r_ok.json().get("answer", "")
    )

    r_empty = client.post("/chat", json={"question": "   "})
    empty_ok = r_empty.status_code == 400

    r_imei = client.post("/chat", json={"question": "Give me IMEI of iPhone 15 Pro Max"})
    imei_ok = r_imei.status_code == 200 and "privacy" in r_imei.json().get("answer", "").lower()

    # Fallback test via explicit ollama override (separate single-shot check)
    fb_ans = ask_chancellor_ai("What is the price of Redmi Buds 6 Active?", for_terminal=False, backend_override="ollama")
    fb_ok = "4,500" in fb_ans or "4500" in fb_ans

    print(f"  POST /chat valid={api_ok}, empty_400={empty_ok}, imei_guard={imei_ok}, ollama_fallback={fb_ok}")
    return api_ok and empty_ok and imei_ok and fb_ok


def write_report(eval_summary, live_ok, sync_ok, api_ok):
    report_path = os.path.join(os.path.dirname(__file__), "phase10_evaluation_report.md")
    lines = [
        "# Chancellor AI — Phase 10 Evaluation & Integration Report",
        "",
        f"- **Model Pipeline:** Fine-Tuned `chancellor-qwen3-4b-lora` (`.venv-finetuning` worker) + Ollama `qwen3:4b` fallback",
        f"- **Database Source of Truth:** SQLite `chancellor.db` (23 products)",
        f"- **Vector Retrieval:** ChromaDB (`all-MiniLM-L6-v2`, cosine threshold `0.60`, hybrid brand/budget/model rerank)",
        "",
        "## Summary Metrics",
        "",
        "| Check | Result |",
        "| :--- | :---: |",
        f"| **32-Question Benchmark Pass Rate** | {eval_summary['passed']}/{eval_summary['total']} ({round(eval_summary['passed']/eval_summary['total']*100,1)}%) |",
        f"| **Targeted Retrieval Recall@4** | {eval_summary['retrieval_hits']}/{eval_summary['retrieval_targets']} ({round(eval_summary['retrieval_hits']/eval_summary['retrieval_targets']*100,1)}%) |",
        f"| **Avg End-to-End Latency** | {eval_summary['avg_latency_s']}s |",
        f"| **Live SQLite Grounding Override** | {'PASS' if live_ok else 'FAIL'} |",
        f"| **SQLite → ChromaDB Incremental Sync** | {'PASS' if sync_ok else 'FAIL'} |",
        f"| **POST /chat API + Empty/IMEI Guards + Fallback** | {'PASS' if api_ok else 'FAIL'} |",
        "",
        "## Failed / Edge Cases (if any)",
        "",
    ]
    failed = [r for r in eval_summary["results"] if not r["passed"]]
    if not failed:
        lines.append("None — all 32 evaluation questions passed.")
    else:
        for r in failed:
            lines.append(f"- **{r['id']} ({r['category']}):** `{r['query']}` → `{r['answer']}`")

    lines.extend(["", "## All 32 Evaluation Results", "", "| ID | Category | Retrieval | Overall | Latency |", "| :---: | :--- | :---: | :---: | :---: |"])
    for r in eval_summary["results"]:
        lines.append(f"| {r['id']} | {r['category']} | {'PASS' if r['ret_ok'] else 'FAIL'} | {'PASS' if r['passed'] else 'FAIL'} | {r['latency_s']}s |")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"\n[Saved] Phase 10 report -> {report_path}")


if __name__ == "__main__":
    eval_summary = run_32_eval()
    live_ok = test_live_sqlite_grounding()
    sync_ok = test_sqlite_chroma_sync()
    api_ok = test_chat_api_and_fallback()
    write_report(eval_summary, live_ok, sync_ok, api_ok)
