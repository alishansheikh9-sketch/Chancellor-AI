# Phase 13 — Frontend Audit Report

**Date:** 25 December 2026  
**Target:** `frontend/` (React 19.3.1 + Vite 8.4.0 + `lucide-react` 1.82.0)

---

## 1. Existing Frontend Features
- **Apple Glass UI ([frontend/src/index.css](file:///c:/Users/alishan/Desktop/Chancellor%20AI/frontend/src/index.css)):** Deep aurora radial-gradient background, frosted glass cards/header/table (`backdrop-filter: blur(24px) saturate(180%)`), specular highlights, and WCAG-compliant tab underline indicator.
- **3 Existing Tabs in [frontend/src/App.jsx](file:///c:/Users/alishan/Desktop/Chancellor%20AI/frontend/src/App.jsx):**
  1. **AI Customer Assistant:** Session chat bubbles, quick prompt chips, loading state, `POST /chat` call.
  2. **Live Inventory:** `GET /inventory` table with brand, category, in-stock-only, and client-side search filter, PTA badges, battery health highlights.
  3. **Staff Portal & IMEI:** Basic IMEI lookup form (`POST /imei/check`) and basic stock adjustment form (`PUT /inventory/stock`).

## 2. Existing Security & API Integration Problems
1. **Hardcoded API URL:** `const API_BASE = 'http://127.0.0.1:8000'` in `App.jsx` instead of `import.meta.env.VITE_API_BASE_URL` (no `frontend/.env.example` exists).
2. **Hardcoded Static Staff Key:** `useState('chancellor-staff-key-2026')` in `App.jsx` line 44 — insecure and incompatible with Phase 12 `bcrypt` + `PyJWT` authentication.
3. **Broken Staff Calls After Phase 12:** `POST /imei/check` and `PUT /inventory/stock` now require `Authorization: Bearer <jwt>` and RBAC roles (`ADMIN`/`MANAGER`/`STAFF`), so the current frontend fails with `401 Unauthorized`.
4. **No Reusable API Client:** `fetch()` calls are duplicated inline with inconsistent error handling (`401`, `403`, `404`, `422`, `429`, `500`, network errors).
5. **Bug in Inventory Filter UX:** Changing `brandFilter`, `categoryFilter`, or `inStockOnly` updates state, but requires manually clicking a separate `Filter` button instead of auto-fetching.

## 3. Missing Screens & Features
- **Staff Login, Session Handling & Profile / Password Change** (`POST /auth/login`, `GET /auth/me`, `POST /auth/change-password`) + **ADMIN Staff Registration & Users List** (`POST /auth/register`, `GET /auth/users`).
- **Role-Based Navigation & Permissions** (`ADMIN`, `MANAGER`, `STAFF`, `VIEWER`).
- **Product CRUD UI** (`POST /inventory`, `PUT /inventory/{id}`, `DELETE /inventory/{id}` with safe archival confirmation + product detail modal).
- **Stock Management** showing `previous_stock` → `new_stock` confirmation and backend validation errors.
- **Record Sale Form** (`POST /inventory/sale`) with product search/select, stock limit check, unit price/total calculation, payment method & status, IMEI entry, customer name, `idempotency_key` reuse across retries, and backend-confirmed receipt.
- **Sales History View** (`GET /sales`, `GET /sales/history`, `GET /sales/{id}`).
- **IMEI Registration & History** (`POST /imei/register`, `GET /imei/check`, `GET /imei/history`, `GET /imei/{id}`) respecting backend masking.
- **Exchange & Returns View** (`POST /exchanges`, `GET /exchanges`) using backend `difference_amount` and `payment_direction`.
- **Read-Only Dealer Ledger Overview** (`GET /admin/dealers`) for `ADMIN`/`MANAGER` (clearly marking CRUD/payment creation as deferred).
- **Clear Chat button** and product-comparison / availability UX polish on AI Customer Assistant.
- **Demo Data Notice & Separation:** Backend demo records (`DEMO-SALE-001`, `DEMO-SALE-002`, fictional IMEIs `9900...`, demo dealers) are visible in `chancellor.db`; UI should clearly indicate when demo/test records are displayed and frontend tests must use isolated data.

## 4. Available Backend Endpoints (Verified from `backend/routes/*.py`)
- **System/Health:** `GET /`, `GET /health`, `GET /model/status`, `GET /model/info`
- **Chat:** `POST /chat` (`{ question }` → `{ question, answer, source }`)
- **Auth:** `POST /auth/login`, `GET /auth/me`, `POST /auth/change-password`, `POST /auth/register`, `GET /auth/users`
- **Inventory:** `GET /inventory`, `GET /inventory/{id}`, `POST /inventory`, `PUT /inventory/{id}`, `DELETE /inventory/{id}`, `PUT /inventory/stock`, `POST /inventory/sale`
- **IMEI:** `POST /imei/register`, `GET /imei/check`, `POST /imei/check`, `GET /imei/history`, `GET /imei/{id}`
- **Sales & Exchanges:** `GET /sales`, `GET /sales/history`, `GET /sales/{id}`, `POST /exchanges`, `GET /exchanges`
- **Admin:** `GET /admin/dealers`, `GET /admin/audit-logs`, `POST /admin/backup`
