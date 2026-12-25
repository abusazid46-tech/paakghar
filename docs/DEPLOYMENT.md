# PAAKGHAR (পাকঘৰ) — Deployment & Operations Guide

## 1. Local Development (Zero-Infra or Docker)
### Option A: Zero-Infra (SQLite + Local Dev)
1. Backend:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
   ```
2. Frontend:
   ```powershell
   cd frontend
   npm.cmd run dev
   ```

### Option B: Docker Compose (PostgreSQL 16 + Redis 7 + FastAPI + Next.js)
1. Copy `.env.example` to `.env` and set strong `SECRET_KEY` and DB credentials.
2. Run:
   ```bash
   docker compose up --build -d
   ```

## 2. Production & Staging
- Set `APP_ENV=production` and `DEBUG=false` (disables `/docs` and `/redoc`).
- Use PostgreSQL 16+ with `DATABASE_URL=postgresql+asyncpg://...` and enable automated `pg_dump` backups.
- Configure Razorpay/Cashfree webhook secrets and WhatsApp Cloud API tokens in your secret manager.

