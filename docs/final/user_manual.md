# Chancellor AI — User Manual

## 1. Customer AI Assistant (`AI Assistant` Tab)
- Open `http://127.0.0.1:5173/`.
- Ask natural-language questions in **English** or **Roman Urdu** (e.g., *"What is the price of iPhone 15?"*, *"Samsung phone under 50000"*, *"Used iPhone 14 Pro ki battery health kya hai?"*).
- Use quick prompt buttons or **Clear Chat** to reset the conversation.
- All prices and stock counts come live from SQLite (`chancellor.db`); out-of-stock or unlisted items are reported honestly.

## 2. Live Inventory (`Live Inventory` Tab)
- Browse all active products with live stock badges (`In Stock` / `Out of Stock`), PTA/JV/CPID badges, battery health, and PKR pricing.
- Filter by **Brand**, **Category**, **Search**, or **In Stock Only**.
- Click any product row's **Details** button to view full specifications (`GET /inventory/{id}`).

## 3. Staff Portal (`Staff Portal` Tab)
- Click **Staff Portal** and sign in with your staff username and password (`POST /auth/login`).
- **Record Sale & Stock (`ADMIN`, `MANAGER`, `STAFF`):**
  - Select product, enter quantity, unit price, optional IMEI, customer name, and payment method (`cash`, `card`, `bank_transfer`, `easypaisa`, `jazzcash`).
  - Sales use an `idempotency_key` to prevent duplicate submissions on network retries.
  - **Stock Adjustment** requires a reason and a confirmation dialog before applying.
- **Sales History:** View recorded sales (`ADMIN`/`MANAGER` see full revenue summary).
- **IMEI Management:** Register 15-digit IMEIs and look up device status (`available`, `sold`, `reserved`). Non-`ADMIN` roles see masked IMEIs (`9900*******9001`).
- **Exchanges & Returns:** Record trade-ins with automatic difference calculation (`new_sale_price - old_trade_value`).
- **Dealers (Read-Only, `ADMIN`/`MANAGER`):** Inspect Saddar wholesale dealer accounts.

## 4. Agentic AI Assistant (`Staff Portal -> Agent Assistant`)
- **Read-Only Tasks:** Ask multi-step questions (e.g., *"Compare product ID 1 and product ID 8"*, *"Show low stock report"*). Tool activity and execution latency appear below the response.
- **Sensitive Mutations (`STAFF`+):** Ask the agent to propose a sale, stock change, IMEI registration, or exchange. The agent creates a **Pending Approval** (`NEEDS_APPROVAL`) without mutating the database.
- **Human Approval (`ADMIN` / `MANAGER`):** Review pending requests in **Pending Approvals** and click **Approve & Execute** or **Reject** via the confirmation modal.
