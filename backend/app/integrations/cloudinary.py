from __future__ import annotations

import hashlib
from pathlib import Path
import time
import uuid
from typing import Any

import httpx

from app.core.circuit_breaker import circuits
from app.core.config import settings

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/avif"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/webm", "video/quicktime"}
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_VIDEO_BYTES = 80 * 1024 * 1024


def is_cloudinary_configured() -> bool:
    return bool(
        settings.CLOUDINARY_CLOUD_NAME
        and settings.CLOUDINARY_API_KEY
        and settings.CLOUDINARY_API_SECRET
    )


def sign_cloudinary_upload(folder: str = "vael-sarees", resource_type: str = "auto") -> dict[str, Any]:
    timestamp = int(time.time())
    params = f"folder={folder}&timestamp={timestamp}{settings.CLOUDINARY_API_SECRET}"
    signature = hashlib.sha1(params.encode("utf-8")).hexdigest()
    return {
        "cloud_name": settings.CLOUDINARY_CLOUD_NAME,
        "api_key": settings.CLOUDINARY_API_KEY,
        "timestamp": timestamp,
        "folder": folder,
        "resource_type": resource_type,
        "signature": signature,
    }


def upload_media_asset(
    *,
    filename: str,
    content: bytes,
    content_type: str,
) -> tuple[str, str | None, str]:
    """Save an image or video to Cloudinary (if configured) or local uploads/ storage."""
    if content_type in ALLOWED_VIDEO_TYPES:
        media_type = "video"
        if len(content) > MAX_VIDEO_BYTES:
            raise ValueError("Video exceeds 80 MB limit")
    elif content_type in ALLOWED_IMAGE_TYPES:
        media_type = "image"
        if len(content) > MAX_IMAGE_BYTES:
            raise ValueError("Image exceeds 15 MB limit")
    else:
        raise ValueError(f"Unsupported media content type: {content_type}")

    if is_cloudinary_configured():
        def _upload() -> tuple[str, str | None, str]:
            signed = sign_cloudinary_upload(resource_type="video" if media_type == "video" else "image")
            endpoint = (
                f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/"
                f"{'video' if media_type == 'video' else 'image'}/upload"
            )
            res = httpx.post(
                endpoint,
                data={
                    "api_key": signed["api_key"],
                    "timestamp": str(signed["timestamp"]),
                    "folder": signed["folder"],
                    "signature": signed["signature"],
                },
                files={"file": (filename, content, content_type)},
                timeout=30.0,
            )
            res.raise_for_status()
            body = res.json()
            return body["secure_url"], body.get("public_id"), media_type

        return circuits.get("cloudinary").call(_upload)

    if settings.APP_ENV == "production":
        raise ValueError(
            "Configure CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET for production media storage."
        )

    upload_root = Path(settings.MEDIA_UPLOAD_DIR)
    upload_root.mkdir(parents=True, exist_ok=True)
    ext = Path(filename).suffix.lower() or (".mp4" if media_type == "video" else ".jpg")
    unique_name = f"{uuid.uuid4().hex}{ext}"
    target = upload_root / unique_name
    target.write_bytes(content)
    return f"/uploads/{unique_name}", f"local:{unique_name}", media_type


def delete_local_media_if_applicable(public_id: str | None, media_type: str = "image") -> None:
    if not public_id:
        return
    if public_id.startswith("local:"):
        filename = public_id.removeprefix("local:")
        candidate = Path(settings.MEDIA_UPLOAD_DIR) / filename
        if candidate.is_file():
            candidate.unlink(missing_ok=True)
        return
    if is_cloudinary_configured():
        timestamp = int(time.time())
        params = f"public_id={public_id}&timestamp={timestamp}{settings.CLOUDINARY_API_SECRET}"
        signature = hashlib.sha1(params.encode("utf-8")).hexdigest()
        endpoint = (
            f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/"
            f"{'video' if media_type == 'video' else 'image'}/destroy"
        )
        try:
            httpx.post(
                endpoint,
                data={
                    "public_id": public_id,
                    "api_key": settings.CLOUDINARY_API_KEY,
                    "timestamp": str(timestamp),
                    "signature": signature,
                },
                timeout=15.0,
            )
        except Exception:
            pass
