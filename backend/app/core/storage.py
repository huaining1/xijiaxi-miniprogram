import io
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings

ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


async def save_uploaded_image(file: UploadFile, subdir: str = "general") -> str:
    """安全校验并重编码图片（去除潜在恶意 EXIF/脚本），保存到本地上传目录。"""
    settings = get_settings()
    raw = await file.read()
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="图片为空或超过 5MB 大小限制")

    try:
        with Image.open(io.BytesIO(raw)) as img:
            fmt = img.format
            if fmt not in ALLOWED_FORMATS:
                raise HTTPException(status_code=400, detail="仅支持 JPG / PNG / WEBP 图片格式")
            ext = ALLOWED_FORMATS[fmt]
            img.thumbnail((1600, 1600))
            if fmt == "JPEG" and img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            out_dir = Path(settings.UPLOAD_DIR) / subdir
            out_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{uuid.uuid4().hex}{ext}"
            target = out_dir / filename
            save_kwargs = {"quality": 86, "optimize": True} if fmt in ("JPEG", "WEBP") else {"optimize": True}
            img.save(target, format=fmt, **save_kwargs)
    except UnidentifiedImageError as exc:
        raise HTTPException(status_code=400, detail="无法识别的图片文件") from exc

    return f"/uploads/{subdir}/{filename}"
