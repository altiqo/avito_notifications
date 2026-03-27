from datetime import datetime

from avito_notifier.models import EmailNotification
from avito_notifier.parser import (
    extract_chat_message,
    extract_listing_title,
    extract_listing_url,
    extract_order_number,
    extract_order_url,
    extract_reply_url,
    format_notification,
)


def _u(value: str) -> str:
    return bytes(value, "ascii").decode("unicode_escape")


def test_extracts_message_payload_from_html():
    html = """
    <html><body>
      <p class='intro'>Listing <a href='https://www.avito.ru/item-1'>Openwrt router</a></p>
      <p class='name'>Ivan</p>
      <p class='quote__content'>Hello, is the modem included?</p>
      <a href='https://www.avito.ru/profile/messenger/channel/abc'>????????</a>
    </body></html>
    """
    notification = EmailNotification(
        uid=1,
        message_id="1",
        subject="New message",
        sender_name="Avito",
        sender_email="messages@avito.ru",
        received_at=datetime(2026, 3, 27, 12, 0, 0),
        plain_text="",
        html_text=html,
        notification_id="messenger.single_text",
    )

    assert extract_listing_title(notification) == "Openwrt router"
    assert extract_listing_url(notification) == "https://www.avito.ru/item-1"
    assert extract_reply_url(notification) == "https://www.avito.ru/profile/messenger/channel/abc"
    assert extract_chat_message(notification) == "Hello, is the modem included?"


def test_extracts_order_number_from_html_text():
    html = """
    <html><body>
      <p>Please show passport and say ?????: 80512619643821.</p>
      <a href='https://www.avito.ru/orders/123'>??????? ? ??????</a>
    </body></html>
    """
    notification = EmailNotification(
        uid=2,
        message_id="2",
        subject="New order",
        sender_name="Avito",
        sender_email="delivery@avito.ru",
        received_at=datetime(2026, 3, 27, 12, 0, 0),
        plain_text="",
        html_text=html,
        notification_id="shopx.order.event_change_email",
    )

    assert extract_order_number(notification) == "80512619643821"
    assert extract_order_url(notification) == "https://www.avito.ru/orders/123"


def test_format_notification_uses_rich_telegram_html_for_message():
    html = """
    <html><body>
      <p class='intro'>Listing <a href='https://www.avito.ru/item-1'>Xiaomi Router</a></p>
      <p class='name'>Ivan &amp; Co</p>
      <p class='quote__content'>Hello <b>there</b> &amp; welcome</p>
      <a href='https://www.avito.ru/profile/messenger/channel/abc'>????????</a>
    </body></html>
    """
    notification = EmailNotification(
        uid=3,
        message_id="3",
        subject=_u(r"\u0412\u0430\u043c \u043f\u0440\u0438\u0448\u043b\u043e \u043d\u043e\u0432\u043e\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u0435"),
        sender_name="Avito",
        sender_email="notify@avito.ru",
        received_at=datetime(2026, 3, 27, 12, 0, 0),
        plain_text="",
        html_text=html,
        notification_id="messenger.single_text",
    )

    text = format_notification(notification)

    assert _u(r"<b>\u041d\u043e\u0432\u043e\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u0435 Avito</b>") in text
    assert _u(r"\U0001f4dd <b>\u0422\u0435\u043c\u0430:</b> \u0412\u0430\u043c \u043f\u0440\u0438\u0448\u043b\u043e \u043d\u043e\u0432\u043e\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u0435") in text
    assert _u(r"\U0001f4e6 <b>\u041e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435:</b> Xiaomi Router") in text
    assert _u(r"\U0001f64b <b>\u0410\u0432\u0442\u043e\u0440:</b> Ivan &amp; Co") in text
    assert _u(r'<a href="https://www.avito.ru/item-1">\U0001f517 \u041e\u0442\u043a\u0440\u044b\u0442\u044c \u043e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435</a>') in text
    assert _u(r'<a href="https://www.avito.ru/profile/messenger/channel/abc">\U0001f4ac \u041e\u0442\u0432\u0435\u0442\u0438\u0442\u044c \u0432 Avito</a>') in text
    assert "<blockquote>Hello there &amp; welcome</blockquote>" in text


def test_format_notification_escapes_plain_text_excerpt():
    notification = EmailNotification(
        uid=4,
        message_id="4",
        subject="Avito update",
        sender_name="Avito",
        sender_email="notify@avito.ru",
        received_at=datetime(2026, 3, 27, 12, 0, 0),
        plain_text="Line <one> & two",
        html_text="",
        notification_id="",
    )

    text = format_notification(notification)

    assert "<blockquote>Line &lt;one&gt; &amp; two</blockquote>" in text


def test_extract_chat_message_filters_avito_service_lines_from_fallback_body():
    notification = EmailNotification(
        uid=5,
        message_id="5",
        subject=_u(r"\u0412\u0430\u043c \u043f\u0440\u0438\u0448\u043b\u0438 \u043d\u043e\u0432\u044b\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u044f"),
        sender_name="Avito",
        sender_email="notify@avito.ru",
        received_at=datetime(2026, 3, 27, 12, 0, 0),
        plain_text="\n".join(
            [
                _u(r"\u041e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435"),
                "Openwrt router 4G Wi-Fi 5 Cudy TR1200",
                "Vladimir",
                _u(r"\u0417\u0434\u0440\u0430\u0432\u0441\u0442\u0432\u0443\u0439\u0442\u0435! \u0413\u0434\u0435 \u0438 \u043a\u043e\u0433\u0434\u0430 \u043c\u043e\u0436\u043d\u043e \u043f\u043e\u0441\u043c\u043e\u0442\u0440\u0435\u0442\u044c?"),
                _u(r"\u0415\u0449\u0451 2 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u044f"),
                _u(r"\u041e\u0442\u0432\u0435\u0442\u0438\u0442\u044c"),
            ]
        ),
        html_text="",
        notification_id="",
    )

    assert extract_chat_message(notification) == _u(r"\u0417\u0434\u0440\u0430\u0432\u0441\u0442\u0432\u0443\u0439\u0442\u0435! \u0413\u0434\u0435 \u0438 \u043a\u043e\u0433\u0434\u0430 \u043c\u043e\u0436\u043d\u043e \u043f\u043e\u0441\u043c\u043e\u0442\u0440\u0435\u0442\u044c?")


def test_extract_chat_message_filters_disable_notifications_tail():
    notification = EmailNotification(
        uid=6,
        message_id="6",
        subject=_u(r"\u0412\u0430\u043c \u043f\u0440\u0438\u0448\u043b\u043e \u043d\u043e\u0432\u043e\u0435 \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u0435"),
        sender_name="Avito",
        sender_email="messages@avito.ru",
        received_at=datetime(2026, 3, 27, 12, 0, 0),
        plain_text="\n".join(
            [
                _u(r"\u041e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435"),
                _u(r"Openwrt Netis N6 \u0440\u043e\u0443\u0442\u0435\u0440 \u0433\u043e\u0442\u043e\u0432 \u043a \u0438\u0441\u043f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u043d\u0438\u044e"),
                _u(r"\u0410\u0432\u0438\u0442\u043e"),
                _u(r"\u0410\u0441\u0441\u0438\u0441\u0442\u0435\u043d\u0442 \u0410\u0432\u0438\u0442\u043e \u043e\u0442\u0432\u0435\u0442\u0438\u043b: \xab\u041a \u0441\u043e\u0436\u0430\u043b\u0435\u043d\u0438\u044e, \u0442\u043e\u0432\u0430\u0440 \u0443\u0436\u0435 \u043d\u0435 \u043f\u0440\u043e\u0434\u0430\u0451\u0442\u0441\u044f\xbb \u0415\u0441\u043b\u0438 \u044d\u0442\u043e \u043d\u0435 \u0442\u0430\u043a, \u043e\u043f\u0443\u0431\u043b\u0438\u043a\u0443\u0439\u0442\u0435 \u043e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435 \u0438 \u043d\u0430\u043f\u0438\u0448\u0438\u0442\u0435 \u043f\u043e\u043a\u0443\u043f\u0430\u0442\u0435\u043b\u044e."),
                _u(r"\u041e\u0442\u0432\u0435\u0442\u0438\u0442\u044c"),
                _u(r"\u041e\u0442\u043a\u043b\u044e\u0447\u0438\u0442\u044c \u0443\u0432\u0435\u0434\u043e\u043c\u043b\u0435\u043d\u0438\u044f \u043e \u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\u044f\u0445"),
            ]
        ),
        html_text="",
        notification_id="",
    )

    assert extract_chat_message(notification) == _u(r"\u0410\u0441\u0441\u0438\u0441\u0442\u0435\u043d\u0442 \u0410\u0432\u0438\u0442\u043e \u043e\u0442\u0432\u0435\u0442\u0438\u043b: \xab\u041a \u0441\u043e\u0436\u0430\u043b\u0435\u043d\u0438\u044e, \u0442\u043e\u0432\u0430\u0440 \u0443\u0436\u0435 \u043d\u0435 \u043f\u0440\u043e\u0434\u0430\u0451\u0442\u0441\u044f\xbb \u0415\u0441\u043b\u0438 \u044d\u0442\u043e \u043d\u0435 \u0442\u0430\u043a, \u043e\u043f\u0443\u0431\u043b\u0438\u043a\u0443\u0439\u0442\u0435 \u043e\u0431\u044a\u044f\u0432\u043b\u0435\u043d\u0438\u0435 \u0438 \u043d\u0430\u043f\u0438\u0448\u0438\u0442\u0435 \u043f\u043e\u043a\u0443\u043f\u0430\u0442\u0435\u043b\u044e.")
