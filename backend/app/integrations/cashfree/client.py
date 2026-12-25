"""Cashfree Payment Gateway Adapter (Sandbox & Production)."""
import hashlib
import hmac
import base64
import httpx
from app.core.config import settings


class CashfreeClient:
    def __init__(self) -> None:
        self.app_id = settings.CASHFREE_APP_ID
        self.secret_key = settings.CASHFREE_SECRET_KEY
        self.env = settings.CASHFREE_ENV.upper()
        self.base_url = (
            "https://api.cashfree.com/pg"
            if self.env == "PRODUCTION"
            else "https://sandbox.cashfree.com/pg"
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.app_id and self.secret_key)

    async def create_order(
        self,
        *,
        order_id: str,
        amount: float,
        customer_id: str,
        customer_phone: str,
        currency: str = "INR",
    ) -> dict:
        if not self.is_configured:
            return {
                "order_id": order_id,
                "payment_session_id": f"cf_sandbox_sess_{order_id}",
                "order_amount": amount,
                "order_currency": currency,
                "mode": "sandbox",
            }
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{self.base_url}/orders",
                headers={
                    "x-client-id": self.app_id,
                    "x-client-secret": self.secret_key,
                    "x-api-version": "2023-08-01",
                },
                json={
                    "order_id": order_id,
                    "order_amount": amount,
                    "order_currency": currency,
                    "customer_details": {
                        "customer_id": customer_id,
                        "customer_phone": customer_phone,
                    },
                },
            )
            res.raise_for_status()
            return res.json()

    def verify_webhook_signature(self, timestamp: str, raw_body: str, signature: str) -> bool:
        if not self.secret_key or not signature:
            return False
        signed_payload = f"{timestamp}{raw_body}".encode("utf-8")
        computed = base64.b64encode(
            hmac.new(self.secret_key.encode("utf-8"), signed_payload, hashlib.sha256).digest()
        ).decode("utf-8")
        return hmac.compare_digest(computed, signature)

