from __future__ import annotations

import logging

import requests

LOGGER = logging.getLogger(__name__)


class TelegramClient:
    def __init__(self, bot_token: str, chat_id: str) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id

    def send_message(self, text: str) -> None:
        response = requests.post(
            f"https://api.telegram.org/bot{self.bot_token}/sendMessage",
            json={
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=20,
        )
        if response.status_code >= 400:
            LOGGER.error("Telegram API error: %s %s", response.status_code, response.text)
            response.raise_for_status()
