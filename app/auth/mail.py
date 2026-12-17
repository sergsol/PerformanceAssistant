"""Outgoing mail behind a small interface: an in-memory stub for tests and Scaleway (EU)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from app.settings import Settings

logger = logging.getLogger("mail")


@dataclass
class Message:
    to: str
    subject: str
    text: str
    headers: dict[str, str] = field(default_factory=dict)  # e.g. List-Unsubscribe


class Mailer(Protocol):
    def send(self, message: Message) -> None: ...


class StubMailer:
    """Keeps messages in memory. Used in tests and when no provider is configured."""

    def __init__(self) -> None:
        self.outbox: list[Message] = []

    def send(self, message: Message) -> None:
        self.outbox.append(message)


class ScalewayMailer:
    URL = "https://api.scaleway.com/transactional-email/v1alpha1/regions/fr-par/emails"

    def __init__(self, api_key: str, project_id: str, sender: str) -> None:
        self.api_key, self.project_id, self.sender = api_key, project_id, sender

    def send(self, message: Message) -> None:
        payload = {
            "from": {"email": self.sender, "name": "Perform Compass"},
            "to": [{"email": message.to}],
            "subject": message.subject,
            "text": message.text,
            "project_id": self.project_id,
        }
        if message.headers:
            payload["additional_headers"] = [
                {"key": k, "value": v} for k, v in message.headers.items()
            ]
        resp = httpx.post(
            self.URL, headers={"X-Auth-Token": self.api_key}, json=payload, timeout=10
        )
        resp.raise_for_status()


def build_mailer(settings: Settings) -> Mailer:
    if settings.mail_provider == "scaleway" and settings.mail_api_key:
        return ScalewayMailer(settings.mail_api_key, settings.mail_project_id, settings.mail_from)
    if settings.mail_provider == "scaleway":
        logger.warning("MAIL_PROVIDER=scaleway but MAIL_API_KEY is empty; using the stub")
    return StubMailer()
