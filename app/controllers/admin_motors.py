"""Admin fleet management controller: CRUD motors, status toggle, and up to 9 images per motor."""

from __future__ import annotations

import secrets
import uuid
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.auth import require_admin_api, require_admin_page
from app.config import (
    APP_NAME,
    APP_VERSION,
    MAX_DESCRIPTION_WORDS,
    MAX_IMAGE_SIZE_BYTES,
    MAX_MOTOR_IMAGES,
    MOTOR_UPLOAD_DIR,
)
from app.database import get_read_connection, get_write_connection
from app.schemas import AuthUserResponse, MotorStatus

BASE_DIR = Path(__file__).resolve().parent.parent.parent
pages = Jinja2Templates(directory=str(BASE_DIR / "pages"))

router = APIRouter(tags=["Admin Manajemen Armada (F-08)"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
VALID_STATUSES = {"Tersedia", "Disewa", "Perawatan"}
VALID_TRANSMISSIONS = {"Automatic", "Manual"}

SORT_CLAUSES = {
    "newest": "m.id DESC",
    "price_asc": "m.daily_rate ASC, m.id DESC",
    "price_desc": "m.daily_rate DESC, m.id DESC",
    "name_asc": "LOWER(m.model) ASC, m.id DESC",
}


class MotorStatusPatchRequest(BaseModel):
    status: MotorStatus


def _count_words(text: str) -> int:
    return len([w for w in text.strip().split() if w])


def _safe_delete_image_file(image_url: str) -> None:
    if not image_url.startswith("/static/uploads/motors/"):
        return
    filename = Path(image_url).name
    target = (MOTOR_UPLOAD_DIR / filename).resolve()
    try:
        target.relative_to(MOTOR_UPLOAD_DIR.resolve())
    except ValueError:
        return
    if target.is_file():
        try:
            target.unlink()
        except OSError:
            pass


async def _save_uploaded_images(
    files: list[UploadFile],
    max_allowed: int,
) -> list[str]:
    """Validate and persist uploaded image files safely under static/uploads/motors/."""
    real_files = [f for f in files if f and f.filename]
    if not real_files:
        return []
    if len(real_files) > max_allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Maksimal {MAX_MOTOR_IMAGES} gambar per armada. Sisa slot saat ini: {max_allowed}.",
        )

    MOTOR_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    saved_urls: list[str] = []

    try:
        for upload in real_files:
            ext = Path(upload.filename or "").suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                raise HTTPException(
                    status_code=400,
                    detail="Format gambar tidak didukung. Gunakan JPG, JPEG, PNG, atau WEBP.",
                )
            if upload.content_type and upload.content_type not in ALLOWED_CONTENT_TYPES:
                raise HTTPException(
                    status_code=400,
                    detail="Tipe file gambar tidak valid. Gunakan JPG, PNG, atau WEBP.",
                )

            data = await upload.read()
            if len(data) == 0:
                continue
            if len(data) > MAX_IMAGE_SIZE_BYTES:
                raise HTTPException(
                    status_code=400,
                    detail="Ukuran gambar melebihi batas maksimal 5 MB per file.",
                )

            safe_name = f"{uuid.uuid4().hex}{ext}"
            dest = MOTOR_UPLOAD_DIR / safe_name
            dest.write_bytes(data)
            saved_urls.append(f"/static/uploads/motors/{safe_name}")
    except Exception:
        for url in saved_urls:
            _safe_delete_image_file(url)
        raise

    return saved_urls


def _validate_required_fields(
    *,
    model: str,
    daily_rate: int,
    motor_status: str,
    description: str,
) -> tuple[str, str]:
    clean_name = model.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Nama armada wajib diisi.")
    if daily_rate <= 0:
        raise HTTPException(status_code=400, detail="Harga sewa per hari harus lebih dari 0.")
    if motor_status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Status ketersediaan tidak valid.")
    clean_desc = description.strip()
    if not clean_desc:
        raise HTTPException(status_code=400, detail="Deskripsi armada wajib diisi.")
    word_count = _count_words(clean_desc)
    if word_count > MAX_DESCRIPTION_WORDS:
        raise HTTPException(
            status_code=400,
            detail=f"Deskripsi maksimal {MAX_DESCRIPTION_WORDS} kata (saat ini {word_count} kata).",
        )
    return clean_name, clean_desc


def _fetch_motor_detail(conn, motor_id: int) -> Optional[dict]:
    row = conn.execute(
        """
        SELECT
            m.id, m.category_id, mc.name AS category_name,
            m.plate_number, m.brand, m.model, m.year, m.cc,
            m.transmission, m.daily_rate, m.status,
            m.specs_summary, m.description, m.created_at, m.updated_at
        FROM motors m
        INNER JOIN motor_categories mc ON m.category_id = mc.id
        WHERE m.id = ?
        """,
        (motor_id,),
    ).fetchone()
    if row is None:
        return None
    images = conn.execute(
        """
        SELECT id, image_url, sort_order, created_at
        FROM motor_images
        WHERE motor_id = ?
        ORDER BY sort_order ASC, id ASC
        """,
        (motor_id,),
    ).fetchall()
    data = dict(row)
    data["images"] = [dict(img) for img in images]
    data["cover_image"] = data["images"][0]["image_url"] if data["images"] else None
    data["image_count"] = len(data["images"])
    return data


# --- HTML Pages ---


@router.get("/admin/armada", response_class=HTMLResponse, include_in_schema=False)
async def admin_motors_page(
    request: Request,
    current_user: AuthUserResponse = Depends(require_admin_page),
) -> HTMLResponse:
    return pages.TemplateResponse(
        request=request,
        name="admin_armada.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "admin_name": current_user.full_name,
            "admin_email": current_user.email,
        },
    )


@router.get("/admin/armada/tambah", response_class=HTMLResponse, include_in_schema=False)
async def admin_motor_create_page(
    request: Request,
    current_user: AuthUserResponse = Depends(require_admin_page),
) -> HTMLResponse:
    return pages.TemplateResponse(
        request=request,
        name="admin_armada_form.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "admin_name": current_user.full_name,
            "admin_email": current_user.email,
            "mode": "create",
            "motor_id": "",
            "max_images": MAX_MOTOR_IMAGES,
            "max_words": MAX_DESCRIPTION_WORDS,
        },
    )


@router.get("/admin/armada/{motor_id}/edit", response_class=HTMLResponse, include_in_schema=False)
async def admin_motor_edit_page(
    motor_id: int,
    request: Request,
    current_user: AuthUserResponse = Depends(require_admin_page),
) -> HTMLResponse:
    return pages.TemplateResponse(
        request=request,
        name="admin_armada_form.html",
        context={
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "admin_name": current_user.full_name,
            "admin_email": current_user.email,
            "mode": "edit",
            "motor_id": motor_id,
            "max_images": MAX_MOTOR_IMAGES,
            "max_words": MAX_DESCRIPTION_WORDS,
        },
    )


# --- REST APIs ---


@router.get("/api/v1/admin/motor-categories", summary="Daftar Kategori Armada Motor")
async def list_admin_motor_categories(
    _admin: AuthUserResponse = Depends(require_admin_api),
) -> list[dict]:
    with get_read_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, description FROM motor_categories ORDER BY id ASC"
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/api/v1/admin/motors", summary="F-08 Daftar Armada Motor Admin")
async def list_admin_motors(
    search: Optional[str] = Query(default=None, max_length=80),
    motor_status: Optional[MotorStatus] = Query(default=None, alias="status"),
    category_id: Optional[int] = Query(default=None, ge=1),
    sort: Literal["newest", "price_asc", "price_desc", "name_asc"] = Query(default="newest"),
    _admin: AuthUserResponse = Depends(require_admin_api),
) -> dict:
    query = """
        SELECT
            m.id, m.category_id, mc.name AS category_name,
            m.plate_number, m.brand, m.model, m.year, m.cc,
            m.transmission, m.daily_rate, m.status,
            m.specs_summary, m.description, m.created_at, m.updated_at,
            (SELECT image_url FROM motor_images mi WHERE mi.motor_id = m.id ORDER BY mi.sort_order ASC, mi.id ASC LIMIT 1) AS cover_image,
            (SELECT COUNT(*) FROM motor_images mi WHERE mi.motor_id = m.id) AS image_count
        FROM motors m
        INNER JOIN motor_categories mc ON m.category_id = mc.id
        WHERE 1 = 1
    """
    params: list[str | int] = []

    if motor_status is not None:
        query += " AND m.status = ?"
        params.append(motor_status)

    if category_id is not None:
        query += " AND m.category_id = ?"
        params.append(category_id)

    if search and search.strip():
        like = f"%{search.strip()}%"
        query += " AND (m.model LIKE ? OR m.brand LIKE ? OR m.plate_number LIKE ? OR m.description LIKE ?)"
        params.extend([like, like, like, like])

    order_sql = SORT_CLAUSES.get(sort, SORT_CLAUSES["newest"])
    query += f" ORDER BY {order_sql}"

    with get_read_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        cnt_rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM motors GROUP BY status"
        ).fetchall()

    counts = {r["status"]: int(r["cnt"]) for r in cnt_rows}
    status_summary = {
        "all": sum(counts.values()),
        "Tersedia": counts.get("Tersedia", 0),
        "Disewa": counts.get("Disewa", 0),
        "Perawatan": counts.get("Perawatan", 0),
    }

    return {
        "items": [dict(r) for r in rows],
        "counts": status_summary,
    }


@router.get("/api/v1/admin/motors/{motor_id}", summary="F-08 Detail Armada Motor Admin")
async def get_admin_motor(
    motor_id: int,
    _admin: AuthUserResponse = Depends(require_admin_api),
) -> dict:
    with get_read_connection() as conn:
        motor = _fetch_motor_detail(conn, motor_id)
    if motor is None:
        raise HTTPException(status_code=404, detail="Data armada motor tidak ditemukan.")
    return motor


@router.post(
    "/api/v1/admin/motors",
    status_code=status.HTTP_201_CREATED,
    summary="F-08 Tambah Armada Motor Baru (dengan Gambar maks. 9)",
)
async def create_admin_motor(
    request: Request,
    model: str = Form(...),
    daily_rate: int = Form(...),
    motor_status: str = Form(..., alias="status"),
    description: str = Form(...),
    brand: str = Form(default=""),
    plate_number: str = Form(default=""),
    category_id: Optional[int] = Form(default=None),
    year: Optional[int] = Form(default=None),
    cc: Optional[int] = Form(default=None),
    transmission: str = Form(default="Automatic"),
    specs_summary: str = Form(default=""),
    images: list[UploadFile] = File(default=[]),
    admin: AuthUserResponse = Depends(require_admin_api),
) -> dict:
    clean_name, clean_desc = _validate_required_fields(
        model=model,
        daily_rate=daily_rate,
        motor_status=motor_status,
        description=description,
    )
    clean_trans = transmission if transmission in VALID_TRANSMISSIONS else "Automatic"
    clean_year = year if (year is not None and 2015 <= year <= 2030) else 2025
    clean_cc = cc if (cc is not None and cc >= 50) else 110
    clean_brand = brand.strip() or "-"
    clean_specs = specs_summary.strip()
    clean_plate = plate_number.strip().upper() or f"DK {secrets.randbelow(8999) + 1000} {secrets.token_hex(1).upper()}"

    saved_urls = await _save_uploaded_images(images, max_allowed=MAX_MOTOR_IMAGES)
    client_ip = request.client.host if request.client else "unknown"

    try:
        with get_write_connection() as conn:
            resolved_cat_id = category_id
            if resolved_cat_id is None:
                cat_row = conn.execute("SELECT id FROM motor_categories ORDER BY id ASC LIMIT 1").fetchone()
                if cat_row is None:
                    raise HTTPException(status_code=400, detail="Kategori motor belum tersedia.")
                resolved_cat_id = int(cat_row["id"])
            else:
                exists_cat = conn.execute("SELECT 1 FROM motor_categories WHERE id = ?", (resolved_cat_id,)).fetchone()
                if exists_cat is None:
                    raise HTTPException(status_code=404, detail="Kategori motor tidak ditemukan.")

            dup_plate = conn.execute(
                "SELECT 1 FROM motors WHERE UPPER(plate_number) = UPPER(?)",
                (clean_plate,),
            ).fetchone()
            if dup_plate is not None:
                raise HTTPException(status_code=409, detail=f"Plat nomor '{clean_plate}' sudah terdaftar.")

            cur = conn.execute(
                """
                INSERT INTO motors (
                    category_id, plate_number, brand, model, year, cc,
                    transmission, daily_rate, status, specs_summary, description
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resolved_cat_id,
                    clean_plate,
                    clean_brand,
                    clean_name,
                    clean_year,
                    clean_cc,
                    clean_trans,
                    daily_rate,
                    motor_status,
                    clean_specs,
                    clean_desc,
                ),
            )
            motor_id = int(cur.lastrowid)

            for idx, img_url in enumerate(saved_urls):
                conn.execute(
                    """
                    INSERT INTO motor_images (motor_id, image_url, sort_order)
                    VALUES (?, ?, ?)
                    """,
                    (motor_id, img_url, idx),
                )

            conn.execute(
                """
                INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
                VALUES (?, 'CREATE_MOTOR', 'motors', ?, ?, ?)
                """,
                (
                    admin.id,
                    str(motor_id),
                    client_ip,
                    f"Admin menambah armada {clean_brand} {clean_name} ({clean_plate}, Rp{daily_rate:,}, {len(saved_urls)} gambar).",
                ),
            )

            created = _fetch_motor_detail(conn, motor_id)
    except Exception:
        for url in saved_urls:
            _safe_delete_image_file(url)
        raise

    return {
        "message": f"Armada '{clean_name}' berhasil ditambahkan.",
        "motor": created,
    }


@router.put("/api/v1/admin/motors/{motor_id}", summary="F-08 Edit Data Armada Motor")
async def update_admin_motor(
    motor_id: int,
    request: Request,
    model: str = Form(...),
    daily_rate: int = Form(...),
    motor_status: str = Form(..., alias="status"),
    description: str = Form(...),
    brand: str = Form(default=""),
    plate_number: str = Form(default=""),
    category_id: Optional[int] = Form(default=None),
    year: Optional[int] = Form(default=None),
    cc: Optional[int] = Form(default=None),
    transmission: str = Form(default="Automatic"),
    specs_summary: str = Form(default=""),
    images: list[UploadFile] = File(default=[]),
    admin: AuthUserResponse = Depends(require_admin_api),
) -> dict:
    clean_name, clean_desc = _validate_required_fields(
        model=model,
        daily_rate=daily_rate,
        motor_status=motor_status,
        description=description,
    )
    client_ip = request.client.host if request.client else "unknown"

    with get_read_connection() as conn:
        existing = conn.execute("SELECT * FROM motors WHERE id = ?", (motor_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Data armada motor tidak ditemukan.")
        existing_img_cnt = int(
            conn.execute("SELECT COUNT(*) AS cnt FROM motor_images WHERE motor_id = ?", (motor_id,)).fetchone()["cnt"]
        )

    remaining_slots = max(0, MAX_MOTOR_IMAGES - existing_img_cnt)
    saved_urls = await _save_uploaded_images(images, max_allowed=remaining_slots)

    clean_trans = transmission if transmission in VALID_TRANSMISSIONS else existing["transmission"]
    clean_year = year if (year is not None and 2015 <= year <= 2030) else existing["year"]
    clean_cc = cc if (cc is not None and cc >= 50) else existing["cc"]
    clean_brand = brand.strip() or existing["brand"]
    clean_plate = plate_number.strip().upper() or existing["plate_number"]
    clean_specs = specs_summary.strip()
    resolved_cat_id = category_id if category_id is not None else existing["category_id"]

    try:
        with get_write_connection() as conn:
            dup_plate = conn.execute(
                "SELECT 1 FROM motors WHERE UPPER(plate_number) = UPPER(?) AND id != ?",
                (clean_plate, motor_id),
            ).fetchone()
            if dup_plate is not None:
                raise HTTPException(status_code=409, detail=f"Plat nomor '{clean_plate}' sudah digunakan unit lain.")

            conn.execute(
                """
                UPDATE motors
                SET category_id = ?, plate_number = ?, brand = ?, model = ?,
                    year = ?, cc = ?, transmission = ?, daily_rate = ?,
                    status = ?, specs_summary = ?, description = ?,
                    updated_at = datetime('now')
                WHERE id = ?
                """,
                (
                    resolved_cat_id,
                    clean_plate,
                    clean_brand,
                    clean_name,
                    clean_year,
                    clean_cc,
                    clean_trans,
                    daily_rate,
                    motor_status,
                    clean_specs,
                    clean_desc,
                    motor_id,
                ),
            )

            next_order = existing_img_cnt
            for img_url in saved_urls:
                conn.execute(
                    """
                    INSERT INTO motor_images (motor_id, image_url, sort_order)
                    VALUES (?, ?, ?)
                    """,
                    (motor_id, img_url, next_order),
                )
                next_order += 1

            conn.execute(
                """
                INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
                VALUES (?, 'UPDATE_MOTOR', 'motors', ?, ?, ?)
                """,
                (
                    admin.id,
                    str(motor_id),
                    client_ip,
                    f"Admin memperbarui armada {clean_brand} {clean_name} ({clean_plate}, status {motor_status}).",
                ),
            )

            updated = _fetch_motor_detail(conn, motor_id)
    except Exception:
        for url in saved_urls:
            _safe_delete_image_file(url)
        raise

    return {
        "message": f"Armada '{clean_name}' berhasil diperbarui.",
        "motor": updated,
    }


@router.patch("/api/v1/admin/motors/{motor_id}/status", summary="F-08 Ubah Status Ketersediaan Armada")
async def patch_admin_motor_status(
    motor_id: int,
    payload: MotorStatusPatchRequest,
    request: Request,
    admin: AuthUserResponse = Depends(require_admin_api),
) -> dict:
    client_ip = request.client.host if request.client else "unknown"
    with get_write_connection() as conn:
        existing = conn.execute("SELECT id, model FROM motors WHERE id = ?", (motor_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Data armada motor tidak ditemukan.")

        conn.execute(
            "UPDATE motors SET status = ?, updated_at = datetime('now') WHERE id = ?",
            (payload.status, motor_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'UPDATE_MOTOR_STATUS', 'motors', ?, ?, ?)
            """,
            (
                admin.id,
                str(motor_id),
                client_ip,
                f"Status armada {existing['model']} diubah menjadi {payload.status}.",
            ),
        )

    return {"id": motor_id, "status": payload.status, "message": f"Status diubah menjadi {payload.status}."}


@router.delete("/api/v1/admin/motors/{motor_id}/images/{image_id}", summary="Hapus Satu Gambar Armada")
async def delete_admin_motor_image(
    motor_id: int,
    image_id: int,
    admin: AuthUserResponse = Depends(require_admin_api),
) -> dict:
    _ = admin
    with get_write_connection() as conn:
        row = conn.execute(
            "SELECT id, image_url FROM motor_images WHERE id = ? AND motor_id = ?",
            (image_id, motor_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Gambar tidak ditemukan.")
        conn.execute("DELETE FROM motor_images WHERE id = ?", (image_id,))

    _safe_delete_image_file(row["image_url"])
    return {"message": "Gambar berhasil dihapus.", "image_id": image_id}


@router.delete("/api/v1/admin/motors/{motor_id}", summary="F-08 Hapus Armada Motor")
async def delete_admin_motor(
    motor_id: int,
    request: Request,
    admin: AuthUserResponse = Depends(require_admin_api),
) -> dict:
    client_ip = request.client.host if request.client else "unknown"
    with get_write_connection() as conn:
        existing = conn.execute(
            "SELECT id, model, plate_number FROM motors WHERE id = ?",
            (motor_id,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Data armada motor tidak ditemukan.")

        active_bookings = conn.execute(
            "SELECT COUNT(*) AS cnt FROM bookings WHERE motor_id = ?",
            (motor_id,),
        ).fetchone()["cnt"]
        if active_bookings > 0:
            raise HTTPException(
                status_code=409,
                detail="Armada tidak dapat dihapus karena masih memiliki riwayat pesanan di database. Ubah status ke Perawatan jika ingin menonaktifkan.",
            )

        img_rows = conn.execute(
            "SELECT image_url FROM motor_images WHERE motor_id = ?",
            (motor_id,),
        ).fetchall()

        conn.execute("DELETE FROM motors WHERE id = ?", (motor_id,))
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_table, target_id, ip_address, details)
            VALUES (?, 'DELETE_MOTOR', 'motors', ?, ?, ?)
            """,
            (
                admin.id,
                str(motor_id),
                client_ip,
                f"Admin menghapus armada {existing['model']} ({existing['plate_number']}).",
            ),
        )

    for row in img_rows:
        _safe_delete_image_file(row["image_url"])

    return {"message": f"Armada '{existing['model']}' berhasil dihapus."}
