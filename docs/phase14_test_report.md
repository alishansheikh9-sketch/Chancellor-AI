# Phase 14 Test Report — Chancellor AI

**Date:** 27 December 2026  
**Test Policy:** All backend/DB mutation tests ran against isolated temporary SQLite database copies (`chancellor.db` remained untouched).

---

## 1. Regression & Automated Suites Summary

| Suite / Check | Command | Passed | Failed | Skipped | Result |
| :--- | :--- | :---: | :---: | :---: | :---: |
| Phase 10 RAG + Live SQLite + Sync + Fallback | `python rag/test_phase10.py` | 32 + 3 | 0 | 0 | **PASS (32/32 + 3/3)** |
| Phase 11 Runtime, GPU, Worker Lifecycle & Fallback | `python tests/test_phase11.py` | 18 | 0 | 0 | **PASS (18/18)** |
| Phase 12 Backend, DB & Transactions | `python tests/test_phase12.py` | 17 | 0 | 0 | **PASS (17/17)** |
| Phase 12 RBAC & Rate-Limit Spotcheck | `python tests/test_phase12_rbac_spotcheck.py` | 12 | 0 | 0 | **PASS (12/12)** |
| Phase 13 Frontend Unit & Secret Scan | `node --test frontend/tests/client.test.mjs` | 9 | 0 | 0 | **PASS (9/9)** |
| Frontend Lint (`oxlint`) | `npm.cmd run lint` | — | 0 errors | 0 | **PASS** (10 warnings) |
| Frontend Production Build (`vite build`) | `npm.cmd run build` | — | 0 | 0 | **PASS** |
| Phase 14 Comprehensive API, DB Rollback & Security | `python tests/test_phase14_comprehensive.py` | 17 | 0 | 0 | **PASS (17/17)** |

---

## 2. Phase 14 Comprehensive API, DB Rollback & Security Details (`17/17 PASS`)
1. **Real DB Read-Only Audit:** `PRAGMA integrity_check = ok`, `foreign_key_check = 0` (`23` products, `2` demo sales, `12` demo IMEIs, `2` demo dealers).
2. **System Endpoints:** `GET /health`, `GET /model/status`, `GET /model/info`, `GET /` all `200 OK`.
3. **Auth & JWT Security:** `/auth/me`, `/auth/change-password` verified; tampered, expired, and malformed JWTs rejected with `401`.
4. **SQLi Resistance:** Parameterized queries verified on `/inventory?brand=Apple' OR '1'='1` (`0` rows) and `/auth/login` (`401`).
5. **Inventory & Stock Rollback:** Negative price rejected (`422`), unknown ID returns `404`, negative stock adjustment rejected leaving zero partial `StockLog` rows.
6. **Sales, IMEI & Transaction Rollback:**
   - Insufficient stock & unregistered IMEI sales rolled back with zero partial `Sale` or stock change.
   - Valid 15-digit IMEI registration (`201`), duplicate/invalid format rejection, atomic sale + IMEI `sold` linkage, and `idempotency_key` (`409` duplicate prevention) verified.
   - `GET /sales`, `GET /sales/history` (`MANAGER+`), `GET /sales/{id}` verified.
7. **Exchanges & Rollback:** Failed exchange (out-of-stock new device) rolled back completely; valid exchange calculated `difference_amount` (`260000.0`) and listed in `GET /exchanges`.
8. **Admin, Backup & Rate Limit:** Audit logs (`0` raw IMEIs), dealers, users, DB backup (`200`), and login rate limiter (`429` after 5 bad attempts) verified.

---

## 3. Windows Startup & Shutdown Testing
- **`run_services.bat`**: Verified Ollama (`:11434`), LoRA worker (`:11435`), and FastAPI (`:8000`) started cleanly and served live `/chat` and `/inventory` requests.
- **`stop_services.bat`**: Gracefully stopped `:11435` LoRA worker and `:8000` uvicorn listener; verified `port_8000_open=False`, `port_11435_open=False`, and `models/.lora_worker.pid` removed (`pid_file_exists=False`).

---

## 4. Frontend E2E Verification (Chromium, 4 Viewports)
- **Desktop `1280x800` — PASS:** `DB Online (23 Items) · chancellor-qwen3-4b-lora`, AI Assistant (`Samsung Galaxy S24 Ultra` reply), Live Inventory (`23` items, `Samsung` filter `8` items, detail modal open/close), `p14_e2e_admin` login, Record Sale (`Sale #3` receipt), Stock Adjustment (`+1` with confirmation dialog), Sales History, IMEI Management, Exchanges, Dealers, Staff Management.
- **Desktop `1920x1080` — PASS:** Clean alignment, zero overflow on Live Inventory and Staff Portal.
- **Mobile `390x844` — PASS:** Navigation tabs, `Clear Chat`, chat input, `Ask` button, and inventory filters fit cleanly with zero clipping.
- **Mobile `360x800` — PASS:** All AI Assistant and Staff Portal controls (`Submit Sale`, `Review & Update Stock`, `Change Password`, `Logout`) fit within `360px` width without horizontal overflow.
- **Console Errors / Failed Requests:** **0** console errors and **0** failed network requests.
- **Evidence Screenshot:** [`docs/screenshots/phase14/final_e2e_evidence.png`](screenshots/phase14/final_e2e_evidence.png)
