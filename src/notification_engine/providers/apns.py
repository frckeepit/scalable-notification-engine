"""Apple Push Notification service (APNs) provider.

Implements HTTP/2-based APNs protocol with JWT authentication.
Requires: PyJWT, cryptography, httpx[http2]
"""

from __future__ import annotations

import json
import time
import uuid

from notification_engine.models import Notification, ProviderResult
from notification_engine.providers.base import PushProvider

APNS_ERRORS_INVALIDATE_TOKEN = {"BadDeviceToken", "Unregistered", "ExpiredToken"}
APNS_ERRORS_RETRY = {"TooManyRequests", "InternalServerError", "ServiceUnavailable", "Shutdown"}


class APNsProvider(PushProvider):
    """Apple Push Notification service provider.

    Uses HTTP/2 to communicate with APNs. Authenticates via JWT (ES256).
    """

    SANDBOX_URL = "https://api.sandbox.push.apple.com"
    PRODUCTION_URL = "https://api.push.apple.com"

    def __init__(self, key_path: str, key_id: str, team_id: str, bundle_id: str, use_sandbox: bool = True):
        self.key_id = key_id
        self.team_id = team_id
        self.bundle_id = bundle_id
        self.base_url = self.SANDBOX_URL if use_sandbox else self.PRODUCTION_URL
        self._key_data = self._load_key(key_path)
        self._token: str | None = None
        self._token_issued_at: float = 0.0
        self._client = None

    @property
    def name(self) -> str:
        return "apns"

    def _load_key(self, key_path: str) -> str:
        with open(key_path) as f:
            return f.read()

    def _get_auth_token(self) -> str:
        """Generate or reuse a JWT token. APNs tokens are valid for 1 hour."""
        now = time.time()
        if self._token and (now - self._token_issued_at) < 3000:  # Refresh at 50 min
            return self._token

        import jwt

        payload = {"iss": self.team_id, "iat": int(now)}
        self._token = jwt.encode(payload, self._key_data, algorithm="ES256", headers={"kid": self.key_id})
        self._token_issued_at = now
        return self._token

    async def _get_client(self):
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(http2=True, timeout=30.0)
        return self._client

    def _build_payload(self, notification: Notification) -> dict:
        aps = {"alert": {"title": notification.title, "body": notification.body}}
        if notification.rich_content:
            if notification.rich_content.badge_count is not None:
                aps["badge"] = notification.rich_content.badge_count
            if notification.rich_content.sound:
                aps["sound"] = notification.rich_content.sound
            if notification.rich_content.category:
                aps["category"] = notification.rich_content.category
        payload = {"aps": aps}
        if notification.data_payload:
            payload.update(notification.data_payload)
        return payload

    async def send(self, token: str, notification: Notification) -> ProviderResult:
        client = await self._get_client()
        auth_token = self._get_auth_token()

        url = f"{self.base_url}/3/device/{token}"
        headers = {
            "authorization": f"bearer {auth_token}",
            "apns-topic": self.bundle_id,
            "apns-priority": "10" if notification.priority.value <= 2 else "5",
            "apns-push-type": "alert",
            "apns-id": str(uuid.uuid4()),
        }
        if notification.collapse_key:
            headers["apns-collapse-id"] = notification.collapse_key
        if notification.ttl_seconds:
            headers["apns-expiration"] = str(int(time.time()) + notification.ttl_seconds)

        payload = self._build_payload(notification)

        try:
            response = await client.post(url, headers=headers, content=json.dumps(payload))

            if response.status_code == 200:
                apns_id = response.headers.get("apns-id", "")
                return ProviderResult(success=True, provider_message_id=apns_id)

            error_body = response.json() if response.content else {}
            reason = error_body.get("reason", "Unknown")

            return ProviderResult(
                success=False,
                error=f"APNs {response.status_code}: {reason}",
                should_invalidate_token=reason in APNS_ERRORS_INVALIDATE_TOKEN,
                retry_after=float(response.headers.get("Retry-After", 0)) if reason in APNS_ERRORS_RETRY else None,
            )

        except Exception as e:
            return ProviderResult(success=False, error=f"APNs connection error: {e}")

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
