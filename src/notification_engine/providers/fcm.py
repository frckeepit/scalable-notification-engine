"""Firebase Cloud Messaging (FCM) v1 API provider.

Implements FCM HTTP v1 API with OAuth2 service account authentication.
Requires: google-auth, httpx
"""

from __future__ import annotations

import json

from notification_engine.models import Notification, ProviderResult
from notification_engine.providers.base import PushProvider

FCM_ERRORS_INVALIDATE_TOKEN = {"NOT_FOUND", "UNREGISTERED"}
FCM_ERRORS_RETRY = {"UNAVAILABLE", "INTERNAL", "QUOTA_EXCEEDED"}


class FCMProvider(PushProvider):
    """Firebase Cloud Messaging v1 API provider.

    Uses HTTP POST to FCM endpoint with OAuth2 authentication.
    """

    FCM_URL_TEMPLATE = "https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"

    def __init__(self, project_id: str, service_account_path: str):
        self.project_id = project_id
        self._service_account_path = service_account_path
        self._credentials = None
        self._client = None

    @property
    def name(self) -> str:
        return "fcm"

    def _get_credentials(self):
        if self._credentials is None:
            from google.auth.transport.requests import Request
            from google.oauth2 import service_account

            self._credentials = service_account.Credentials.from_service_account_file(
                self._service_account_path,
                scopes=["https://www.googleapis.com/auth/firebase.messaging"],
            )
        if not self._credentials.valid:
            from google.auth.transport.requests import Request
            self._credentials.refresh(Request())
        return self._credentials

    async def _get_client(self):
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    def _build_message(self, token: str, notification: Notification) -> dict:
        message = {
            "token": token,
            "notification": {"title": notification.title, "body": notification.body},
        }
        android = {"priority": "high" if notification.priority.value <= 2 else "normal"}
        if notification.rich_content:
            if notification.rich_content.image_url:
                message["notification"]["image"] = notification.rich_content.image_url
            if notification.rich_content.sound:
                android["notification"] = {"sound": notification.rich_content.sound}
        message["android"] = android

        if notification.data_payload:
            message["data"] = notification.data_payload
        if notification.collapse_key:
            message["android"]["collapse_key"] = notification.collapse_key
        if notification.ttl_seconds:
            message["android"]["ttl"] = f"{notification.ttl_seconds}s"

        return {"message": message}

    async def send(self, token: str, notification: Notification) -> ProviderResult:
        client = await self._get_client()
        credentials = self._get_credentials()

        url = self.FCM_URL_TEMPLATE.format(project_id=self.project_id)
        headers = {
            "Authorization": f"Bearer {credentials.token}",
            "Content-Type": "application/json",
        }
        payload = self._build_message(token, notification)

        try:
            response = await client.post(url, headers=headers, content=json.dumps(payload))

            if response.status_code == 200:
                body = response.json()
                message_name = body.get("name", "")
                return ProviderResult(success=True, provider_message_id=message_name)

            error_body = response.json() if response.content else {}
            error_details = error_body.get("error", {})
            error_code = error_details.get("status", "UNKNOWN")
            error_message = error_details.get("message", "Unknown error")

            return ProviderResult(
                success=False,
                error=f"FCM {response.status_code}: {error_code} - {error_message}",
                should_invalidate_token=error_code in FCM_ERRORS_INVALIDATE_TOKEN,
                retry_after=float(response.headers.get("Retry-After", 0)) if error_code in FCM_ERRORS_RETRY else None,
            )

        except Exception as e:
            return ProviderResult(success=False, error=f"FCM connection error: {e}")

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
