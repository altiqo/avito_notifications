from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class EmailNotification:
    uid: int
    message_id: str
    subject: str
    sender_name: str
    sender_email: str
    received_at: datetime | None
    plain_text: str
    html_text: str
    notification_id: str = ""
