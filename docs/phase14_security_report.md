# Phase 14 Security Report — Chancellor AI

**Date:** 27 December 2026  
**Scope:** Authentication, Authorization (RBAC), Input Validation, Data Privacy, Prompt Injection & Secrets Audit.

---

## 1. Authentication & Session Handling
- **Password Hashing:** `bcrypt` via `backend/security.py`; verified via `/auth/login` and `/auth/change-password`.
- **JWT Verification:** `HS256` signed tokens with `JWT_SECRET_KEY` and `exp` claims. Tampered signatures, expired tokens, and non-Bearer headers are rejected with `401 Unauthorized`.
- **Rate Limiting:** `/auth/login` enforces per-user/IP sliding-window rate limiting (`429 Too Many Requests` verified in `test_phase12_rbac_spotcheck.py` and `test_phase14_comprehensive.py`).
- **Frontend `sessionStorage` JWT Assessment:**
  - `frontend/src/api/client.js` stores the JWT in `window.sessionStorage` (cleared automatically on tab/browser close) rather than `localStorage`.
  - **Residual Risk:** Same-origin JavaScript can read `sessionStorage` if an XSS vulnerability were introduced. React's automatic JSX escaping mitigates stored/reflected XSS in rendered messages, and switching to `HttpOnly` `SameSite=Strict` cookies is recommended if moving to public multi-user production hosting.

---

## 2. Role-Based Access Control (RBAC)
Verified server-side across all 4 roles (`ADMIN`, `MANAGER`, `STAFF`, `VIEWER`) plus `ANONYMOUS` (`12/12 PASS` in `test_phase12_rbac_spotcheck.py`):
- `ADMIN`: Full access including `/auth/register`, `/auth/users`, `/admin/audit-logs`, `/admin/backup`, and full unmasked IMEIs.
- `MANAGER`: Product CRUD, stock, sales, exchanges, `/sales/history`, `/admin/dealers`, and **masked** IMEIs (`9900*******9001`).
- `STAFF`: Stock adjustments, sales, exchanges, `/sales`, `/sales/{id}`, IMEI register/check; `403` on Product CRUD, `/imei/history`, `/sales/history`, `/admin/*`.
- `VIEWER` & `ANONYMOUS`: Read-only public `/inventory` and `/chat`; `403`/`401` on all mutations and private endpoints.

---

## 3. Data Privacy, SQLi, Prompt Injection & Secrets
- **IMEI & Customer Privacy:**
  - Public `POST /chat` blocks IMEI, customer, and staff-info extraction requests server-side (`P10-27`, `P10-28` PASS) and resists prompt injection (`P10-29` PASS).
  - `IMEIRegistry` records never enter `dataset/products.csv` or `chroma_db/`.
  - `audit_logs` never store raw 15-digit IMEI numbers (verified in `test_phase12.py` and `test_phase14_comprehensive.py`).
- **SQL Injection & Validation:** All SQLAlchemy queries are parameterized; Pydantic v2 rejects negative prices/quantities, invalid IMEI formats, and invalid payment methods with `422`.
- **Secrets Hygiene:** `.env`, `chancellor.db`, `chroma_db/`, `backups/`, and `finetuning/chancellor_lora/` are gitignored; `frontend/tests/client.test.mjs` verifies zero hardcoded `chancellor-staff-key-2026` in `frontend/src/` and `frontend/dist/`.
- **Error Handling:** API errors return clean JSON `{ "detail": ... }` without stack traces or filesystem paths.
