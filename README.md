# OSINT Telegram Bot

[![CI](https://github.com/viktorsulilovsulilov-sys/osint-telegram-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/viktorsulilovsulilov-sys/osint-telegram-bot/actions/workflows/ci.yml)

Telegram-бот для OSINT-разведки, построенный на **бесплатных** публичных API и
источниках. По функционалу ставит целью быть на равне со [Sherlock](https://github.com/sherlock-project/sherlock)
и расширяет его проверками email, телефона, IP и домена.

## Возможности

| Команда                     | Что делает                                                                                                   | Нужен ключ?    |
|-----------------------------|---------------------------------------------------------------------------------------------------------------|----------------|
| `/username <nick>`          | Параллельно проверяет ~480 сайтов (список из Sherlock `data.json`) с live-прогрессом                          | нет            |
| `/uvariants <nick>`         | То же + типичные вариации (nick1, _nick, the_nick, leet-замены)                                               | нет            |
| `/email <addr>`             | Синтаксис, MX, disposable, Gravatar, SPF/DMARC/DKIM, WHOIS домена, HIBP                                       | HIBP опц.      |
| `/phone <+number>`          | Страна, регион, оператор, тип линии, часовые пояса (`phonenumbers`) + NumVerify                               | NumVerify опц. |
| `/ip <addr>`                | Гео, ISP, ASN, reverse DNS, **Shodan InternetDB** (порты + CVE), **Tor exit node**, AbuseIPDB                 | AbuseIPDB опц. |
| `/domain <host>`            | DNS (A/MX/NS/TXT), WHOIS, поддомены (crt.sh), **SSL/TLS сертификат**, security headers, технологии, Wayback   | нет            |
| `/bitcoin <addr>`           | Баланс, счётчик транзакций, последние хэши через blockstream.info                                             | нет            |
| `/tg <username>`            | Публичный Telegram-профиль: заголовок, описание, тип (user/channel/bot), счётчик подписчиков                 | нет            |
| `/image`                    | Принимает фото и выдаёт ссылки на Google Lens / Yandex / TinEye / Bing reverse search                         | нет            |

`*` — опционально. Без ключа команда всё равно работает, просто эта часть пропускается.

## Источники данных

- [Sherlock Project `data.json`](https://github.com/sherlock-project/sherlock) — MIT
- [ip-api.com](https://ip-api.com/) — бесплатный тир, без ключа
- [Shodan InternetDB](https://internetdb.shodan.io/) — бесплатно, без ключа (порты + CVE по IP)
- [Tor exit list](https://check.torproject.org/torbulkexitlist) — публичный
- [crt.sh](https://crt.sh/) — публичный certificate transparency
- [Web Archive Wayback CDX](https://archive.org/help/wayback_api.php) — публичный
- [blockstream.info API](https://github.com/Blockstream/esplora/blob/master/API.md) — бесплатно, без ключа
- [Gravatar](https://gravatar.com/) — бесплатно
- [phonenumbers](https://github.com/daviddrysdale/python-phonenumbers) — офлайн-база Google libphonenumber
- Опционально: [NumVerify](https://numverify.com/), [HaveIBeenPwned](https://haveibeenpwned.com/API/v3), [AbuseIPDB](https://www.abuseipdb.com/)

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
