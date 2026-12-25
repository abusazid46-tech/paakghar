# PAAKGHAR (পাকঘৰ) — PostgreSQL 16 + Redis + Celery Infrastructure Verification

**Verification Date**: 2026-11-28  
**Host OS**: Windows (Python 3.11.9, Node.js v24.18.0, `winget v1.29.380`, WSL Default Version `2`)

---

## 1. Environment Inspection Results
| Dependency | Check Performed | Result |
|---|---|---|
| **Docker CLI** | `where.exe docker` | **Not Found** |
| **Docker Desktop** | `Test-Path "C:\Program Files\Docker\Docker\Docker Desktop.exe"` | **False** (Not installed) |
| **PostgreSQL 16** | `where.exe psql`, `Test-Path "C:\Program Files\PostgreSQL"` | **Not Found / False** |
| **Redis Server** | `where.exe redis-server` | **Not Found** |
| **WSL** | `wsl --status` | Default Version `2` |
| **Windows Package Manager** | `winget --version` | `v1.29.380` (Available) |

Per audit rules: *"If Docker is unavailable, provide exact Windows installation instructions and stop infrastructure-dependent tests."* Phases 2, 3, and 4 were stopped as **BLOCKED**.

---

## 2. Verification Status Matrix

| Component | Status | Evidence / Blocker |
|---|---|---|
| **SQLite Verified** | **PASS** | Clean `alembic upgrade head` (`ffe270d86ea1` → `0002_postgres_rls`, 60 tables), idempotent 2nd upgrade, and 5/5 `pytest` suites passed. |
| **PostgreSQL Migration Verified** | **BLOCKED** | Docker Desktop and PostgreSQL 16 (`psql`) are not installed on this machine. |
| **PostgreSQL RLS Verified** | **BLOCKED** | Cannot execute `0002_postgres_rls` (`ENABLE ROW LEVEL SECURITY` / `CREATE POLICY`) or `pg_policies` catalog queries without PostgreSQL 16. |
| **Redis Verified** | **BLOCKED** | Docker Desktop and `redis-server` are not installed on this machine. |
| **Celery Verified** | **BLOCKED** | Cannot start Celery worker/beat against a live Redis broker without Redis/Docker. |

---

## 3. Exact Windows Installation Instructions

### Option A: Docker Desktop (Recommended — runs PostgreSQL 16 + Redis + Backend + Celery + Frontend)
1. Install Docker Desktop via `winget` in an **Administrator PowerShell**:
   ```powershell
   winget install -e --id Docker.DockerDesktop
   ```
2. Restart Windows if prompted, then launch **Docker Desktop** and wait until the engine reports **Running**.
3. Verify Docker & Compose:
   ```powershell
   docker --version
   docker compose version
   ```
4. Start the isolated PAAKGHAR PostgreSQL 16 + Redis stack from `C:\Users\sonow\.gemini\antigravity\scratch\paakghar`:
   ```powershell
   docker compose up -d postgres redis
   ```

### Option B: Native Windows Installation (Without Docker)
1. **PostgreSQL 16**:
   ```powershell
   winget install -e --id PostgreSQL.PostgreSQL.16
   ```
   Add `C:\Program Files\PostgreSQL\16\bin` to `PATH`, create database `paakghar` and user `paakghar`, then run:
   ```powershell
   cd C:\Users\sonow\.gemini\antigravity\scratch\paakghar\backend
   $env:DATABASE_SYNC_URL="postgresql://paakghar:paakghar_dev_password@127.0.0.1:5432/paakghar"
   .\.venv\Scripts\alembic.exe upgrade head
   ```
2. **Redis (via Memurai Developer Edition or WSL2)**:
   ```powershell
   winget install -e --id Memurai.MemuraiDeveloper
   ```
   Then start the Celery worker:
   ```powershell
   cd C:\Users\sonow\.gemini\antigravity\scratch\paakghar\backend
   .\.venv\Scripts\celery.exe -A app.workers.celery_app worker -B --loglevel=info -P solo
   ```

---

## 4. Remaining Infrastructure-Dependent Tests (Ready to Run Once Installed)
1. **Phase 2 (PostgreSQL Migration)**: Run `alembic upgrade head` against empty PostgreSQL 16 DB, verify 60 tables, FKs, indexes, and CRUD.
2. **Phase 3 (RLS Security)**: Verify `pg_policies` across all 43 tenant-scoped tables, test `SELECT`/`INSERT`/`UPDATE`/`DELETE` isolation for 3 synthetic tenants, missing/invalid `app.current_tenant_id`, and connection pool context reset.
3. **Phase 4 (Redis & Celery)**: Execute `send_email_task`, `send_whatsapp_task`, `send_sms_task`, and `daily_analytics_rollup_task` through live Redis + Celery worker (`-P solo` on Windows) and verify retries, DLQ logging, and idempotency.

