"""Validate customer and fleet images by decoding and re-encoding pixels only."""
from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps

from app.config import MAX_IMAGE_SIZE_BYTES


def photo(file: UploadFile | None, *, avatar: bool = False, expected_format: str | None = None) -> bytes:
    if not file:
        raise HTTPException(422, "Lengkapi semua foto yang diperlukan.")
    raw = file.file.read(MAX_IMAGE_SIZE_BYTES + 1)
    if len(raw) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(413, "Ukuran tiap foto maksimal 5 MB.")
    try:
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as image:
            if expected_format and image.format != expected_format:
                raise HTTPException(400, "Isi gambar tidak sesuai dengan format file.")
            if image.width * image.height > 20000000 or getattr(image, "is_animated", False):
                raise HTTPException(422, "Gunakan foto diam maksimal 20 megapiksel.")
            image.thumbnail((2200, 2200))
            clean = ImageOps.exif_transpose(image).convert("RGB")
            if avatar:
                clean = ImageOps.fit(clean, (384, 384), method=Image.Resampling.LANCZOS)
            clean.info.clear()
            buf = BytesIO()
            clean.save(buf, format="JPEG", quality=90)
            return buf.getvalue()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(422, "Foto tidak terbaca. Gunakan JPG, PNG atau WebP.")
