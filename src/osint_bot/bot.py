"""aiogram bot factory + middleware."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import Message, TelegramObject

from .config import Settings
from .handlers import build_router
from .utils.rate_limit import RateLimiter

logger = logging.getLogger(__name__)


class SettingsMiddleware(BaseMiddleware):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        data["settings"] = self.settings
        return await handler(event, data)


class AuthMiddleware(BaseMiddleware):
    """Restrict access to `allowed_user_ids` if configured."""

    def __init__(self, allowed: set[int]) -> None:
        self.allowed = allowed

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if (
            self.allowed
            and isinstance(event, Message)
            and event.from_user
            and event.from_user.id not in self.allowed
        ):
            await event.answer("⛔ Доступ запрещён.")
            return None
        return await handler(event, data)


class RateLimitMiddleware(BaseMiddleware):
    def __init__(self, limiter: RateLimiter) -> None:
        self.limiter = limiter

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and event.from_user and event.text and event.text.startswith("/"):
            allowed, retry = await self.limiter.check(event.from_user.id)
            if not allowed:
                await event.answer(f"⏳ Слишком часто. Попробуй через {int(retry) + 1}s.")
                return None
        return await handler(event, data)


def build_bot_and_dispatcher(settings: Settings) -> tuple[Bot, Dispatcher]:
    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    dp.message.middleware(SettingsMiddleware(settings))
    dp.message.middleware(AuthMiddleware(settings.allowed_ids))
    dp.message.middleware(RateLimitMiddleware(RateLimiter(max_requests=8, window_seconds=60)))

    dp.include_router(build_router())
    return bot, dp
