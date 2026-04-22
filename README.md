# OSINT Telegram Bot

[![CI](https://github.com/viktorsulilovsulilov-sys/osint-telegram-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/viktorsulilovsulilov-sys/osint-telegram-bot/actions/workflows/ci.yml)

Telegram-бот для OSINT-разведки, построенный на **бесплатных** публичных API и
источниках. По функционалу ставит целью быть на равне со [Sherlock](https://github.com/sherlock-project/sherlock)
и расширяет его проверками email, телефона, IP и домена.

## Возможности

| Команда                     | Что делает                                                                         | Нужен ключ?   |
|-----------------------------|-------------------------------------------------------------------------------------|---------------|
| `/username <nick>`          | Параллельно проверяет ~480 сайтов (список из Sherlock `data.json`)                  | нет           |
| `/email <addr>`             | Синтаксис + MX-записи + disposable-check + Gravatar + HaveIBeenPwned*               | HIBP опц.     |
| `/phone <+number>`          | Страна, регион, оператор, тип линии, часовые пояса (`phonenumbers`) + NumVerify*    | NumVerify опц.|
| `/ip <addr>`                | Гео, ISP, ASN, reverse DNS, признаки прокси/хостинга (ip-api.com)                   | нет           |
| `/domain <host>`            | A/MX/NS/TXT, WHOIS, subdomain-enum через crt.sh (certificate transparency)          | нет           |

`*` — опционально. Без ключа команда всё равно работает, просто эта часть пропускается.

## Источники данных

- [Sherlock Project `data.json`](https://github.com/sherlock-project/sherlock) — MIT
- [ip-api.com](https://ip-api.com/) — бесплатный тир, без ключа
- [crt.sh](https://crt.sh/) — публичный certificate transparency
- [Gravatar](https://gravatar.com/) — бесплатно
- [phonenumbers](https://github.com/daviddrysdale/python-phonenumbers) — офлайн-база Google libphonenumber
- Опционально: [NumVerify](https://numverify.com/) (free 100/мес), [HaveIBeenPwned](https://haveibeenpwned.com/API/v3)

## Быстрый старт

```bash
git clone https://github.com/viktorsulilovsulilov-sys/osint-telegram-bot.git
cd osint-telegram-bot
cp .env.example .env
# отредактируй .env — как минимум TELEGRAM_BOT_TOKEN от @BotFather

python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m osint_bot
```

Или через Docker:

```bash
cp .env.example .env && nano .env
docker compose up -d --build
```

## Конфигурация

Все переменные — в `.env.example`. Обязательна только `TELEGRAM_BOT_TOKEN`.

- `ALLOWED_USER_IDS` — CSV Telegram ID; если пусто, бот отвечает всем.
- `USERNAME_CONCURRENCY`, `HTTP_TIMEOUT`, `INLINE_RESULT_LIMIT` — тонкая настройка.
- `NUMVERIFY_API_KEY`, `HIBP_API_KEY` — опциональные ключи.

## Разработка

```bash
pip install -e ".[dev]"
ruff check .
mypy src
pytest -q
```

## Этика и право

Инструмент предназначен для **легальных** OSINT-задач: поиск себя, red-team/pentest
с согласия владельца, журналистские расследования, проверка утечек своих аккаунтов.
Не используй для преследования, сталкинга или доксинга — это нарушение законов
большинства стран и правил Telegram.

## Лицензия

MIT. Список сайтов для username-поиска взят из проекта Sherlock (MIT), см. их
[LICENSE](https://github.com/sherlock-project/sherlock/blob/master/LICENSE).
