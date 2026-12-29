import asyncio
import sys
import csv
import io
import os
import secrets
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest, TelegramAPIError
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message

if sys.version_info < (3, 11):
    from async_timeout import timeout
else:
    from asyncio import timeout

ADMIN = 6075131517
dp = Dispatcher()
slots = asyncio.Semaphore(2)
stats = Counter()
paused = False
emoji = os.getenv("EMOJI_ID", "")
icon = f'<tg-emoji emoji-id="{emoji}">⚡</tg-emoji>' if emoji.isdecimal() else "⚡"


@dataclass
class Session:
    menu: Message
    key: str = field(default_factory=lambda: secrets.token_hex(6))
    stage: str = "names"
    titles: dict = field(default_factory=dict)
    files: list = field(default_factory=list)
    touched: float = field(default_factory=time.monotonic)


sessions: dict[int, Session] = {}


def keyboard(key, *items):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=label, callback_data=f"{key}:{action}")]
        for label, action in items])


async def show(s, note=""):
    uid = s.menu.chat.id
    buttons = []
    if s.stage == "names":
        text = (f"{icon} <b>تبدیل سریع به MP4</b>\n"
                "<blockquote>فقط ویدیوی بدون قفل • هر فایل تا ۲۰ مگابایت</blockquote>\n"
                "برای تغییر نام، جدول CSV با ستون‌های <code>filename,title</code> بفرست. "
                "دیتابیس خصوصی یا لایسنس نفرست.")
        buttons.append(("🎬 ادامه با نام اصلی", "skip"))
        if uid == ADMIN:
            buttons.append(("⚙️ مدیریت", "admin"))
    elif s.stage == "admin":
        status = "بسته" if paused else "باز"
        text = (f"<b>مدیریت • پذیرش {status}</b>\nنشست‌ها {len(sessions)}\n"
                f"موفق {stats['ok']}  |  ناموفق {stats['failed']}")
        buttons = [("🔄 تازه‌سازی", "refresh"),
                   ("باز کردن" if paused else "توقف پذیرش", "open" if paused else "close"),
                   ("🔙 بازگشت", "home")]
    elif s.stage == "choose":
        text = f"{icon} <b>چند فایل می‌فرستی؟</b>"
        buttons = [("🎬 یک فایل", "one"), ("📁 چند فایل", "many"), ("🔙 بازگشت", "home")]
    elif s.stage in ("one", "many"):
        text = ("<b>یک ویدیو بفرست.</b>" if s.stage == "one" else
                f"<b>📁 دریافت گروهی • {len(s.files)} از ۲۰</b>\nهمهٔ پارت‌ها را بفرست و در پایان /end را بزن.")
        buttons = [("🔙 بازگشت و پاک کردن صف" if s.files else "🔙 بازگشت", "back"), ("✖️ لغو", "home")]
    elif s.stage == "busy":
        text = f"{icon} <b>در صف تبدیل</b> • {len(s.files)} فایل"
    else:
        text = "<b>پایان پردازش</b>"
        buttons = [("🔄 شروع دوباره", "home")]
    if note:
        text += "\n\n" + note
    try:
        await s.menu.edit_text(text, reply_markup=keyboard(s.key, *buttons) if buttons else None)
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise


async def remux(src, dst):
    process = await asyncio.create_subprocess_exec(
        "ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
        "-format_whitelist", "mov,matroska,mpegts,avi,flv",
        "-i", str(src), "-map", "0:v:0", "-map", "0:a?", "-c", "copy",
        "-movflags", "+faststart", "-fs", "49000000", str(dst),
        stderr=asyncio.subprocess.DEVNULL)
    try:
        if await asyncio.wait_for(process.wait(), 90) or dst.stat().st_size >= 49000000:
            raise ValueError
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


async def deliver(m, s):
    s.stage = "busy"
    success = 0
    try:
        await show(s)
        for i, (fid, name) in enumerate(s.files, 1):
            title = Path(s.titles.get(name) or name).name[:120]
            output = Path(title).stem + ".mp4"
            try:
                async with slots, timeout(240):
                    with tempfile.TemporaryDirectory() as folder:
                        src, dst = Path(folder, "input"), Path(folder, "out.mp4")
                        await m.bot.download(fid, destination=src)
                        await remux(src, dst)
                        await m.answer_document(FSInputFile(dst, filename=output),
                                                caption=f"✅ {i}/{len(s.files)} • {escape(output)}")
                success += 1
                stats["ok"] += 1
            except (TelegramAPIError, OSError, ValueError, asyncio.TimeoutError):
                stats["failed"] += 1
    finally:
        total = len(s.files)
        s.files.clear()
        s.titles.clear()
        s.stage = "done"
        s.touched = time.monotonic()
        await show(s, f"✅ موفق {success} از {total} • ناموفق {total-success}")


@dp.callback_query()
async def click(q: CallbackQuery):
    global paused
    m = q.message
    if not isinstance(m, Message) or m.chat.id != q.from_user.id:
        return await q.answer()
    uid = m.chat.id
    key, _, action = (q.data or "").partition(":")
    s = sessions.get(uid)
    if not s or s.key != key or s.menu.message_id != m.message_id:
        return await q.answer("منو منقضی شده است. /start")
    if s.stage in ("busy", "loading"):
        return await q.answer("در حال پردازش…")
    if action == "home":
        s.files.clear()
        s.titles.clear()
        s.stage = "names"
    elif action == "admin" and uid == ADMIN and s.stage == "names":
        s.stage = "admin"
    elif uid == ADMIN and s.stage == "admin" and action in ("refresh", "open", "close"):
        if action != "refresh":
            paused = action == "close"
    elif action == "back" and s.stage in ("one", "many"):
        s.files.clear()
        s.stage = "choose"
    elif paused and uid != ADMIN and s.stage == "names":
        return await q.answer("پذیرش موقتاً بسته است.", show_alert=True)
    elif action == "skip" and s.stage == "names":
        s.stage = "choose"
    elif action in ("one", "many") and s.stage == "choose":
        s.stage = action
    else:
        return await q.answer()
    s.touched = time.monotonic()
    await q.answer()
    await show(s)


@dp.message(F.chat.type == "private")
async def receive(m: Message):
    uid = m.chat.id
    cmd = (m.text or "").split("@")[0].strip()
    s = sessions.get(uid)
    if s and s.stage in ("busy", "loading"):
        return
    if cmd == "/start" or not s:
        menu = await m.answer("⚡ …")
        sessions[uid] = s = Session(menu)
        return await show(s)
    s.touched = time.monotonic()
    f = m.document or m.video
    if s.stage == "names":
        if paused and uid != ADMIN:
            return await show(s, "پذیرش موقتاً بسته است.")
        if not f or not (f.file_name or "").lower().endswith(".csv") or (f.file_size or 999999) > 100000:
            return await show(s, "جدول CSV تا ۱۰۰ کیلوبایت بفرست یا ادامه با نام اصلی را بزن.")
        s.stage = "loading"
        try:
            data = await m.bot.download(f)
            rows = csv.reader(io.StringIO(data.read().decode("utf-8-sig")), strict=True)
            if next(rows, []) != ["filename", "title"]:
                raise ValueError
            s.titles = {name: title for name, title in rows}
        except (ValueError, csv.Error, TelegramAPIError, asyncio.TimeoutError, OSError):
            s.stage = "names"
            return await show(s, "جدول خوانده نشد. سطر اول باید filename,title باشد.")
        if sessions.get(uid) is s:
            s.stage = "choose"
            await show(s)
        return
    if s.stage not in ("one", "many"):
        return await show(s)
    if cmd == "/end" and s.files:
        return await deliver(m, s)
    if not f or not 0 < (f.file_size or 0) <= 20000000:
        return await show(s, "یک ویدیوی حداکثر ۲۰ مگابایتی بفرست.")
    if len(s.files) >= 20:
        return await show(s, "ظرفیت تکمیل شد. /end")
    s.files.append((f.file_id, f.file_name or f"video-{m.message_id}"))
    if s.stage == "one":
        return await deliver(m, s)
    await show(s)


async def expire():
    while True:
        await asyncio.sleep(60)
        for uid, s in list(sessions.items()):
            if s.stage != "busy" and time.monotonic() - s.touched > 1800:
                sessions.pop(uid)


async def main():
    bot = Bot(os.environ["BOT_TOKEN"], default=DefaultBotProperties(parse_mode="HTML"))
    timer = asyncio.create_task(expire())
    try:
        await dp.start_polling(bot)
    finally:
        timer.cancel()


if __name__ == "__main__":
    asyncio.run(main())
