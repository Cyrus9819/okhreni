"""Immutable product images. Only freshly encoded pixels reach storage."""

from contextlib import closing
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from secrets import token_hex
from threading import BoundedSemaphore
from typing import Protocol
from urllib.parse import urlsplit

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException
from PIL import Image, ImageOps

from app.core.config import settings

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000
FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
# Bound concurrent decoder and encoder memory per worker.
_decoder = BoundedSemaphore(2)


class Storage(Protocol):
    def put(self, name: str, data: bytes) -> None: ...
    def get(self, name: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root: Path):
        self.root = root

    def put(self, name: str, data: bytes) -> None:
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = self.root / name
        with path.open("xb") as output:
            try:
                output.write(data)
                output.flush()
            except OSError:
                path.unlink(missing_ok=True)
                raise

    def get(self, name: str) -> bytes:
        path = self.root / name
        if path.is_symlink():
            raise FileNotFoundError
        with path.open("rb") as source:
            return source.read(MAX_BYTES + 1)


class S3Storage:
    def __init__(self, client, bucket: str):
        self.client = client
        self.bucket = bucket

    def put(self, name: str, data: bytes) -> None:
        self.client.put_object(
            Bucket=self.bucket,
            Key="products/" + name,
            Body=data,
            ContentType="image/webp",
            IfNoneMatch="*",
        )

    def get(self, name: str) -> bytes:
        try:
            result = self.client.get_object(Bucket=self.bucket, Key="products/" + name)
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("NoSuchKey", "404"):
                raise FileNotFoundError from None
            raise
        with closing(result["Body"]) as stream:
            return stream.read(MAX_BYTES + 1)


@lru_cache(maxsize=1)
def s3_storage(bucket: str, region: str, endpoint: str):
    url = urlsplit(endpoint)
    if (
        not bucket.strip()
        or not region.strip()
        or (
            endpoint
            and (
                url.scheme != "https"
                or not url.hostname
                or url.username is not None
                or url.query
                or url.fragment
            )
        )
    ):
        raise ValueError
    client = boto3.client(
        "s3",
        region_name=region,
        endpoint_url=endpoint or None,
        config=Config(
            signature_version="s3v4",
            connect_timeout=3,
            read_timeout=8,
            retries={"total_max_attempts": 2},
        ),
    )
    return S3Storage(client, bucket)


def storage() -> Storage:
    if settings.media_storage == "s3":
        return s3_storage(
            settings.media_bucket, settings.media_region, settings.media_endpoint
        )
    if settings.app_env == "production" or not settings.media_directory.strip():
        raise ValueError
    return LocalStorage(Path(settings.media_directory))


def encode(data: bytes, mime: str) -> bytes:
    fmt = FORMATS[mime]
    try:
        with Image.open(BytesIO(data), formats=[fmt]) as image:
            if image.width * image.height > MAX_PIXELS or getattr(
                image, "is_animated", False
            ):
                raise ValueError
            image.verify()
        with Image.open(BytesIO(data), formats=[fmt]) as image:
            image.load()
            ImageOps.exif_transpose(image, in_place=True)
            pixels = image.convert("RGBA" if image.has_transparency_data else "RGB")
            pixels.info.clear()
            output = BytesIO()
            pixels.save(output, "WEBP", quality=88)
    except (
        Image.DecompressionBombError,
        OSError,
        SyntaxError,
        ValueError,
        OverflowError,
        EOFError,
    ):
        raise HTTPException(
            422, "Invalid image. Use a single JPEG, PNG or WebP up to 16 megapixels."
        ) from None
    if output.tell() > MAX_BYTES:
        raise HTTPException(413, "Processed image exceeds 5 MiB. Resize the photo.")
    return output.getvalue()


def store_image(data: bytes, mime: str) -> str:
    with _decoder:
        clean = encode(data, mime)
    name = token_hex(16) + ".webp"
    try:
        storage().put(name, clean)
    except (BotoCoreError, ClientError, OSError, ValueError):
        raise HTTPException(
            503, "Image storage unavailable. Check media configuration."
        ) from None
    return "/media/" + name


def read_image(name: str) -> bytes:
    try:
        data = storage().get(name)
        if len(data) > MAX_BYTES or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
            raise ValueError
        return data
    except FileNotFoundError:
        raise HTTPException(404, "Image unavailable") from None
    except (BotoCoreError, ClientError, OSError, ValueError):
        raise HTTPException(
            503, "Image storage unavailable. Check media configuration."
        ) from None
