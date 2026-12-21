from pyrogram import Client, filters
from pyrogram.types import Message

from file_xor import roxe
from config import BotInfoConfig
from file_xor.database.Usr_detailBan_db import db, ensure_db_ready
from file_xor.lang import msg_translate, lang


def _parse_user_id(message: Message):
    if len(message.command) < 2:
        return None
    try:
        user_id = int(message.command[1])
    except (TypeError, ValueError):
        return None
    return user_id if user_id > 0 else None


@roxe.on_message(filters.command("ban") & filters.user(BotInfoConfig.SUDO))
async def ban_user(client: Client, message: Message):
    await ensure_db_ready()
    user_id = _parse_user_id(message)
    if user_id is None:
        return await message.reply("Usage: `/ban <user_id> [reason]`", quote=True)

    reason = " ".join(message.command[2:]) if len(message.command) > 2 else None
    await db.add_ban(user_id, reason)
    template = msg_translate(lang, "BanNotification")
    await message.reply(template.format(user_id=user_id, reason=reason or "No reason"))


@roxe.on_message(filters.command("unban") & filters.user(BotInfoConfig.SUDO))
async def unban_user(client: Client, message: Message):
    await ensure_db_ready()
    user_id = _parse_user_id(message)
    if user_id is None:
        return await message.reply("Usage: `/unban <user_id>`", quote=True)

    await db.remove_ban(user_id)
    await message.reply(msg_translate(lang, "UnbanNotification").format(user_id=user_id))


@roxe.on_message(filters.command("viewbans") & filters.user(BotInfoConfig.SUDO))
async def view_bans(client: Client, message: Message):
    await ensure_db_ready()
    bans = await db.get_bans()
    if not bans:
        return await message.reply(msg_translate(lang, "NoBannedUsers"))

    lines = ["**Banned Users:**", ""]
    for uid, reason, timestamp in bans:
        lines.extend([
            f"**User ID:** `{uid}`",
            f"**Reason:** `{reason or 'None'}`",
            f"**At:** `{timestamp}`",
            "",
        ])
    await message.reply("\n".join(lines))
