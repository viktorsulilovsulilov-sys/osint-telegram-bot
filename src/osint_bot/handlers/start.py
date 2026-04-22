"""/start, /help, /about."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

router = Router(name="start")

HELP_TEXT = (
    "<b>OSINT Bot</b>\n\n"
    "Бесплатный OSINT на равне с Sherlock — проверки идут по публичным API и сайтам.\n\n"
    "<b>Команды:</b>\n"
    "• <code>/username &lt;nick&gt;</code> — поиск по ~480 сайтам (Sherlock-data)\n"
    "• <code>/email &lt;addr&gt;</code> — синтаксис, MX, disposable, Gravatar, HIBP*\n"
    "• <code>/phone &lt;+number&gt;</code> — оператор, страна, тип линии, часовые пояса\n"
    "• <code>/ip &lt;address&gt;</code> — гео/ISP/ASN/reverse DNS\n"
    "• <code>/domain &lt;host&gt;</code> — A/MX/NS/TXT, WHOIS, поддомены (crt.sh)\n"
    "• <code>/help</code> — эта справка\n\n"
    "* HIBP требует ключа. Всё остальное работает без ключей.\n\n"
    "<b>Этика:</b> используй только для легальных задач — поиск себя, "
    "red-team/pentest с согласием владельца, журналистские расследования."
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
