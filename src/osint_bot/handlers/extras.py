"""/bitcoin, /tg, /image handlers."""

from __future__ import annotations

from urllib.parse import quote

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ..config import Settings
from ..services.crypto_check import check_bitcoin
from ..services.telegram_profile import check_telegram
from ..utils.formatting import kv

router = Router(name="extras")


@router.message(Command("bitcoin", "btc"))
async def on_bitcoin(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/bitcoin bc1q…</code> или <code>/btc 1A1z…</code>")
        return
    addr = command.args.strip().split()[0]
    status = await message.answer(f"Запрашиваю blockstream для <code>{addr}</code>…")
    report = await check_bitcoin(addr, timeout=settings.http_timeout + 5)

    if not report.valid_format:
        await status.edit_text(f"Адрес <code>{addr}</code> не похож на BTC-адрес.")
        return
    if report.errors:
        await status.edit_text("Ошибка: " + "; ".join(report.errors))
        return

    items: list[tuple[str, object]] = [
        ("Адрес", report.address),
        ("Баланс", f"{report.balance_btc:.8f} BTC ({report.balance_sats} sat)"),
        ("Всего получено", f"{report.total_received_btc:.8f} BTC"),
        ("Транзакций", report.tx_count),
        ("Unconfirmed", f"{report.unconfirmed_sats} sat" if report.unconfirmed_sats else "0"),
        ("Первый блок", report.first_seen_height or "—"),
        (
            "Последние tx",
            "\n" + "\n".join(f"  <code>{t}</code>" for t in report.last_tx_hashes)
            if report.last_tx_hashes
            else "",
        ),
        ("Explorer", f"https://blockstream.info/address/{report.address}"),
    ]
    await status.edit_text(kv("Bitcoin OSINT", items), disable_web_page_preview=True)


@router.message(Command("tg", "telegram"))
async def on_tg(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/tg durov</code> (без @)")
        return
    username = command.args.strip().split()[0]
    status = await message.answer(f"Парсю t.me/{username}…")
    report = await check_telegram(username, timeout=settings.http_timeout)
    if not report.exists:
        await status.edit_text(
            f"Публичный профиль <code>{username}</code> не найден или скрыт."
            + (f"\nОшибки: {'; '.join(report.errors)}" if report.errors else "")
        )
        return
    items: list[tuple[str, object]] = [
        ("Username", f"@{report.username}"),
        ("Тип (эвристика)", report.type),
        ("Заголовок", report.title),
        ("Описание", report.description),
        ("Подписчики/статус", report.extra),
        ("URL", report.url),
        ("Картинка", report.image),
    ]
    await status.edit_text(kv("Telegram profile", items), disable_web_page_preview=True)


@router.message(Command("image", "img"))
async def on_image_cmd(message: Message) -> None:
    await message.answer(
        "Пришли мне <b>фото</b> как вложение — я верну ссылки для reverse image search "
        "(Google Lens, Yandex, TinEye, Bing)."
    )


@router.message(F.photo)
async def on_image(message: Message, settings: Settings) -> None:
    if not message.photo:
        return
    photo = message.photo[-1]
    bot = message.bot
    if bot is None:
        return
    file = await bot.get_file(photo.file_id)
    file_path = file.file_path or ""
    direct = f"https://api.telegram.org/file/bot{bot.token}/{file_path}"
    enc = quote(direct, safe="")
    links = [
        ("Google Lens", f"https://lens.google.com/uploadbyurl?url={enc}"),
        ("Yandex Images", f"https://yandex.com/images/search?rpt=imageview&url={enc}"),
        ("TinEye", f"https://tineye.com/search/?url={enc}"),
        ("Bing Visual", f"https://www.bing.com/images/search?view=detailv2&iss=sbi&q=imgurl:{enc}"),
    ]
    body = "\n".join(f'• <a href="{url}">{name}</a>' for name, url in links)
    await message.answer(
        "<b>Reverse image search:</b>\n" + body
        + "\n\n⚠️ Ссылка на файл содержит временный токен Telegram, через ~1 час может перестать работать.",
        disable_web_page_preview=True,
    )
