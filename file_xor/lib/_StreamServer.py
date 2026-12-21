from datetime import datetime
from mimetypes import guess_type

from pyrogram.types import Message
from file_xor import roxe
from config import TgConfig
from file_xor.StreamServer.WebErrorHandling import abort


async def get_message(message_id: int) -> Message | None:
    try:
        message = await roxe.get_messages(
            TgConfig.FILEDB_CHANNEL,
            message_ids=message_id,
        )
        return None if not message or message.empty else message
    except Exception:
        # A Telegram/API failure is not the same as a missing message.
        # Let the web error handler report a server-side failure rather than
        # silently disguising connectivity or permission errors as 404s.
        raise


async def send_message(msg: Message, send_to: int = TgConfig.FILEDB_CHANNEL) -> Message:
    return await roxe.send_message(entity=send_to, message=msg)


def get_file_properties(msg: Message):
    media_fields = ("document", "video", "audio", "voice", "photo", "video_note")
    media = None
    file_type = None

    for attribute in media_fields:
        candidate = getattr(msg, attribute, None)
        if candidate:
            media = candidate
            file_type = attribute
            break

    if media is None:
        abort(400, "Unknown file type.")

    file_name = getattr(media, "file_name", None)
    file_size = int(getattr(media, "file_size", 0) or 0)

    if not file_name:
        file_format = {
            "document": "bin",
            "video": "mp4",
            "audio": "mp3",
            "voice": "ogg",
            "photo": "jpg",
            "video_note": "mp4",
        }.get(file_type, "bin")
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        file_name = f"{file_type}-{timestamp}.{file_format}"

    # Prefer extension-based detection when possible; Telegram's MIME metadata
    # is a useful fallback for files with unknown or missing extensions.
    mime_type = guess_type(file_name)[0]
    if not mime_type:
        mime_type = getattr(media, "mime_type", None)
    mime_type = mime_type or "application/octet-stream"

    return file_name, file_size, mime_type
