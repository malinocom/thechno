from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from slugify import slugify

from app.core.config import settings


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx"}
MAX_IMAGE_BYTES = 3 * 1024 * 1024
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024


def fa_money(value: Decimal | int | float | None) -> str:
    if value is None:
        value = 0
    try:
        n = int(value)
    except Exception:
        n = 0
    return f"{n:,}".replace(",", "٬") + " تومان"


def make_slug(text: str, fallback: str = "item") -> str:
    base = slugify(text, allow_unicode=True) or fallback
    return base[:180]


def _safe_folder(folder: str) -> str:
    cleaned = slugify(folder or "general") or "general"
    return cleaned[:80]


async def save_upload(
    file: UploadFile | None,
    folder: str = "general",
    *,
    allowed_extensions: set[str] | None = None,
    max_bytes: int | None = None,
) -> str | None:
    """Save a user upload after strict extension and size validation.

    SVG is intentionally blocked because serving user-provided SVG from the same
    origin can create XSS risk. For resumes use save_document_upload().
    """
    if not file or not file.filename:
        return None
    allowed_extensions = allowed_extensions or IMAGE_EXTENSIONS
    max_bytes = max_bytes or MAX_IMAGE_BYTES
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_extensions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="فرمت فایل مجاز نیست")
    content = await file.read()
    if len(content) > max_bytes:
        mb = max_bytes // (1024 * 1024)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"حجم فایل نباید بیشتر از {mb} مگابایت باشد")
    target_dir = settings.upload_path / _safe_folder(folder)
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{ext}"
    target = target_dir / filename
    target.write_bytes(content)
    return f"/static/uploads/{_safe_folder(folder)}/{filename}"


async def save_document_upload(file: UploadFile | None, folder: str = "documents") -> str | None:
    return await save_upload(file, folder, allowed_extensions=DOCUMENT_EXTENSIONS, max_bytes=MAX_DOCUMENT_BYTES)
