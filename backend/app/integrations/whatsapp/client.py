"""WhatsApp Business Cloud API Adapter."""
import httpx
from app.core.config import settings


class WhatsAppClient:
    def __init__(self) -> None:
        self.token = settings.WHATSAPP_CLOUD_API_TOKEN
        self.phone_id = settings.WHATSAPP_PHONE_NUMBER_ID

    @property
    def is_configured(self) -> bool:
        return bool(self.token and self.phone_id)

    async def send_text_message(self, to_phone: str, body: str) -> dict:
        if not self.is_configured:
            return {"status": "sandbox_logged", "to": to_phone, "body": body}
        url = f"https://graph.facebook.com/v20.0/{self.phone_id}/messages"
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.post(
                url,
                headers={"Authorization": f"Bearer {self.token}"},
                json={"messaging_product": "whatsapp", "to": to_phone, "type": "text", "text": {"body": body}},
            )
            res.raise_for_status()
            return res.json()

