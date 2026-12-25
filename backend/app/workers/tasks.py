"""Idempotent Celery background tasks with exponential backoff and dead-letter logging."""
import asyncio
import logging
from typing import Optional

from app.workers.celery_app import celery_app

logger = logging.getLogger("paakghar.workers")

# Simple in-process idempotency cache for worker deduplication (Redis SETNX recommended in prod)
_processed_task_keys: set[str] = set()


def _run_async(coro):
    try:
        running_loop = asyncio.get_running_loop()
    except RuntimeError:
        running_loop = None

    if running_loop and running_loop.is_running():
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()
    return asyncio.run(coro)


@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def send_email_task(self, to_email: str, subject: str, body: str, idempotency_key: Optional[str] = None) -> dict:
    if idempotency_key and idempotency_key in _processed_task_keys:
        return {"status": "deduplicated", "idempotency_key": idempotency_key}
    from app.integrations.email.client import EmailClient

    try:
        res = _run_async(EmailClient().send_email(to_email=to_email, subject=subject, body=body))
        if idempotency_key:
            _processed_task_keys.add(idempotency_key)
        return res
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            logger.error("DLQ send_email_task failed permanently", extra={"to": to_email, "error": str(exc)})
        raise


@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    max_retries=5,
)
def send_whatsapp_task(self, to_phone: str, body: str, idempotency_key: Optional[str] = None) -> dict:
    if idempotency_key and idempotency_key in _processed_task_keys:
        return {"status": "deduplicated", "idempotency_key": idempotency_key}
    from app.integrations.whatsapp.client import WhatsAppClient

    try:
        res = _run_async(WhatsAppClient().send_text_message(to_phone=to_phone, body=body))
        if idempotency_key:
            _processed_task_keys.add(idempotency_key)
        return res
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            logger.error("DLQ send_whatsapp_task failed permanently", extra={"to": to_phone, "error": str(exc)})
        raise


@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    max_retries=5,
)
def send_sms_task(self, to_phone: str, message: str, idempotency_key: Optional[str] = None) -> dict:
    if idempotency_key and idempotency_key in _processed_task_keys:
        return {"status": "deduplicated", "idempotency_key": idempotency_key}
    from app.integrations.sms.client import SMSClient

    try:
        res = _run_async(SMSClient().send_sms(to_phone=to_phone, message=message))
        if idempotency_key:
            _processed_task_keys.add(idempotency_key)
        return res
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            logger.error("DLQ send_sms_task failed permanently", extra={"to": to_phone, "error": str(exc)})
        raise


@celery_app.task(bind=True, max_retries=3)
def daily_analytics_rollup_task(self) -> dict:
    logger.info("Running daily analytics rollup job")
    return {"status": "completed"}

