# PAAKGHAR (পাকঘৰ) — Production Deployment Checklist

- [ ] Provision PostgreSQL 16 + Redis 7 (or run `docker compose up -d postgres redis`).
- [ ] Set `APP_ENV=production`, `DEBUG=false`, strong 64+ char `SECRET_KEY`, and `DATABASE_URL` / `DATABASE_SYNC_URL` in `.env`.
- [ ] Run `alembic upgrade head` to apply `ffe270d86ea1` and `0002_postgres_rls` (enables PostgreSQL RLS).
- [ ] Change `SUPER_ADMIN_PASSWORD` before initial seed.
- [ ] Configure Razorpay / Cashfree live keys & webhook secrets, SMTP credentials, WhatsApp Cloud API token, and SMS API key.
- [ ] Start Celery worker & beat (`celery -A app.workers.celery_app worker -B --loglevel=info`).
- [ ] Schedule `infra/scripts/backup_postgres.sh` via cron and verify restoration with `infra/scripts/restore_postgres.sh` in staging.
- [ ] Verify physical 80mm ESC/POS thermal printer bridge in target restaurant branch.

