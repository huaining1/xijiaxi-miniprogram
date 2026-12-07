import io
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings

ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
TARGET_MAX_BYTES = 400 * 1024


def _load_image(raw: bytes) -> tuple[Image.Image, str]:
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="图片为空或超过 5MB 大小限制")
    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
    except UnidentifiedImageError as exc:
        raise HTTPException(status_code=400, detail="无法识别的图片文件") from exc
    fmt = img.format or ""
    if fmt not in ALLOWED_FORMATS:
        raise HTTPException(status_code=400, detail="仅支持 JPG / PNG / WEBP 图片格式")
    img.thumbnail((1600, 1600))
    if fmt == "JPEG" and img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    return img, fmt


def _encode_image(img: Image.Image, fmt: str) -> bytes:
    quality = 85
    best = b""
    while quality >= 40:
        buf = io.BytesIO()
        save_kwargs = {"quality": quality, "optimize": True} if fmt in ("JPEG", "WEBP") else {"optimize": True}
        img.save(buf, format=fmt, **save_kwargs)
        best = buf.getvalue()
        if len(best) <= TARGET_MAX_BYTES or fmt == "PNG":
            break
        quality -= 10
    return best


def _write_bytes(directory: Path, subdir: str, ext: str, payload: bytes) -> str:
    out_dir = directory / subdir
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    target = out_dir / filename
    target.write_bytes(payload)
    return f"{subdir}/{filename}"


async def save_uploaded_image(file: UploadFile, subdir: str = "general") -> str:
    """安全重编码图片后保存到可公开访问的上传目录，返回 /uploads 相对 URL。"""
    settings = get_settings()
    raw = await file.read()
    img, fmt = _load_image(raw)
    try:
        payload = _encode_image(img, fmt)
    finally:
        img.close()
    relative = _write_bytes(Path(settings.UPLOAD_DIR), subdir, ALLOWED_FORMATS[fmt], payload)
    return f"/uploads/{relative}"


async def save_private_image(file: UploadFile, subdir: str = "idcards") -> str:
    """证件照写入独立私有目录，返回相对路径，不进入公开静态路由。"""
    settings = get_settings()
    raw = await file.read()
    img, fmt = _load_image(raw)
    try:
        payload = _encode_image(img, fmt)
    finally:
        img.close()
    return _write_bytes(Path(settings.PRIVATE_UPLOAD_DIR), subdir, ALLOWED_FORMATS[fmt], payload)


def resolve_private_file(relative_path: str) -> Path:
    if not relative_path:
        raise HTTPException(status_code=404, detail="证件照不存在")
    normalized = relative_path.replace("\\", "/").lstrip("/")
    if ".." in normalized.split("/"):
        raise HTTPException(status_code=400, detail="非法的证件照路径")
    settings = get_settings()
    base = Path(settings.PRIVATE_UPLOAD_DIR).resolve()
    target = (base / normalized).resolve()
    if not target.is_relative_to(base):
        raise HTTPException(status_code=400, detail="非法的证件照路径")
    return target


def delete_private_file(relative_path: str) -> bool:
    if not relative_path:
        return False
    target = resolve_private_file(relative_path)
    if target.exists() and target.is_file():
        target.unlink()
        return True
    return False
