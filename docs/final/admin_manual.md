# Chancellor AI — Administrator Manual

## 1. Roles & Permissions Matrix
| Role | Inventory CRUD | Stock & Sales | IMEI Visibility | Sales History | Agent Approvals | Audit Logs & Backups | Staff Mgmt |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `ADMIN` | Yes | Yes | **Unmasked** | Full | Approve & Reject | Yes | Yes |
| `MANAGER` | Yes | Yes | Masked (`****`) | Full | Approve & Reject | No | No |
| `STAFF` | Read | Yes | Masked (`****`) | Own/List | Propose Only (`403` approve) | No | No |
| `VIEWER` | Read | No | None | No | Read-Only Tools | No | No |

## 2. Authentication & Security Best Practices
- Passwords are hashed with `bcrypt`; JWT tokens (`HS256`) expire after `JWT_EXPIRE_MINUTES` (default `480`).
- Login rate limiting (`LOGIN_RATE_LIMIT_MAX=10` per `60s`) protects against brute-force attacks (`429 Too Many Requests`).
- Change the default admin password immediately via **Change Password** (`POST /auth/change-password`) or `ADMIN_PASSWORD` env var.
- Create staff accounts exclusively via `Staff Management` (`POST /auth/register`, `ADMIN` only).

## 3. Database Management, Backups & Recovery
- **Production Initialization:** `python backend/init_production_db.py` (creates schema + 23 products + env-configured `ADMIN`, zero demo sales/IMEIs).
- **Automated Backup API (`ADMIN` only):** `POST /admin/backup` creates a timestamped SQLite `.backup()` snapshot under `backups/` and runs `PRAGMA integrity_check`.
- **Restore Procedure:**
  1. Stop services (`stop_chancellor.bat`).
  2. Copy the verified backup file from `backups/chancellor_backup_<timestamp>.db` to `chancellor.db`.
  3. Verify with `sqlite3 chancellor.db "PRAGMA integrity_check;"`.
  4. Restart services (`start_chancellor.bat`).

## 4. Model Health, Concurrency & Approval Governance
- Monitor runtime health via `GET /health`, `GET /model/status`, `GET /model/info`, and `check_chancellor.bat`.
- `LLM_MAX_CONCURRENT=1` in `.env` serializes GPU inference so the RTX 5060 8GB VRAM stays safe under concurrent requests.
- Pending agent approvals expire after `30` minutes (`410 Gone`), cannot be replayed (`409 Conflict`), and execute only server-validated arguments.
