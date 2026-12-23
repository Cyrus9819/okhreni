import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.deps import admin_user
from app.db.session import get_db
from app.services import media

router = APIRouter(tags=["product media"])


@router.post(
    "/api/admin/media",
    dependencies=[Depends(admin_user)],
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in media.FORMATS
            },
        }
    },
)
async def upload(request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    # Release the permission lookup transaction before accepting a slow body.
    await run_in_threadpool(db.rollback)
    mime = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if mime not in media.FORMATS:
        raise HTTPException(415, "Choose a JPEG, PNG or WebP image.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > media.MAX_BYTES:
            raise HTTPException(413, "Image exceeds 5 MiB.")
        data.extend(chunk)
    url = await run_in_threadpool(media.store_image, bytes(data), mime)
    return {"image_url": url}


@router.get("/media/{name}", response_class=Response)
def photo(name: str):
    if not re.fullmatch(r"[a-f0-9]{32}\.webp", name):
        raise HTTPException(404, "Image unavailable")
    return Response(
        media.read_image(name),
        media_type="image/webp",
        headers={
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "public, max-age=86400, immutable",
        },
    )
