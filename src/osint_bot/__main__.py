"""Entrypoint: `python -m osint_bot` or `osint-bot`."""

from __future__ import annotations

import asyncio
import logging

from aiogram.types import BotCommand

from .bot import build_bot_and_dispatcher
from .config import load_settings

log = logging.getLogger("osint_bot")

COMMANDS = [
    BotCommand(command="start", description="Приветствие и справка"),
    BotCommand(command="help", description="Справка по командам"),
    BotCommand(command="username", description="Поиск username по сайтам"),
    BotCommand(command="uvariants", description="Поиск username + вариации"),
    BotCommand(command="email", description="OSINT по email"),
    BotCommand(command="phone", description="OSINT по номеру телефона"),
    BotCommand(command="ip", description="OSINT по IP"),
    BotCommand(command="domain", description="OSINT по домену"),
    BotCommand(command="bitcoin", description="OSINT по BTC адресу"),
    BotCommand(command="tg", description="Telegram профиль по username"),
    BotCommand(command="image", description="Reverse image search по фото"),
    BotCommand(command="about", description="О боте"),
]


async def _run() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = load_settings()
    bot, dp = build_bot_and_dispatcher(settings)
    await bot.set_my_commands(COMMANDS)
    log.info("Bot starting…")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
