from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    gmail_email: str
    gmail_app_password: str
    telegram_bot_token: str
    telegram_chat_id: str
    imap_server: str = "imap.gmail.com"
    mailbox: str = "INBOX"
    avito_sender_filter: str = "avito"
    poll_interval_seconds: int = 60
    search_days: int = 14
    state_file: Path = Path("data/state.json")
    log_level: str = "INFO"


def load_settings() -> Settings:
    load_dotenv()

    required = {
        "GMAIL_EMAIL": os.getenv("GMAIL_EMAIL", "").strip(),
        "GMAIL_APP_PASSWORD": os.getenv("GMAIL_APP_PASSWORD", "").strip(),
        "TELEGRAM_BOT_TOKEN": os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        "TELEGRAM_CHAT_ID": os.getenv("TELEGRAM_CHAT_ID", "").strip(),
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        missing_str = ", ".join(missing)
        raise ValueError(f"Missing required environment variables: {missing_str}")

    return Settings(
        gmail_email=required["GMAIL_EMAIL"],
        gmail_app_password=required["GMAIL_APP_PASSWORD"],
        telegram_bot_token=required["TELEGRAM_BOT_TOKEN"],
        telegram_chat_id=required["TELEGRAM_CHAT_ID"],
        imap_server=os.getenv("IMAP_SERVER", "imap.gmail.com").strip(),
        mailbox=os.getenv("MAILBOX", "INBOX").strip(),
        avito_sender_filter=os.getenv("AVITO_SENDER_FILTER", "avito").strip().lower(),
        poll_interval_seconds=int(os.getenv("POLL_INTERVAL_SECONDS", "60")),
        search_days=int(os.getenv("SEARCH_DAYS", "14")),
        state_file=Path(os.getenv("STATE_FILE", "data/state.json")),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
    )
