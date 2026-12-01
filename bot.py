import asyncio
import os
import re
import subprocess
from pathlib import Path
from secrets import token_hex
from time import monotonic

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

import esp_control
import system_control


def is_owner(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    chat = update.effective_chat
    return bool(
        user and chat and chat.type == "private" and user.id == context.bot_data["owner_id"]
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if is_owner(update, context):
        report = await asyncio.to_thread(system_control.get_status)
        for start in range(0, len(report), 4000):
            await update.effective_message.reply_text(report[start:start + 4000])


async def esp_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if is_owner(update, context):
        command = update.effective_message.text.split(maxsplit=1)[0].split("@")[0][1:].lower()
        answer = await asyncio.to_thread(
            esp_control.send_command, context.bot_data["esp_ip"], command
        )
        await update.effective_message.reply_text(answer)


async def ask_shutdown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update, context):
        return

    nonce = token_hex(8)
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("Tak", callback_data=f"shutdown:{nonce}:yes"),
        InlineKeyboardButton("Nie", callback_data=f"shutdown:{nonce}:no"),
    ]])
    message = await update.effective_message.reply_text(
        "Wyłączyć komputer? Potwierdzenie jest ważne przez 60 sekund.",
        reply_markup=keyboard,
    )
    context.user_data["shutdown"] = (nonce, message.message_id, monotonic() + 60)


async def confirm_shutdown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_owner(update, context):
        return

    query = update.callback_query
    _, nonce, answer = query.data.split(":")
    pending = context.user_data.get("shutdown")
    if (
        not pending
        or not query.message
        or pending[:2] != (nonce, query.message.message_id)
        or pending[2] <= monotonic()
    ):
        await query.answer("To potwierdzenie wygasło.", show_alert=True)
        return

    del context.user_data["shutdown"]
    await query.answer()
    if answer == "no":
        await query.edit_message_text("Anulowano wyłączenie.")
        return

    await query.edit_message_text("Wysyłam polecenie wyłączenia komputera.")
    try:
        await asyncio.to_thread(system_control.shutdown)
    except RuntimeError as error:
        await query.edit_message_text(str(error))
    except (OSError, subprocess.SubprocessError):
        await query.edit_message_text(
            "Polecenie wyłączenia nie zakończyło się poprawnie. "
            "Sprawdź uprawnienia konta uruchamiającego bota."
        )


def main() -> None:
    load_dotenv(Path(__file__).with_name(".env"))
    try:
        token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
        owner_id = int(os.environ["TELEGRAM_USER_ID"])
        esp_ip = esp_control.validate_ip(os.environ["ESP32_IP"].strip())
        if not token or owner_id <= 0:
            raise ValueError
    except (KeyError, ValueError):
        raise SystemExit(
            "Uzupełnij .env: TELEGRAM_BOT_TOKEN, dodatnie TELEGRAM_USER_ID "
            "oraz prywatny adres IPv4 w ESP32_IP."
        ) from None

    app = Application.builder().token(token).concurrent_updates(False).build()
    app.bot_data.update(owner_id=owner_id, esp_ip=esp_ip)
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("wylacz", ask_shutdown))
    app.add_handler(CommandHandler(esp_control.COMMANDS.keys(), esp_command))
    app.add_handler(CallbackQueryHandler(
        confirm_shutdown, pattern=re.compile(r"^shutdown:[0-9a-f]{16}:(yes|no)$")
    ))
    app.run_polling(allowed_updates=["message", "callback_query"], drop_pending_updates=True)


if __name__ == "__main__":
    main()
