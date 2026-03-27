from __future__ import annotations

import html
import re
from datetime import datetime
from urllib.parse import parse_qs, unquote, urlparse

from bs4 import BeautifulSoup

from .models import EmailNotification


def _normalize_spaces(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _escape(text: str | None) -> str:
    return html.escape(text or "", quote=False)


def _escape_attr(text: str | None) -> str:
    return html.escape(text or "", quote=True)


def _format_label_value(label: str, value: str | None, emoji: str | None = None) -> str | None:
    cleaned = (value or "").strip()
    if not cleaned:
        return None
    prefix = f"{emoji} " if emoji else ""
    return f"{prefix}<b>{_escape(label)}:</b> {_escape(cleaned)}"


def _format_link(label: str, url: str | None, emoji: str | None = None) -> str | None:
    cleaned = (url or "").strip()
    if not cleaned:
        return None
    prefix = f"{emoji} " if emoji else ""
    return f'<a href="{_escape_attr(cleaned)}">{prefix}{_escape(label)}</a>'


def _join_blocks(blocks: list[str | None]) -> str:
    return "\n\n".join(block for block in blocks if block)


def html_to_soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html or "", "html.parser")


def html_to_text(html: str) -> str:
    soup = html_to_soup(html)
    return _normalize_spaces(soup.get_text("\n"))


def _iter_clean_body_lines(notification: EmailNotification) -> list[str]:
    body = notification.plain_text.strip() or html_to_text(notification.html_text)
    if not body:
        return []

    cleaned_lines: list[str] = []
    for raw_line in body.splitlines():
        line = _normalize_spaces(raw_line)
        if not line:
            continue
        lowered = line.lower()
        if lowered.startswith("unsubscribe"):
            continue
        if lowered.startswith("view in browser"):
            continue
        if line in cleaned_lines:
            continue
        cleaned_lines.append(line)
    return cleaned_lines


def choose_excerpt(notification: EmailNotification, max_lines: int = 6) -> str:
    cleaned_lines = _iter_clean_body_lines(notification)
    if not cleaned_lines:
        return "No email body was extracted."
    return "\n".join(cleaned_lines[:max_lines])


def detect_category(notification: EmailNotification) -> str:
    source = "\n".join(
        [
            notification.subject.lower(),
            notification.notification_id.lower(),
            notification.sender_email.lower(),
            html_to_text(notification.html_text).lower(),
        ]
    )
    if "messenger.single_text" in source or "\u043d\u043e\u0432\u043e\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u0435" in source or "new message" in source:
        return "\u041d\u043e\u0432\u043e\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u0435 Avito"
    if "order" in source or "\u0437\u0430\u043a\u0430\u0437" in source or "delivery" in source:
        return "\u041d\u043e\u0432\u044b\u0439 \u0437\u0430\u043a\u0430\u0437 Avito"
    return "\u041e\u0431\u043d\u043e\u0432\u043b\u0435\u043d\u0438\u0435 Avito"


def extract_listing_title(notification: EmailNotification) -> str | None:
    soup = html_to_soup(notification.html_text)
    intro = soup.select_one("p.intro a")
    if intro:
        text = _normalize_spaces(intro.get_text(" "))
        if text:
            return text
    return None


def extract_chat_author(notification: EmailNotification) -> str | None:
    soup = html_to_soup(notification.html_text)
    name_node = soup.select_one("p.name")
    if not name_node:
        return None
    text = _normalize_spaces(name_node.get_text(" "))
    return text or None


def _looks_like_chat_notification(notification: EmailNotification) -> bool:
    source = "\n".join(
        [
            notification.subject.lower(),
            notification.notification_id.lower(),
            notification.sender_email.lower(),
        ]
    )
    return (
        "messenger.single_text" in source
        or "\u043d\u043e\u0432\u043e\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u0435" in source
        or "\u043d\u043e\u0432\u044b\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u044f" in source
        or (notification.sender_email.endswith("@avito.ru") and "message" in source)
    )


def _is_chat_service_line(line: str, notification: EmailNotification) -> bool:
    lowered = line.lower().strip("'\" ")
    listing_title = (extract_listing_title(notification) or "").lower()
    author = (extract_chat_author(notification) or "").lower()
    subject = (notification.subject or "").lower()
    sender = (notification.sender_name or notification.sender_email or "").lower()

    if not lowered:
        return True
    if lowered in {listing_title, author, subject, sender}:
        return True
    if lowered in {"\u043e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435", "avito", "\u0430\u0432\u0438\u0442\u043e"}:
        return True
    if lowered.startswith("\u043e\u0442\u0432\u0435\u0442\u0438\u0442\u044c"):
        return True
    if lowered.startswith("\u043e\u0442\u043a\u043b\u044e\u0447\u0438\u0442\u044c \u0443\u0432\u0435\u0434\u043e\u043c\u043b\u0435\u043d\u0438\u044f"):
        return True
    if re.match(r"^\u0435\u0449[\u0435\u0451] \d+ \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438", lowered):
        return True
    if lowered.startswith("open in browser"):
        return True
    return False


def _looks_like_chat_author_fallback(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if any(char in stripped for char in ".,!?;:()[]{}"):
        return False
    words = stripped.split()
    if len(words) == 0 or len(words) > 3:
        return False
    return len(stripped) <= 40


def _extract_chat_excerpt(notification: EmailNotification, max_lines: int = 6) -> str | None:
    lines = _iter_clean_body_lines(notification)
    if not lines:
        return None

    message_lines: list[str] = []
    skip_next_listing_title = False
    for line in lines:
        lowered = line.lower().strip("'\" ")
        if _is_chat_service_line(line, notification):
            if message_lines:
                break
            skip_next_listing_title = lowered == "\u043e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435"
            continue
        if skip_next_listing_title:
            skip_next_listing_title = False
            continue
        if not message_lines and _looks_like_chat_author_fallback(line):
            continue
        message_lines.append(line)
        if len(message_lines) >= max_lines:
            break

    if message_lines:
        return "\n".join(message_lines)
    return None


def extract_chat_message(notification: EmailNotification) -> str | None:
    soup = html_to_soup(notification.html_text)
    quote = soup.select_one("p.quote__content")
    if quote:
        text = _normalize_spaces(quote.get_text(" "))
        if text:
            return text
    if _looks_like_chat_notification(notification):
        return _extract_chat_excerpt(notification)
    return None


def extract_order_number(notification: EmailNotification) -> str | None:
    text = html_to_text(notification.html_text)
    match = re.search(r"\u043d\u043e\u043c\u0435\u0440:\s*(\d{8,})", text, re.IGNORECASE)
    if match:
        return match.group(1)
    return None


def extract_order_reference(notification: EmailNotification) -> str | None:
    match = re.search(r"referenceId%253D(\d+)", notification.html_text)
    if match:
        return match.group(1)
    match = re.search(r"/orders/(\d+)", unquote(notification.html_text))
    if match:
        return match.group(1)
    return None


def extract_order_instructions(notification: EmailNotification) -> list[str]:
    text = html_to_text(notification.html_text)
    instructions = []
    for line in text.splitlines():
        clean = _normalize_spaces(line)
        if not clean:
            continue
        if clean.startswith("-") or clean.startswith("--"):
            instructions.append(clean)
        elif any(marker in clean.lower() for marker in ["\u043f\u0430\u0441\u043f\u043e\u0440\u0442", "\u0430\u0434\u0440\u0435\u0441\u0430 \u043f\u0443\u043d\u043a\u0442\u043e\u0432", "\u0434\u043e ", "\u0441\u0440\u043e\u043a"]):
            instructions.append(clean)
        if len(instructions) >= 4:
            break
    return instructions


def _decode_avito_redirect(url: str | None) -> str | None:
    if not url:
        return None
    current = url.strip()
    for _ in range(3):
        parsed = urlparse(current)
        query = parse_qs(parsed.query)
        then_values = query.get("then") or query.get("redirect")
        if then_values:
            current = unquote(then_values[0])
            continue
        break
    return current


def _find_link_by_text(notification: EmailNotification, pattern: str) -> str | None:
    soup = html_to_soup(notification.html_text)
    regex = re.compile(pattern, re.IGNORECASE)
    for link in soup.find_all("a", href=True):
        text = _normalize_spaces(link.get_text(" "))
        if regex.search(text):
            return _decode_avito_redirect(link["href"])
    return None


def extract_listing_url(notification: EmailNotification) -> str | None:
    soup = html_to_soup(notification.html_text)
    intro = soup.select_one("p.intro a[href]")
    if intro:
        return _decode_avito_redirect(intro["href"])
    return None


def extract_reply_url(notification: EmailNotification) -> str | None:
    return _find_link_by_text(notification, r"^\u043e\u0442\u0432\u0435\u0442\u0438\u0442\u044c$")


def extract_order_url(notification: EmailNotification) -> str | None:
    return _find_link_by_text(notification, r"\u043f\u0435\u0440\u0435\u0439\u0442\u0438 \u043a \u0437\u0430\u043a\u0430\u0437\u0443")


def format_notification(notification: EmailNotification) -> str:
    category = detect_category(notification)
    when = _format_datetime(notification.received_at)
    sender = notification.sender_name or notification.sender_email or "Unknown sender"
    listing_title = extract_listing_title(notification)
    listing_url = extract_listing_url(notification)

    header = f"\U0001f514 <b>{_escape(category)}</b>"
    details = "\n".join(
        line
        for line in [
            _format_label_value("\u0422\u0435\u043c\u0430", notification.subject or "\u0411\u0435\u0437 \u0442\u0435\u043c\u044b", "\U0001f4dd"),
            _format_label_value("\u041e\u0442\u043f\u0440\u0430\u0432\u0438\u0442\u0435\u043b\u044c", sender, "\U0001f464"),
            _format_label_value("\u041f\u043e\u043b\u0443\u0447\u0435\u043d\u043e", when, "\U0001f552"),
            _format_label_value("\u041e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435", listing_title, "\U0001f4e6"),
        ]
        if line
    )

    links: list[str] = []
    listing_link = _format_link("\u041e\u0442\u043a\u0440\u044b\u0442\u044c \u043e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435", listing_url, "\U0001f517")
    if listing_link:
        links.append(listing_link)

    if _looks_like_chat_notification(notification):
        author = extract_chat_author(notification)
        message = extract_chat_message(notification) or choose_excerpt(notification)
        reply_link = _format_link("\u041e\u0442\u0432\u0435\u0442\u0438\u0442\u044c \u0432 Avito", extract_reply_url(notification), "\U0001f4ac")
        if reply_link:
            links.append(reply_link)

        meta = "\n".join(
            line
            for line in [
                _format_label_value("\u0410\u0432\u0442\u043e\u0440", author, "\U0001f64b"),
                "\n".join(links) if links else None,
            ]
            if line
        )
        quoted_message = f"<blockquote>{_escape(message)}</blockquote>"
        return _join_blocks([header, details, meta, quoted_message])

    if "order" in notification.notification_id:
        order_lines = [
            _format_label_value("\u041a\u043e\u0434 \u043f\u043e\u043b\u0443\u0447\u0435\u043d\u0438\u044f", extract_order_number(notification), "\U0001f510"),
            _format_label_value("\u041d\u043e\u043c\u0435\u0440 \u0437\u0430\u043a\u0430\u0437\u0430", extract_order_reference(notification), "\U0001f9fe"),
        ]
        order_link = _format_link("\u041e\u0442\u043a\u0440\u044b\u0442\u044c \u0437\u0430\u043a\u0430\u0437", extract_order_url(notification), "\U0001f4ec")
        if order_link:
            links.append(order_link)
        if links:
            order_lines.append("\n".join(links))

        instructions = extract_order_instructions(notification)
        body = "\n".join(f"? {_escape(item)}" for item in instructions) if instructions else f"<blockquote>{_escape(choose_excerpt(notification))}</blockquote>"
        return _join_blocks([header, details, "\n".join(line for line in order_lines if line), body])

    body = f"<blockquote>{_escape(choose_excerpt(notification))}</blockquote>"
    extras = "\n".join(links) if links else None
    return _join_blocks([header, details, extras, body])


def _format_datetime(value: datetime | None) -> str:
    if value is None:
        return "Unknown time"
    if value.tzinfo is None:
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return value.astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
