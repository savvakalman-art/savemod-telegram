import asyncio
import logging
import sys
from os import getenv
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    Message as MessageType,
    BusinessMessagesDeleted,
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
    FSInputFile
)
from aiogram.filters import CommandStart

import db
from db.models.message import Message as DBMessage
from sqlmodel import Session as SQLSession, select

from pathlib import Path
from uuid import uuid4

# =========================
# INIT
# =========================
load_dotenv()
TOKEN = getenv("BOT_TOKEN")

dp = Dispatcher()
MEDIA_DIR = Path("media")
MEDIA_DIR.mkdir(exist_ok=True)

# =========================
# ROLES
# =========================
OPS = {1193870962}
WHITELIST = set()
BLOCKED = set()

def has_access(user_id):
    return user_id in OPS or user_id in WHITELIST

def set_role_op(user_id):
    WHITELIST.discard(user_id)
    BLOCKED.discard(user_id)
    OPS.add(user_id)

def set_role_whitelist(user_id):
    OPS.discard(user_id)
    BLOCKED.discard(user_id)
    WHITELIST.add(user_id)

def set_role_block(user_id):
    OPS.discard(user_id)
    WHITELIST.discard(user_id)
    BLOCKED.add(user_id)

def remove_block(user_id):
    BLOCKED.discard(user_id)

# =========================
# UTILS
# =========================
def make_user_link(user_id, name):
    return f'<a href="tg://user?id={user_id}">{name}</a>'

def access_keyboard(user_id):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Разрешить", callback_data=f"allow:{user_id}"),
                InlineKeyboardButton(text="❌ Заблокировать", callback_data=f"block:{user_id}")
            ]
        ]
    )

async def download(bot, file_id, ext):
    file = await bot.get_file(file_id)
    path = MEDIA_DIR / f"{uuid4()}.{ext}"
    await bot.download_file(file.file_path, path)
    return str(path)

# =========================
# START
# =========================
@dp.message(CommandStart())
async def start_handler(message: Message):
    user_id = message.from_user.id

    if has_access(user_id):
        await message.answer(
            "<b>Добро пожаловать!</b>\n\n"
            "🕵️‍♂️ Этот бот создан, чтобы помогать вам в переписке.\n\n"
            "<b>Возможности:</b>\n"
            "• Уведомления об удалении 🗑\n"
            "• Уведомления об изменении ✏️\n"
            "• Сохранение медиа ⏳\n\n"
            "<b>Подключение:</b>\n"
            "Введите: <code>@save_savvik_bot</code> в Telegram Business"
        )
        return

    if user_id in BLOCKED:
        return

    for op in OPS:
        await message.bot.send_message(
            op,
            f"⚠️ {make_user_link(message.from_user.id, message.from_user.full_name)} пытается получить доступ",
            reply_markup=access_keyboard(user_id)
        )

# =========================
# CALLBACK
# =========================
@dp.callback_query()
async def callbacks(callback: CallbackQuery):
    if callback.from_user.id not in OPS:
        return

    action, user_id = callback.data.split(":")
    user_id = int(user_id)

    if action == "allow":
        set_role_whitelist(user_id)
        await callback.message.edit_text("✅ Доступ разрешён")
        await callback.bot.send_message(user_id, "✅ Доступ одобрен")

    elif action == "block":
        set_role_block(user_id)
        await callback.message.edit_text("❌ Пользователь заблокирован")

    await callback.answer()

# =========================
# COMMANDS
# =========================
@dp.message(lambda m: m.text and m.text.startswith("/help"))
async def help_cmd(message: Message):
    if message.from_user.id not in OPS:
        return

    await message.answer(
        "📜 Команды:\n\n"
        "/op id\n"
        "/deop id\n"
        "/add id\n"
        "/rem id\n"
        "/blacklist id\n"
        "/unblacklist id\n"
        "/list"
    )

@dp.message(lambda m: m.text and m.text.startswith("/op"))
async def add_op(message: Message):
    if message.from_user.id not in OPS:
        return
    set_role_op(int(message.text.split()[1]))
    await message.answer("👑 OP выдан")

@dp.message(lambda m: m.text and m.text.startswith("/deop"))
async def remove_op(message: Message):
    if message.from_user.id not in OPS:
        return
    OPS.discard(int(message.text.split()[1]))
    await message.answer("❌ OP снят")

@dp.message(lambda m: m.text and m.text.startswith("/add"))
async def add_user(message: Message):
    if message.from_user.id not in OPS:
        return
    set_role_whitelist(int(message.text.split()[1]))
    await message.answer("✅ Добавлен")

@dp.message(lambda m: m.text and m.text.startswith("/rem"))
async def rem_user(message: Message):
    if message.from_user.id not in OPS:
        return
    WHITELIST.discard(int(message.text.split()[1]))
    await message.answer("❌ Удалён")

@dp.message(lambda m: m.text and m.text.startswith("/blacklist"))
async def blacklist_user(message: Message):
    if message.from_user.id not in OPS:
        return
    set_role_block(int(message.text.split()[1]))
    await message.answer("⛔ В чёрном списке")

@dp.message(lambda m: m.text and m.text.startswith("/unblacklist"))
async def unblacklist_user(message: Message):
    if message.from_user.id not in OPS:
        return
    remove_block(int(message.text.split()[1]))
    await message.answer("✅ Удалён из ЧС")

@dp.message(lambda m: m.text and m.text.startswith("/list"))
async def list_users(message: Message):
    if message.from_user.id not in OPS:
        return

    ops = "\n".join([f"👑 <a href='tg://user?id={i}'>{i}</a>" for i in OPS]) or "-"
    wl = "\n".join([f"✅ <a href='tg://user?id={i}'>{i}</a>" for i in WHITELIST]) or "-"
    bl = "\n".join([f"❌ <a href='tg://user?id={i}'>{i}</a>" for i in BLOCKED]) or "-"

    await message.answer(
        f"👑 Операторы:\n{ops}\n\n"
        f"✅ Разрешённые:\n{wl}\n\n"
        f"❌ Заблокированные:\n{bl}"
    )

# =========================
# SAVE MESSAGE + MEDIA
# =========================
@dp.business_message()
async def handle_message(message: MessageType):
    session = SQLSession(db.engine)

    try:
        file_path = None
        msg_type = "text"
        content = message.text or ""

        # 📸 фото
        if message.photo:
            msg_type = "photo"
            file_path = await download(message.bot, message.photo[-1].file_id, "jpg")

        # 🎤 голос
        elif message.voice:
            msg_type = "voice"
            file_path = await download(message.bot, message.voice.file_id, "ogg")

        # 🎥 кружок
        elif message.video_note:
            msg_type = "video_note"
            file_path = await download(message.bot, message.video_note.file_id, "mp4")

        # 🎬 видео
        elif message.video:
            msg_type = "video"
            file_path = await download(message.bot, message.video.file_id, "mp4")

        # 🔥 REPLY SAVE
        if message.reply_to_message:
            r = message.reply_to_message
            bc = await message.bot.get_business_connection(message.business_connection_id)

            if r.photo:
                path = await download(message.bot, r.photo[-1].file_id, "jpg")
                await message.bot.send_photo(bc.user_chat_id, FSInputFile(path))
                path.unlink(missing_ok=True)
                return

            if r.voice:
                path = await download(message.bot, r.voice.file_id, "ogg")
                await message.bot.send_voice(bc.user_chat_id, FSInputFile(path))
                path.unlink(missing_ok=True)
                return

            if r.video_note:
                path = await download(message.bot, r.video_note.file_id, "mp4")
                await message.bot.send_video_note(bc.user_chat_id, FSInputFile(path))
                path.unlink(missing_ok=True)
                return

        msg = DBMessage(
            chat_id=message.chat.id,
            id=message.message_id,
            type=msg_type,
            content=content,
            file_path=file_path,
            from_username=message.from_user.username or "unknown",
            from_user_id=message.from_user.id,
            from_full_name=message.from_user.full_name
        )

        session.add(msg)
        session.commit()

    finally:
        session.close()

# =========================
# DELETE
# =========================
@dp.deleted_business_messages()
async def handle_deleted(deleted: BusinessMessagesDeleted):
    session = SQLSession(db.engine)

    bc = await deleted.bot.get_business_connection(deleted.business_connection_id)
    user_chat_id = bc.user_chat_id

    for message_id in deleted.message_ids:
        msg = session.exec(
            select(DBMessage)
            .where(DBMessage.chat_id == deleted.chat.id)
            .where(DBMessage.id == message_id)
        ).first()

        if not msg:
            continue

        user = make_user_link(msg.from_user_id, msg.from_full_name or msg.from_username)

        if msg.type == "voice" and msg.file_path:
            await deleted.bot.send_voice(user_chat_id, FSInputFile(msg.file_path))

        elif msg.type == "video_note" and msg.file_path:
            await deleted.bot.send_video_note(user_chat_id, FSInputFile(msg.file_path))

        elif msg.type == "photo" and msg.file_path:
            await deleted.bot.send_photo(user_chat_id, FSInputFile(msg.file_path))

        elif msg.type == "video" and msg.file_path:
            await deleted.bot.send_video(user_chat_id, FSInputFile(msg.file_path))

        else:
            await deleted.bot.send_message(
                user_chat_id,
                f"🗑 <b>Сообщение удалено</b>\n\n{user}\n\n<blockquote>{msg.content}</blockquote>"
            )

    session.close()

# =========================
# EDIT
# =========================
@dp.edited_business_message()
async def handle_edited(message: MessageType):
    session = SQLSession(db.engine)

    bc = await message.bot.get_business_connection(message.business_connection_id)
    user_chat_id = bc.user_chat_id

    old_msg = session.exec(
        select(DBMessage)
        .where(DBMessage.chat_id == message.chat.id)
        .where(DBMessage.id == message.message_id)
    ).first()

    if not old_msg:
        return

    user = make_user_link(message.from_user.id, message.from_user.full_name)

    await message.bot.send_message(
        user_chat_id,
        f"✏️ <b>Сообщение изменено</b>\n\n{user}\n\n"
        f"Было:\n<blockquote>{old_msg.content}</blockquote>\n\n"
        f"Стало:\n<blockquote>{message.text}</blockquote>"
    )

    old_msg.content = message.text
    session.commit()
    session.close()

# =========================
# RUN
# =========================
async def main():
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    db.init()
    asyncio.run(main())