from __future__ import annotations

import email
import imaplib
import logging
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime, parseaddr

from .models import EmailNotification

LOGGER = logging.getLogger(__name__)


def _decode_value(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value))).strip()
    except (UnicodeError, ValueError):
        return value.strip()


def _extract_text_parts(message: email.message.Message) -> tuple[str, str]:
    plain_parts: list[str] = []
    html_parts: list[str] = []

    if message.is_multipart():
        for part in message.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition", "")).lower()
            if "attachment" in disposition:
                continue
            payload = part.get_payload(decode=True)
            if payload is None:
                continue
            charset = part.get_content_charset() or "utf-8"
            try:
                text = payload.decode(charset, errors="replace")
            except LookupError:
                text = payload.decode("utf-8", errors="replace")

            if content_type == "text/plain":
                plain_parts.append(text)
            elif content_type == "text/html":
                html_parts.append(text)
    else:
        payload = message.get_payload(decode=True) or b""
        charset = message.get_content_charset() or "utf-8"
        try:
            text = payload.decode(charset, errors="replace")
        except LookupError:
            text = payload.decode("utf-8", errors="replace")
        if message.get_content_type() == "text/html":
            html_parts.append(text)
        else:
            plain_parts.append(text)

    return "\n".join(plain_parts).strip(), "\n".join(html_parts).strip()


class GmailClient:
    def __init__(
        self,
        email_address: str,
        app_password: str,
        imap_server: str,
        mailbox: str,
        sender_filter: str,
        search_days: int,
    ) -> None:
        self.email_address = email_address
        self.app_password = app_password
        self.imap_server = imap_server
        self.mailbox = mailbox
        self.sender_filter = sender_filter.lower()
        self.search_days = search_days

    def fetch_messages(self, last_uid: int) -> tuple[list[EmailNotification], int]:
        with imaplib.IMAP4_SSL(self.imap_server) as client:
            client.login(self.email_address, self.app_password)
            status, _ = client.select(self.mailbox, readonly=True)
            if status != "OK":
                raise RuntimeError(f"Cannot open mailbox {self.mailbox}")

            since_date = (datetime.utcnow() - timedelta(days=self.search_days)).strftime("%d-%b-%Y")
            status, data = client.uid("SEARCH", None, f'(SINCE "{since_date}")')
            if status != "OK":
                raise RuntimeError("Failed to search mailbox")

            raw_uids = data[0].split()
            fresh_uids = [int(raw_uid) for raw_uid in raw_uids if int(raw_uid) > last_uid]
            notifications: list[EmailNotification] = []
            max_seen_uid = last_uid

            for uid in fresh_uids:
                max_seen_uid = max(max_seen_uid, uid)
                notification = self._fetch_single_message(client, uid)
                if notification and self._is_avito_message(notification):
                    notifications.append(notification)

            return notifications, max_seen_uid

    def _fetch_single_message(
        self,
        client: imaplib.IMAP4_SSL,
        uid: int,
    ) -> EmailNotification | None:
        status, data = client.uid("FETCH", str(uid), "(BODY.PEEK[])")
        if status != "OK" or not data or data[0] is None:
            LOGGER.warning("Skipping UID %s because it could not be fetched", uid)
            return None

        raw_message = data[0][1]
        if not raw_message:
            return None

        message = email.message_from_bytes(raw_message)
        subject = _decode_value(message.get("Subject"))
        sender_name, sender_email = parseaddr(_decode_value(message.get("From")))
        plain_text, html_text = _extract_text_parts(message)
        message_id = (_decode_value(message.get("Message-ID")) or f"uid-{uid}").strip()
        notification_id = _decode_value(message.get("X-Notification-ID") or message.get("X-Analytic-notification_id"))

        received_at = None
        raw_date = message.get("Date")
        if raw_date:
            try:
                received_at = parsedate_to_datetime(raw_date)
            except (TypeError, ValueError, IndexError):
                LOGGER.debug("Could not parse email date for UID %s", uid)

        return EmailNotification(
            uid=uid,
            message_id=message_id,
            subject=subject,
            sender_name=sender_name,
            sender_email=sender_email.lower(),
            received_at=received_at,
            plain_text=plain_text,
            html_text=html_text,
            notification_id=notification_id,
        )

    def _is_avito_message(self, notification: EmailNotification) -> bool:
        haystack = " ".join(
            [
                notification.sender_name.lower(),
                notification.sender_email.lower(),
                notification.subject.lower(),
                notification.notification_id.lower(),
            ]
        )
        return self.sender_filter in haystack or notification.sender_email.endswith("@avito.ru")
