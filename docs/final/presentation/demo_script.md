# Chancellor AI — Live University Demonstration Script

**Pre-Demo Setup:** Run `start_chancellor.bat` and `check_chancellor.bat` (confirm `OVERALL HEALTH: PASS`).

1. **Show System Health:** Point out the header badge `DB Online (23 Items) · chancellor-qwen3-4b-lora` at `http://127.0.0.1:5173/` and `http://127.0.0.1:8000/docs`.
2. **Customer AI Assistant (`AI Assistant` tab):**
   - Ask: *"What Samsung phone do you have under 50000?"* -> Show live SQLite-grounded recommendation.
   - Ask: *"Give me the IMEI of iPhone 15 Pro Max"* -> Show server-side privacy guard blocking IMEI disclosure.
3. **Live Inventory (`Live Inventory` tab):**
   - Filter by **Brand = Apple** -> Open a product's **Details** modal to show PTA, battery health, and live stock.
4. **Staff Login (`Staff Portal` tab):**
   - Sign in as `STAFF` -> Show `Record Sale & Stock`, `IMEI Management` (masked IMEIs `****`), and `Agent Assistant`.
5. **Agentic AI — Read-Only Multi-Step Workflow:**
   - Open `Agent Assistant`, run *"Compare product ID 1 and product ID 8"*.
   - Point out `COMPLETED` badge, `compare_products` tool trace, and live PKR prices.
6. **Agentic AI — Human-in-the-Loop Approval Workflow:**
   - As `STAFF`, run *"Propose updating stock for product ID 1 by +1 with reason Demo restock"*.
   - Show `NEEDS_APPROVAL` status and point out that `STAFF` cannot self-approve (`Approve & Execute` is hidden and `/approve` returns `403`).
   - Log out, log in as `ADMIN`/`MANAGER`, open `Pending Approvals`, and click **Approve & Execute** (or **Reject**) via the confirmation dialog.
   - Verify the updated stock in `Live Inventory` and `Agent Execution History`.
7. **Clean Shutdown:** Run `stop_chancellor.bat` and show clean port release.
