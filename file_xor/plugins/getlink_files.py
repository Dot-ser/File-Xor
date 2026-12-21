from pyrogram import filters
from pyrogram.types import Message, InlineKeyboardMarkup
import logging
from mimetypes import guess_type
from pathlib import PurePath
from secrets import token_hex

from file_xor import roxe
from config import TgConfig, ServerConfig, BotInfoConfig
from file_xor.lang import msg_translate, lang
from file_xor.lib.url_utils import normalize_base_url, is_valid_http_url
from file_xor.lib.button_builder import build_button_row
from file_xor.lib.isVerify import isPrivate, isBanned


@roxe.on_message(
    filters.private
    & (filters.document | filters.video | filters.video_note | filters.audio | filters.voice | filters.photo)
)
@isPrivate
@isBanned
async def handle_user_file(_, msg: Message):
    sender_id = msg.from_user.id

    media = next(
        (getattr(msg, field, None) for field in
         ("document", "video", "video_note", "audio", "voice", "photo")
         if getattr(msg, field, None)),
        None,
    )
    file_size = getattr(media, "file_size", 0) or 0
    max_size = ServerConfig.MAX_FILE_SIZE * 1024 * 1024
    if max_size > 0 and file_size > max_size:
        return await msg.reply(
            f"❌ This file is too large. Maximum allowed size is {ServerConfig.MAX_FILE_SIZE} MB."
        )

    secret_code = token_hex(max(1, ServerConfig.GEN_SECRET_KEY_LENGTH))

    try:
        file = await msg.copy(
            chat_id=TgConfig.FILEDB_CHANNEL,
            caption=f"||sender_id={sender_id},\n secret_code={secret_code}||"
        )
    except Exception:
        logging.exception("Failed to store uploaded file for user %s", sender_id)
        return await msg.reply("❌ Failed to store file. Please try again later.")

    file_id = file.id
    base = normalize_base_url(ServerConfig.get_domain_url())

    dl_link = f"{base}/dl/{file_id}?code={secret_code}" if base else ""
    stream_link = f"{base}/stream/{file_id}?code={secret_code}" if base else ""

    original_name = getattr(media, "file_name", None) or ""
    mime_type = (getattr(media, "mime_type", None) or "").lower()
    guessed_mime = (guess_type(original_name)[0] or "").lower()
    is_video = bool(
        msg.video
        or mime_type.startswith("video/")
        or guessed_mime.startswith("video/")
        or PurePath(original_name).suffix.lower() in {
            ".mkv", ".mp4", ".m4v", ".mov", ".avi", ".webm", ".mpeg", ".mpg", ".ts"
        }
    )

    if is_video:
        template = msg_translate(lang, "MediaLinksText")
        text = template % {"dl_link": dl_link, "stream_link": stream_link}
        buttons = [
            build_button_row([
                ("🔗 Download", dl_link if is_valid_http_url(dl_link) else ""),
                ("▶️ Stream", stream_link if is_valid_http_url(stream_link) else ""),
            ]),
            build_button_row([("❌ Revoke", f"rm_{file_id}_{secret_code}")]),
        ]
    else:
        template = msg_translate(lang, "FileLinksText")
        text = template % {"dl_link": dl_link}
        buttons = [
            build_button_row([("🔗 Download", dl_link if is_valid_http_url(dl_link) else "")]),
            build_button_row([("❌ Revoke", f"rm_{file_id}_{secret_code}")]),
        ]

    if not base:
        text += "\n\n⚠️ Set DOMAIN_URL (or configure a public host URL) to enable clickable links."

    try:
        await msg.reply(
            text=text,
            quote=True,
            reply_markup=InlineKeyboardMarkup(buttons),
        )
    except Exception as exc:
        logging.exception("Failed to send link buttons for stored file %s", file_id)
        if "BUTTON_URL_INVALID" in str(exc) or "ButtonUrlInvalid" in str(exc):
            fallback_text = text + "\n\nDownload: " + (dl_link or "URL not configured")
            if is_video:
                fallback_text += "\nStream: " + (stream_link or "URL not configured")
            await msg.reply(fallback_text, quote=True)
        else:
            raise
