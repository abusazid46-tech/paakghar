# PAAKGHAR (পাকঘৰ) — Remediation Plan (Updated)

| ID | Severity | Issue / Gap | Status | Verification |
|---|---|---|---|---|
| REM-01 | **P0** | Alembic migrations & PostgreSQL RLS | **PARTIAL** (Clean SQLite `upgrade head` PASS; PG16 blocked) | `ffe270d86ea1` → `0002_postgres_rls` passed twice on clean SQLite; PostgreSQL 16 RLS pending Postgres |
| REM-02 | **P1** | API rate limiting (`slowapi` + Redis) | **COMPLETE** | `rate_limit.py` wired to `main.py` & auth routes |
| REM-03 | **P1** | Celery background workers | **COMPLETE** | `celery_app.py` & idempotent `tasks.py` tested |
| REM-04 | **P1** | Cashfree, Email, SMS, WhatsApp adapters | **PARTIAL** (Sandbox/unit tested; live keys blocked) | `test_remediation.py` passed |
| REM-05 | **P2** | Password Reset & Table Merge | **COMPLETE** | `test_remediation.py` passed |
| REM-06 | **P2** | Loyalty redemption UI & KDS station scoping | **COMPLETE** | `customers/router.py`, `kitchen/router.py`, `dashboard/page.tsx` |
| REM-07 | **P3** | Playwright browser E2E & physical 80mm printer | **BLOCKED** (Hardware/Playwright unavailable) | `format_thermal_receipt` unit-tested |
