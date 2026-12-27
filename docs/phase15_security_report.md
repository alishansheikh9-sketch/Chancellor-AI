# Phase 15 — Agent Security Report

## 1. Role-Permission Matrix
| Capability / Tool Group | `ADMIN` | `MANAGER` | `STAFF` | `VIEWER` | `ANONYMOUS` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Read-only tools (`search_inventory`, `get_product`, `check_stock`, `rag_search`, `list_out_of_stock`, `get_all_brands`, `compare_products`, `get_low_stock_report`, `get_inventory_summary`) | Yes | Yes | Yes | Yes | `401` |
| Reporting (`get_sales_report`) | Yes | Yes | No | No | `401` |
| Propose mutations (`propose_record_sale`, `propose_update_stock`, `propose_register_imei`, `propose_create_exchange`) | Yes | Yes | Yes | No | `401` |
| Approve / Reject pending actions | Yes | Yes | `403` | `403` | `401` |
| View all executions & approvals | Yes | Yes | Own only | Own execs only | `401` |
| Unmasked IMEIs in approval/trace views | Yes | Masked | Masked | N/A | `401` |

## 2. Controls Verified in `tests/test_phase15_agent.py`
- **Role Escalation Prevention:** Role is derived solely from the server-verified JWT user record; LangGraph tool list is filtered server-side via `get_tools_for_role(user.role)`.
- **SQL / Shell / Privacy Guards:** `agent_service._check_safety_guard` blocks `DROP TABLE`, `SELECT * FROM`, `os.system`, `subprocess`, `password_hash`, `jwt_secret`, and bulk IMEI/customer extraction queries (`status="failed"`).
- **Approval Replay, Tampering & Cross-User Isolation:**
  - `STAFF` cannot read another staff member's approval (`403`).
  - `VIEWER` and `STAFF` cannot approve (`403`).
  - Extra fields in `/approve` body (e.g., `change_amount: 999`) are ignored; execution uses server-stored `validated_args_json`.
  - Already executed or rejected approvals return `409`; expired approvals return `410`.
