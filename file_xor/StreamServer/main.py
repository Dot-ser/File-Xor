from quart import Blueprint, Response, request, render_template, redirect, send_from_directory
from pathlib import Path
from math import ceil
from re import match as re_match, search as re_search, sub as re_sub
from urllib.parse import quote
from .WebErrorHandling import abort
from file_xor import roxe
from config import TgConfig, ServerConfig
from file_xor.lib.runtime_utils import save_host_url
from file_xor.lib.url_utils import normalize_base_url
from file_xor.lib._StreamServer import get_message, get_file_properties

bp = Blueprint('main', __name__)


def _valid_file_code(file, code):
    """Validate the download secret stored in the file message caption."""
    caption = getattr(file, 'caption', '') or ''
    secret_match = re_search(r'secret_code\s*=\s*([0-9a-fA-F]+)', caption)
    return bool(secret_match and code and code == secret_match.group(1))


@bp.route("/")
async def index():
    # If no DOMAIN_URL is configured, persist current host URL for fallback
    if not ServerConfig.DOMAIN_URL:
        try:
            save_host_url(request.host_url)
        except Exception:
            pass
    return await render_template('home_page.html')


@bp.route("/favicon.ico")
async def favicon():
    pkg_static_img = Path(__file__).resolve().parent / 'static' / 'img'
    return await send_from_directory(str(pkg_static_img), "favicon.ico")


@bp.route('/alive')
async def ping():
    return 'Wrking gud'


@bp.route('/dl/<int:file_id>')
async def transmit_file(file_id):
    file = await get_message(file_id) or abort(404)
    code = request.args.get('code') or abort(401)

    if not _valid_file_code(file, code):
        abort(403)

    file_name, file_size, mime_type = get_file_properties(file)
    range_header = request.headers.get('Range')

    if file_size <= 0:
        abort(416, 'Requested range not satisfiable')

    start = 0
    end = file_size - 1
    status_code = 200

    if range_header:
        # Support one byte range. Reject malformed and multipart ranges.
        range_match = re_match(r'^bytes=(\d*)-(\d*)$', range_header.strip())
        if not range_match or (not range_match.group(1) and not range_match.group(2)):
            abort(416, 'Invalid or unsupported byte range')

        first, last = range_match.groups()
        if first:
            start = int(first)
            end = int(last) if last else file_size - 1
        else:
            # Suffix range: bytes=-N
            suffix_length = int(last)
            if suffix_length <= 0:
                abort(416, 'Requested range not satisfiable')
            start = max(file_size - suffix_length, 0)

        if start >= file_size or start > end:
            abort(416, 'Requested range not satisfiable')

        end = min(end, file_size - 1)
        status_code = 206

    chunk_size = max(1, ServerConfig.CHUNK_SIZE) * 1024 * 1024
    offset_chunks = start // chunk_size
    content_length = end - start + 1
    chunks_to_stream = ceil((start % chunk_size + content_length) / chunk_size)

    # Quote the fallback filename and provide filename* for Unicode names.
    fallback_name = re_sub(r'[^A-Za-z0-9._-]', '_', file_name) or 'download'
    content_disposition = (
        f'attachment; filename="{fallback_name}"; '
        f"filename*=UTF-8''{quote(file_name, safe='')}"
    )
    headers = {
        'Content-Type': mime_type,
        'Content-Disposition': content_disposition,
        'Accept-Ranges': 'bytes',
        'Content-Length': str(content_length),
    }
    if status_code == 206:
        headers['Content-Range'] = f'bytes {start}-{end}/{file_size}'

    async def file_stream():
        bytes_streamed = 0
        chunk_index = 0
        async for chunk in roxe.stream_media(
            file,
            offset=offset_chunks,
            limit=chunks_to_stream,
        ):
            if chunk_index == 0:
                trim_start = start % chunk_size
                if trim_start:
                    chunk = chunk[trim_start:]

            remaining_bytes = content_length - bytes_streamed
            if remaining_bytes <= 0:
                break

            if len(chunk) > remaining_bytes:
                chunk = chunk[:remaining_bytes]

            if chunk:
                yield chunk
                bytes_streamed += len(chunk)
            chunk_index += 1

    return Response(file_stream(), headers=headers, status=status_code)


@bp.route('/stream/<int:file_id>')
async def stream_file(file_id):
    file = await get_message(file_id) or abort(404)
    code = request.args.get('code') or abort(401)

    if not _valid_file_code(file, code):
        abort(403)

    file_name, file_size, mime_type = get_file_properties(file)
    base = normalize_base_url(ServerConfig.get_domain_url())
    return await render_template(
        'stream_file.html',
        mediaLink=f'{base}/dl/{file_id}?code={quote(code, safe="")}',
        file_name=file_name,
        file_size=file_size,
        mime_type=mime_type,
    )
