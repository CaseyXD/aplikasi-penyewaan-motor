"""Website surveys, optional issue reports and the admin feedback inbox."""
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.auth import require_admin_page, require_buyer_api
from app.controllers.profile import pages
from app.database import get_read_connection, get_write_connection

router = APIRouter(tags=["Masukan Layanan"])

# Shared by the survey and the admin response view. Higher scores are always better.
QUESTIONS = (
    ("search", "Seberapa mudah Anda menemukan motor yang sesuai?", "Sangat sulit", "Sangat mudah"),
    ("information", "Seberapa jelas informasi harga dan ketersediaan motor?", "Tidak jelas", "Sangat jelas"),
    ("speed", "Seberapa cepat halaman dimuat?", "Sangat lambat", "Sangat cepat"),
    ("booking", "Seberapa mudah proses pemesanan motor?", "Sangat sulit", "Sangat mudah"),
    ("overall", "Seberapa puas Anda dengan situs BaliRide secara keseluruhan?", "Tidak puas", "Sangat puas"),
)
IssueType = Literal["Pencarian dan katalog", "Informasi motor dan harga", "Akun dan verifikasi",
                    "Pemesanan dan jadwal", "Pembayaran", "Tampilan dan navigasi",
                    "Gangguan teknis", "Saran perbaikan", "Lainnya"]
ISSUE_TYPES = get_args(IssueType)
Score = Annotated[int, Field(ge=1, le=5)]


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    category: IssueType
    description: str = Field(min_length=1, max_length=2000)


class Survey(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    search: Score
    information: Score
    speed: Score
    booking: Score | None  # Explicit null means the customer has not tried booking.
    overall: Score
    report: Report | None = None


def notify_admins(conn, feedback_id: int, has_report: bool):
    message = "Survei dengan laporan tertulis diterima." if has_report else "Survei baru diterima."
    conn.execute("""
        INSERT INTO portal_notices(user_id, feedback_id, message, target)
        SELECT id, ?, ?, ? FROM users WHERE role='admin' AND is_active=1
        ON CONFLICT(feedback_id, user_id) DO UPDATE SET
            is_read=0, created=datetime('now'), message=excluded.message
    """, (feedback_id, message, f"/admin/masukan?feedback_id={feedback_id}"))


@router.post("/api/v1/settings/feedback", status_code=201)
def submit_survey(payload: Survey, user=Depends(require_buyer_api)):
    report = payload.report
    with get_write_connection() as conn:
        feedback_id = conn.execute("""
            INSERT INTO website_feedback(customer, search, information, speed, booking, overall, category, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (user.id, payload.search, payload.information, payload.speed, payload.booking, payload.overall,
              report.category if report else None, report.description if report else None)).lastrowid
        notify_admins(conn, feedback_id, report is not None)
    return {"id": feedback_id}


@router.post("/api/v1/settings/feedback/{feedback_id}/report")
def attach_report(feedback_id: int, payload: Report, user=Depends(require_buyer_api)):
    with get_write_connection() as conn:
        updated = conn.execute("""
            UPDATE website_feedback SET category=?, description=?
            WHERE id=? AND customer=? AND category IS NULL
        """, (payload.category, payload.description, feedback_id, user.id))
        if not updated.rowcount:
            raise HTTPException(409, "Survei tidak tersedia atau sudah memiliki laporan.")
        notify_admins(conn, feedback_id, True)
    return {"id": feedback_id}


@router.get("/admin/masukan", include_in_schema=False)
def feedback_page(request: Request, feedback_id: int | None = Query(None, ge=1),
                  reports: bool = False, page: int = Query(1, ge=1, le=1000000),
                  user=Depends(require_admin_page)):
    size = 10
    query = """
        SELECT f.*, u.full_name, datetime(f.created, '+8 hours') AS submitted_wita
        FROM website_feedback f JOIN users u ON u.id=f.customer
    """
    args = []
    if feedback_id is not None:
        query += " WHERE f.id=?"
        args.append(feedback_id)
    elif reports:
        query += " WHERE f.category IS NOT NULL"
    with get_read_connection() as conn:
        rows = conn.execute(query + " ORDER BY f.id DESC LIMIT ? OFFSET ?",
                            (*args, size + 1, 0 if feedback_id else (page - 1) * size)).fetchall()
    return pages.TemplateResponse(request=request, name="admin_masukan.html", context={
        "admin_name": user.full_name, "admin_email": user.email, "questions": QUESTIONS,
        "feedback": rows[:size], "feedback_id": feedback_id, "reports": reports,
        "page": page, "has_more": len(rows) > size,
    })
