"""Private customer inbox, shared rental desk and manual document review."""
from io import BytesIO
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from app.auth import (get_current_user_optional, require_admin_api, require_admin_page,
                      require_buyer_api, require_buyer_page)
from app.database import get_read_connection, get_write_connection

router = APIRouter(tags=["Portal BaliRide"])
pages = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "pages"))


def member(request: Request):
    user = get_current_user_optional(request)
    if not user:
        raise HTTPException(401, "Silakan masuk kembali.")
    return user


def thread_id(user, customer):
    if user.role == "customer":
        if customer is not None and customer != user.id:
            raise HTTPException(403, "Percakapan ini milik akun lain.")
        return user.id
    return customer


def reminders(conn, uid):
    return [dict(r) for r in conn.execute("""
        SELECT b.id, b.end_date, date('now','+8 hours') AS day,
               'Sewa ' || b.booking_code || ' berakhir ' ||
               CASE WHEN b.end_date = date('now','+8 hours') THEN 'hari ini' ELSE 'besok' END
               || ' (' || b.end_date || '). Siapkan pengembalian motor.' AS message,
               r.booking_id IS NOT NULL AS is_read, '/pemesanan' AS target
        FROM bookings b LEFT JOIN reminder_reads r ON r.booking_id=b.id
             AND r.due=b.end_date AND r.day=date('now','+8 hours')
        WHERE b.user_id=? AND b.status IN ('Berjalan','Dikonfirmasi')
          AND b.end_date BETWEEN date('now','+8 hours') AND date('now','+8 hours','+1 day')
        ORDER BY b.end_date, b.id
    """, (uid,))]


def admin_inbox(conn, uid, category, state, period, page):
    # IDs are local to each source. Keep them separate even when the numbers match.
    query = """
        FROM (
            SELECT id, 'notice' AS source,
                   CASE WHEN feedback_id IS NULL THEN 'DOCUMENT' ELSE 'FEEDBACK' END AS kind,
                   NULL AS booking_code,
                   CASE WHEN feedback_id IS NULL THEN 'Dokumen' ELSE 'Masukan Layanan' END AS title,
                   message, target, created, is_read
            FROM portal_notices WHERE user_id=?
            UNION ALL
            SELECT id, 'activity', event_type, booking_code, title, message,
                   '/admin/pesanan', created_at, is_read FROM admin_notifications
        ) WHERE 1=1
    """
    args = [uid]
    if category != "all":
        query += " AND kind=?"
        args.append(category)
    if state != "all":
        query += " AND is_read=?"
        args.append(int(state == "read"))
    if period != "all":
        query += " AND created BETWEEN datetime('now', ?) AND datetime('now')"
        args.append({"24h": "-24 hours", "7d": "-7 days", "30d": "-30 days", "365d": "-365 days"}[period])
    count = conn.execute("SELECT COUNT(*) " + query, args).fetchone()[0]
    size = 3
    pages = max(1, (count + size - 1) // size)
    page = min(page, pages)
    items = conn.execute("SELECT * " + query +
                         " ORDER BY is_read, created DESC, source, id DESC LIMIT ? OFFSET ?",
                         [*args, size, (page - 1) * size])
    return dict(notices=[dict(row) for row in items], page=page, pages=pages, count=count)


@router.get("/api/v1/portal")
def inbox(customer: int | None = None, chat: bool = False, before: int | None = None,
          alerts: bool = False, page: int = Query(1, ge=1),
          category: Literal["all", "DOCUMENT", "FEEDBACK", "PESANAN_BARU", "PEMBATALAN", "UBAH_JADWAL"] = "all",
          state: Literal["all", "read", "unread"] = "all",
          period: Literal["all", "24h", "7d", "30d", "365d"] = "all",
          user=Depends(member)):
    admin = user.role == "admin"
    owner = thread_id(user, customer)
    with get_read_connection() as conn:
        threads = [dict(r) for r in conn.execute("""
            WITH latest AS (
                SELECT customer, MAX(id) AS last_id,
                       SUM(is_read=0 AND from_admin<>?) AS unread
                FROM chat_messages WHERE ? OR customer=? GROUP BY customer
            )
            SELECT l.customer, l.unread, m.body, m.created, u.full_name, p.version AS avatar,
                   COALESCE(d.status='Valid', 0) AS verified
            FROM latest l JOIN chat_messages m ON m.id=l.last_id
            JOIN users u ON u.id=l.customer
            LEFT JOIN rental_documents d ON d.customer=l.customer
            LEFT JOIN profile_photos p ON p.user_id=u.id ORDER BY m.id DESC
        """, (admin, admin, user.id))]
        desk = conn.execute("""
            SELECT u.id, u.full_name, p.version AS avatar, a.bio, a.hours
            FROM users u LEFT JOIN profile_photos p ON p.user_id=u.id
            LEFT JOIN admin_profiles a ON a.user_id=u.id
            WHERE u.role='admin' AND u.is_active=1
            ORDER BY u.id=(SELECT sender FROM chat_messages WHERE customer=? AND from_admin=1
                           ORDER BY id DESC LIMIT 1) DESC, u.id LIMIT 1
        """, (user.id,)).fetchone() if not admin else None
        messages = []
        if chat and owner:
            messages = [dict(r) for r in conn.execute("""
                SELECT m.id, body, m.created, from_admin, u.id AS sender, u.full_name, p.version AS avatar
                FROM chat_messages m
                LEFT JOIN users u ON u.id=COALESCE(m.sender, CASE WHEN m.from_admin=0 THEN m.customer
                    ELSE (SELECT MIN(id) FROM users WHERE role='admin') END)
                LEFT JOIN profile_photos p ON p.user_id=u.id
                WHERE customer=? AND (? IS NULL OR m.id < ?) ORDER BY m.id DESC LIMIT 50
            """, (owner, before, before))][::-1]
        unread = conn.execute(
            "SELECT COUNT(*) FROM portal_notices WHERE user_id=? AND is_read=0", (user.id,)
        ).fetchone()[0]
        if admin:
            pending_count = conn.execute(
                "SELECT COUNT(*) FROM rental_documents WHERE status='Menunggu Validasi'"
            ).fetchone()[0]
            unread += conn.execute("SELECT COUNT(*) FROM admin_notifications WHERE is_read=0").fetchone()[0]
            inbox_data = admin_inbox(conn, user.id, category, state, period, page) if alerts else {"notices": []}
            inbox_data["pending_documents"] = pending_count
        else:
            due = reminders(conn, user.id)
            unread += sum(not n["is_read"] for n in due)
            inbox_data = {"notices": due + [dict(r) for r in conn.execute("""
                SELECT id, message, target, created, is_read FROM portal_notices
                WHERE user_id=? ORDER BY is_read, id DESC LIMIT 40
            """, (user.id,))]}
        doc = conn.execute(
            "SELECT status FROM rental_documents WHERE customer=?", (user.id,)
        ).fetchone()
    return dict(account=user.id, desk=dict(desk) if desk else None, threads=threads, messages=messages, unread=unread, **inbox_data,
                document=doc["status"] if doc else "Belum diajukan")


class ChatPost(BaseModel):
    body: str = Field(min_length=1, max_length=1500)
    customer: int | None = None


@router.post("/api/v1/portal/chat", status_code=201)
def send_chat(payload: ChatPost, user=Depends(member)):
    owner = thread_id(user, payload.customer)
    body = payload.body.strip()
    if not body or not owner:
        raise HTTPException(400, "Pilih percakapan dan tulis pesan.")
    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM buyer_settings WHERE user_id=? AND block_chat=1", (owner,)).fetchone():
            raise HTTPException(403, "Chat dinonaktifkan oleh pembeli.")
        if user.role == "admin" and not conn.execute(
            "SELECT 1 FROM chat_messages WHERE customer=?", (owner,)
        ).fetchone():
            raise HTTPException(404, "Percakapan tidak ditemukan.")
        conn.execute("INSERT INTO chat_messages(customer,from_admin,body,sender) VALUES (?,?,?,?)",
                     (owner, user.role == "admin", body, user.id))
    return {"sent": True}


@router.post("/api/v1/portal/chat/read")
def read_chat(through: int, customer: int | None = None, user=Depends(member)):
    owner = thread_id(user, customer)
    with get_write_connection() as conn:
        conn.execute("""UPDATE chat_messages SET is_read=1
                        WHERE customer=? AND from_admin<>? AND id<=? AND is_read=0""",
                     (owner, user.role == "admin", through))
    return {"read": True}


@router.post("/api/v1/portal/read/{source}/{item_id}")
def read_admin_item(source: Literal["notice", "activity"], item_id: int, user=Depends(require_admin_api)):
    with get_write_connection() as conn:
        if source == "notice":
            result = conn.execute("UPDATE portal_notices SET is_read=1 WHERE id=? AND user_id=?", (item_id, user.id))
        else:
            result = conn.execute("UPDATE admin_notifications SET is_read=1 WHERE id=?", (item_id,))
        if not result.rowcount:
            raise HTTPException(404, "Notifikasi tidak ditemukan.")
    return {"read": True}


@router.post("/api/v1/portal/read")
def read_notices(user=Depends(member)):
    with get_write_connection() as conn:
        conn.execute("UPDATE portal_notices SET is_read=1 WHERE user_id=? AND is_read=0", (user.id,))
        if user.role == "admin":
            conn.execute("UPDATE admin_notifications SET is_read=1 WHERE is_read=0")
            return {"read": True}
        for item in reminders(conn, user.id):
            conn.execute("INSERT OR IGNORE INTO reminder_reads VALUES (?,?,?)",
                         (item["id"], item["end_date"], item["day"]))
    return {"read": True}


@router.get("/dokumen", include_in_schema=False)
def documents(request: Request, user=Depends(require_buyer_page)):
    with get_read_connection() as conn:
        doc = conn.execute("""SELECT id, kind, licence, address, status, note, submitted
                              FROM rental_documents WHERE customer=?""", (user.id,)).fetchone()
    return pages.TemplateResponse(request=request, name="dokumen.html",
                                  context={"buyer_username": user.full_name, "doc": doc})


@router.post("/api/v1/documents/{doc_id}/debug-reset")
def reset_verification(doc_id: int, request: Request, user=Depends(require_buyer_api)):
    with get_write_connection() as conn:
        deleted = conn.execute(
            "DELETE FROM rental_documents WHERE id=? AND customer=?", (doc_id, user.id)
        )
        if not deleted.rowcount:
            raise HTTPException(409, "Pengajuan sudah berubah. Muat ulang halaman.")
        conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address,details)
                        VALUES (?,'DEBUG_RESET_DOCUMENT','rental_documents',?,?,'Belum diajukan')""",
                     (user.id, str(doc_id), request.client.host if request.client else "unknown"))
    return {"status": "Belum diajukan"}


@router.get("/api/v1/admin/documents/pending", dependencies=[Depends(require_admin_api)])
def pending_documents():
    with get_read_connection() as conn:
        return [dict(row) for row in conn.execute("""
            SELECT d.id, u.full_name, d.kind, d.licence,
                   strftime('%d/%m/%Y %H:%M', d.submitted, '+8 hours') AS submitted_wita
            FROM rental_documents d JOIN users u ON u.id=d.customer
            WHERE d.status='Menunggu Validasi'
            ORDER BY d.submitted, d.id
        """)]


@router.get("/admin/dokumen", include_in_schema=False)
def review_page(user=Depends(require_admin_page)):
    return RedirectResponse("/admin/dashboard?review=1", status_code=303)


@router.get("/api/v1/admin/documents/review-panel", include_in_schema=False)
def review_panel(request: Request, user=Depends(require_admin_api)):
    with get_read_connection() as conn:
        docs = conn.execute("""
            SELECT d.id, u.full_name, d.kind, d.licence, d.address, d.status, d.note, d.submitted
            FROM rental_documents d JOIN users u ON u.id=d.customer
            ORDER BY d.status='Menunggu Validasi' DESC, d.submitted, d.id
        """).fetchall()
    return pages.TemplateResponse(request=request, name="admin_dokumen.html", context={"docs": docs})


def photo(file: UploadFile | None, *, avatar: bool = False) -> bytes:
    if not file:
        raise HTTPException(422, "Lengkapi semua foto yang diperlukan.")
    raw = file.file.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(413, "Ukuran tiap foto maksimal 5 MB.")
    try:
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as image:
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


@router.post("/api/v1/documents")
def submit_documents(
    request: Request,
    kind: Literal["local", "foreign"] = Form(...),
    licence: Literal["SIM C", "Internasional"] = Form(...),
    address: str = Form("", max_length=500),
    identity_photo: UploadFile = File(...), licence_photo: UploadFile = File(...),
    passport: UploadFile | None = File(None), boarding: UploadFile | None = File(None),
    user=Depends(require_buyer_api),
):
    local = kind == "local"
    if local and len(address.strip()) < 15:
        raise HTTPException(422, "Tuliskan alamat rumah lengkap, minimal 15 karakter.")
    photos = (photo(identity_photo), photo(licence_photo),
              None if local else photo(passport), None if local else photo(boarding))
    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM rental_documents WHERE customer=?", (user.id,))
        conn.execute("""INSERT INTO rental_documents
                     (customer,kind,licence,address,identity_photo,licence_photo,passport,boarding)
                     VALUES (?,?,?,?,?,?,?,?)""",
                     (user.id, kind, licence, address.strip() if local else "", *photos))
        conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address)
                        VALUES (?, 'DOCUMENT_SUBMITTED', 'rental_documents', ?, ?)""",
                     (user.id, str(user.id), request.client.host if request.client else "unknown"))
        conn.execute("""INSERT INTO portal_notices(user_id,message,target)
                        SELECT id, ?, '/admin/dokumen' FROM users WHERE role='admin' AND is_active=1""",
                     (f"Dokumen {user.full_name} siap diperiksa.",))
    return {"status": "Menunggu Validasi"}


@router.get("/api/v1/admin/documents/{doc_id}/{field}")
def view_photo(doc_id: int, field: Literal["identity_photo", "licence_photo", "passport", "boarding"],
               admin=Depends(require_admin_api)):
    columns = {
        "identity_photo": "identity_photo", "licence_photo": "licence_photo",
        "passport": "passport", "boarding": "boarding",
    }
    with get_read_connection() as conn:
        row = conn.execute(
            f"SELECT {columns[field]} FROM rental_documents WHERE id=?", (doc_id,)
        ).fetchone()
    if not row or not row[field]:
        raise HTTPException(404, "Foto tidak ditemukan.")
    return Response(row[field], media_type="image/jpeg")


class Decision(BaseModel):
    status: Literal["Valid", "Ditolak"]
    note: str = Field(default="", max_length=300)


@router.post("/api/v1/admin/documents/{doc_id}")
def review(doc_id: int, payload: Decision, request: Request, admin=Depends(require_admin_api)):
    if payload.status == "Ditolak" and not payload.note.strip():
        raise HTTPException(422, "Berikan alasan agar pembeli dapat memperbaiki dokumen.")
    with get_write_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("""SELECT customer FROM rental_documents
                              WHERE id=? AND status='Menunggu Validasi'""", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(409, "Pengajuan sudah berubah. Muat ulang halaman.")
        conn.execute("UPDATE rental_documents SET status=?,note=? WHERE id=?",
                     (payload.status, payload.note.strip(), doc_id))
        conn.execute("""INSERT INTO portal_notices(user_id,message,target)
                        VALUES (?,?,'/dokumen')""", (row["customer"], f"Dokumen Anda {payload.status}."))
        conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address,details)
                        VALUES (?,'REVIEW_DOCUMENTS','rental_documents',?,?,?)""",
                     (admin.id, str(doc_id), request.client.host if request.client else "unknown", payload.status))
    return {"status": payload.status}
