from datetime import datetime
from mimetypes import guess_extension, guess_type
from pathlib import PurePath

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

    file_size = int(getattr(media, "file_size", 0) or 0)
    mime_type = getattr(media, "mime_type", None)
    file_name = getattr(media, "file_name", None)

    # Infer an extension from Telegram MIME metadata when no extension exists.
    inferred_extension = guess_extension(mime_type, strict=False) if mime_type else None
    if inferred_extension:
        inferred_extension = inferred_extension.lstrip(".")

    if not file_name:
        fallback_extension = inferred_extension or {
            "document": "bin",
            "video": "mp4",
            "audio": "mp3",
            "voice": "ogg",
            "photo": "jpg",
            "video_note": "mp4",
        }.get(file_type, "bin")
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        file_name = f"{file_type}-{timestamp}.{fallback_extension}"
    elif not PurePath(file_name).suffix and inferred_extension:
        file_name = f"{file_name}.{inferred_extension}"

    mime_type = guess_type(file_name)[0] or mime_type or "application/octet-stream"

    return file_name, file_size, mime_type
