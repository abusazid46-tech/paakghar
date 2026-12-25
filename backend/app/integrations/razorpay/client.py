"""Razorpay Sandbox/Live Integration Adapter."""
import httpx
from app.core.config import settings


class RazorpayClient:
    BASE_URL = "https://api.razorpay.com/v1"

    def __init__(self) -> None:
        self.key_id = settings.RAZORPAY_KEY_ID
        self.key_secret = settings.RAZORPAY_KEY_SECRET

    @property
    def is_configured(self) -> bool:
        return bool(self.key_id and self.key_secret)

    async def create_order(self, amount_paise: int, receipt: str, currency: str = "INR") -> dict:
        if not self.is_configured:
            return {"id": f"order_sandbox_{receipt}", "amount": amount_paise, "currency": currency, "mode": "sandbox"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                f"{self.BASE_URL}/orders",
                auth=(self.key_id, self.key_secret),
                json={"amount": amount_paise, "currency": currency, "receipt": receipt},
            )
            res.raise_for_status()
            return res.json()

