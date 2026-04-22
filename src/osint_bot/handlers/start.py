"""/start, /help, /about."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

router = Router(name="start")

HELP_TEXT = (
    "<b>OSINT Bot</b>\n\n"
    "Бесплатный OSINT на равне (и шире) со Sherlock — работает по публичным API и сайтам.\n\n"
    "<b>Команды:</b>\n"
    "• <code>/username &lt;nick&gt;</code> — поиск по ~480 сайтам (прогресс-бар)\n"
    "• <code>/uvariants &lt;nick&gt;</code> — то же + вариации (nick, nick1, _nick…)\n"
    "• <code>/email &lt;addr&gt;</code> — MX, SPF/DMARC/DKIM, Gravatar, WHOIS домена, HIBP*\n"
    "• <code>/phone &lt;+number&gt;</code> — страна, оператор, тип линии, таймзоны\n"
    "• <code>/ip &lt;address&gt;</code> — гео, ISP, ASN, Shodan InternetDB (порты+CVE), Tor exit, AbuseIPDB*\n"
    "• <code>/domain &lt;host&gt;</code> — DNS, WHOIS, поддомены, SSL, security headers, технологии, Wayback\n"
    "• <code>/bitcoin &lt;addr&gt;</code> — баланс и транзакции (blockstream.info)\n"
    "• <code>/tg &lt;username&gt;</code> — публичный профиль Telegram (t.me/&lt;name&gt;)\n"
    "• <code>/image</code> — пришли фото, получишь ссылки на reverse image search\n"
    "• <code>/help</code> — эта справка\n\n"
    "<i>*</i> Отмеченные звёздочкой используют опциональный API-ключ. Без ключа всё работает, "
    "эти разделы просто пропускаются.\n\n"
    "<b>Этика:</b> только для легальных задач — поиск себя, red-team/pentest с согласием владельца, "
    "журналистские расследования, проверка своих утечек."
)


@router.message(CommandStart())
async def on_start(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("help"))
async def on_help(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("about"))
async def on_about(message: Message) -> None:
    await message.answer(
        "OSINT Telegram Bot · open-source · MIT\n"
        "Uses the Sherlock site list (MIT) and free public APIs."
    )
