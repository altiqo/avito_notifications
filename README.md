# Уведомления из Gmail Avito в Telegram

Этот сервис запускается на сервере, читает Gmail через IMAP, ищет новые письма от Avito, формирует короткое текстовое описание и пересылает его в чат Telegram-бота.

## Что делает сервис

- подключается к Gmail с помощью пароля приложения
- опрашивает почтовый ящик каждые `POLL_INTERVAL_SECONDS`
- распознаёт реальные шаблоны писем Avito, включая `messages@avito.ru`, `delivery@avito.ru` и `X-Notification-ID`
- формирует компактный текст уведомления для новых сообщений в чате и новых заказов
- отправляет результат в Telegram
- запоминает уже обработанные письма, чтобы избежать дублей после перезапуска

## Структура проекта

- `main.py` — точка входа
- `avito_notifier/` — код приложения
- `tests/` — небольшие тесты парсера
- `deploy/avito-notifier.service` — пример юнита `systemd` для виртуальной машины в Yandex Cloud

## Локальная настройка

1. Установите Python 3.11+.
2. Создайте виртуальное окружение.
3. Установите зависимости:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

В Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

4. Создайте файл `.env` на основе `.env.example`.

Обязательные переменные:

- `GMAIL_EMAIL` — ваш адрес Gmail
- `GMAIL_APP_PASSWORD` — пароль приложения Google
- `TELEGRAM_BOT_TOKEN` — токен от BotFather
- `TELEGRAM_CHAT_ID` — идентификатор вашего личного чата или группы

## Настройка Telegram

1. Создайте бота через `@BotFather`.
2. Отправьте любое сообщение своему боту из Telegram-аккаунта, который должен получать уведомления.
3. Откройте в браузере этот URL, подставив токен:

```text
https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getUpdates
```

4. Найдите `chat.id` в ответе и вставьте его в `TELEGRAM_CHAT_ID`.

Если вы хотите отправлять уведомления в группу:

1. Добавьте бота в группу.
2. Отправьте сообщение в этой группе.
3. Снова вызовите `getUpdates` и используйте отрицательный `chat.id` группы.

## Настройка Gmail

Для Gmail на сервере самый простой и стабильный вариант — IMAP + пароль приложения:

1. Включите двухэтапную аутентификацию в аккаунте Google.
2. Создайте пароль приложения для Mail.
3. Убедитесь, что IMAP включён в настройках Gmail.

Прямая ссылка на страницу паролей приложений:

```text
https://myaccount.google.com/apppasswords
```

## Запуск

```bash
python main.py
```

## Деплой на виртуальную машину в Yandex Cloud

1. Создайте Linux VM в Yandex Cloud.
2. Скопируйте проект в `/opt/avito_notifications`.
3. Создайте виртуальное окружение и установите зависимости.
4. Поместите production-файл `.env` в `/opt/avito_notifications/.env`.
5. Скопируйте `deploy/avito-notifier.service` в `/etc/systemd/system/avito-notifier.service`.
6. При необходимости измените `User`, `WorkingDirectory` и `ExecStart` в unit-файле.
7. Включите и запустите сервис:

```bash
sudo systemctl daemon-reload
sudo systemctl enable avito-notifier
sudo systemctl start avito-notifier
sudo systemctl status avito-notifier
```

## Примечания

- Фильтр по умолчанию: `AVITO_SENDER_FILTER=avito`.
- Состояние хранится в `data/state.json`.
- Уведомления в Telegram включают прямые ссылки на Avito, если их удаётся извлечь из письма.
- Если вы хотите настроить форматирование сообщений, отредактируйте `avito_notifier/parser.py`.
