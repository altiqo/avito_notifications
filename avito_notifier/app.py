from __future__ import annotations

import imaplib
import logging
import time

from .config import load_settings
from .gmail_client import GmailClient
from .parser import format_notification
from .storage import StateStore
from .telegram_client import TelegramClient


def run() -> None:
    settings = load_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    logger = logging.getLogger("avito_notifier")

    state_store = StateStore(settings.state_file)
    state = state_store.load()

    gmail_client = GmailClient(
        email_address=settings.gmail_email,
        app_password=settings.gmail_app_password,
        imap_server=settings.imap_server,
        mailbox=settings.mailbox,
        sender_filter=settings.avito_sender_filter,
        search_days=settings.search_days,
    )
    telegram_client = TelegramClient(
        bot_token=settings.telegram_bot_token,
        chat_id=settings.telegram_chat_id,
    )

    if len(settings.gmail_app_password.replace(" ", "")) != 16:
        logger.warning(
            "GMAIL_APP_PASSWORD does not look like a Google app password. "
            "Use a 16-character app password from https://myaccount.google.com/apppasswords "
            "instead of your regular Gmail password."
        )

    logger.info("Notifier started. Poll interval: %s seconds", settings.poll_interval_seconds)

    while True:
        try:
            messages, max_seen_uid = gmail_client.fetch_messages(state.last_uid)
            if messages:
                logger.info("Found %s new Avito emails", len(messages))
            for message in messages:
                if message.message_id in state.processed_message_ids:
                    state.last_uid = max(state.last_uid, message.uid)
                    continue

                telegram_client.send_message(format_notification(message))
                state.last_uid = max(state.last_uid, message.uid)
                state.processed_message_ids.append(message.message_id)
                state_store.save(state)
                logger.info("Forwarded message UID %s to Telegram", message.uid)

            if max_seen_uid > state.last_uid:
                state.last_uid = max_seen_uid
                state_store.save(state)
        except imaplib.IMAP4.error:
            logger.exception(
                "Gmail authentication failed. Check GMAIL_EMAIL and GMAIL_APP_PASSWORD in .env. "
                "For Gmail IMAP, you need Google 2-Step Verification enabled and a 16-character "
                "app password, not your regular account password."
            )
        except Exception:
            logger.exception("Polling iteration failed")

        time.sleep(settings.poll_interval_seconds)
