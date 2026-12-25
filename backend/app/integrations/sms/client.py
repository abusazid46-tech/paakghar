"""SMS Provider Adapter (MSG91 / Twilio-compatible HTTP interface)."""
import httpx
from app.core.config import settings


class SMSClient:
    def __init__(self) -> None:
        self.api_key = settings.SMS_PROVIDER_API_KEY

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def send_sms(self, *, to_phone: str, message: str) -> dict:
        if not self.is_configured:
            return {"status": "sandbox_logged", "to": to_phone}

        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                "https://control.msg91.com/api/v5/flow/",
                headers={"authkey": self.api_key, "Content-Type": "application/json"},
                json={"mobiles": to_phone, "message": message},
            )
            res.raise_for_status()
            return res.json()

