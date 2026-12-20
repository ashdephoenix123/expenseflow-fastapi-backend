import logging
import os
from contextlib import closing, contextmanager
from io import BytesIO
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, Request
from PIL import Image, ImageOps

IMAGE_TYPES = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
logger = logging.getLogger(__name__)


def avatar_key(user_id: UUID) -> str:
    return f"avatars/{user_id}/avatar.webp"


async def read_avatar(request: Request) -> tuple[str, bytes]:
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type not in IMAGE_TYPES:
        raise HTTPException(415, "Send a JPEG, PNG, or WebP image")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Avatar must be 5 MiB or smaller")
        data.extend(chunk)
    return media_type, bytes(data)


def prepare_avatar(media_type: str, data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data), formats=[IMAGE_TYPES[media_type]]) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(413, "Avatar must be 24 megapixels or smaller")
            image.thumbnail((1024, 1024))
            photo = ImageOps.exif_transpose(image).convert("RGBA")
            photo.info.clear()
            output = BytesIO()
            photo.save(output, format="WEBP", quality=85)
            return output.getvalue()
    except Image.DecompressionBombError as exc:
        raise HTTPException(413, "Avatar is too large to decode") from exc
    except (OSError, ValueError, SyntaxError, EOFError) as exc:
        raise HTTPException(422, "Image is invalid or does not match its Content-Type") from exc


@contextmanager
def avatar_storage():
    bucket = os.getenv("AVATAR_S3_BUCKET")
    if not bucket:
        raise HTTPException(503, "Avatar storage is not configured")
    try:
        with closing(boto3.client(
            "s3",
            region_name=os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION"),
            config=Config(signature_version="s3v4", connect_timeout=3, read_timeout=10,
                          retries={"total_max_attempts": 2}),
        )) as s3:
            yield s3, bucket
    except (BotoCoreError, ClientError) as exc:
        code = exc.response["Error"]["Code"] if isinstance(exc, ClientError) else type(exc).__name__
        logger.warning("S3 avatar operation failed (%s)", code)
        raise HTTPException(503, "Avatar storage is unavailable") from exc


def signed_avatar_url(s3, bucket: str, key: str) -> str:
    return s3.generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=3600
    )
