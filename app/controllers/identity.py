"""Profile pictures, rental desk details and pickup coordinates."""
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app import avatars
from app.auth import require_admin_api, require_admin_page
from app.controllers.portal import member, pages
from app.images import photo
from app.database import get_read_connection, get_write_connection

router = APIRouter(tags=["Profil dan peta"])


@router.get("/api/v1/identity")
def identity(request: Request, user=Depends(member)):
    with get_read_connection() as conn:
        pic = conn.execute("SELECT version FROM profile_photos WHERE user_id=?", (user.id,)).fetchone()
    return {"id": user.id, "name": user.full_name, "avatar": pic["version"] if pic else None,
            "can_share": bool(avatars.can_share(request, user))}


@router.get("/api/v1/avatars/{uid}")
def avatar(uid: int, user=Depends(member)):
    with get_read_connection() as conn:
        row = conn.execute("""SELECT p.jpeg FROM profile_photos p JOIN users u ON p.user_id=u.id
                           WHERE u.id=? AND u.is_active=1 AND (u.id=? OR u.role='admin' OR ?)""",
                           (uid, user.id, user.role == "admin")).fetchone()
    if not row or not row["jpeg"]:
        raise HTTPException(404, "Foto tidak tersedia.")
    return Response(content=row["jpeg"], media_type="image/jpeg")


@router.post("/api/v1/avatars")
def upload_avatar(request: Request, image: UploadFile = File(...), share: bool = Form(False),
                  user=Depends(member)):
    if share and not avatars.can_share(request, user):
        raise HTTPException(403, "Hanya akun demo di komputer lokal dapat menyimpan salinan foto demo.")
    jpeg = photo(image, avatar=True)
    with get_write_connection() as conn:
        version = avatars.save_photo(conn, user.id, jpeg, share)
        if user.role == "customer":
            conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address)
                            VALUES (?, 'AVATAR_UPDATED', 'profile_photos', ?, ?)""",
                         (user.id, str(user.id), request.client.host if request.client else "unknown"))
        if share:
            try:
                avatars.publish_demo(user.email, jpeg)
            except OSError:
                raise HTTPException(409, "Folder foto demo tidak dapat ditulis. Simpan tanpa berbagi.")
    return {"avatar": version, "shared": share}


@router.delete("/api/v1/avatars")
def remove_avatar(request: Request, user=Depends(member)):
    with get_write_connection() as conn:
        # Keep a local override so a previously shared image stays hidden on restart.
        avatars.save_photo(conn, user.id, b"", False)
        if user.role == "customer":
            conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address)
                            VALUES (?, 'AVATAR_REMOVED', 'profile_photos', ?, ?)""",
                         (user.id, str(user.id), request.client.host if request.client else "unknown"))
    return {"removed": True}


class Point(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)
    latitude: Annotated[float, Field(ge=-85, le=85)]
    longitude: Annotated[float, Field(ge=-180, le=180)]
    address: str = Field(min_length=5, max_length=300)


class AdminProfile(Point):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(pattern=r"^\+?[0-9]{8,20}$")
    bio: str = Field(max_length=250)
    hours: str = Field(max_length=100)


@router.get("/admin/profil", include_in_schema=False)
def admin_profile_page(request: Request, user=Depends(require_admin_page)):
    with get_read_connection() as conn:
        profile = conn.execute("SELECT * FROM admin_profiles WHERE user_id=?", (user.id,)).fetchone()
        locations = conn.execute("""SELECT l.id,l.name,l.address,p.latitude,p.longitude,p.confirmed
                                    FROM pickup_locations l LEFT JOIN pickup_points p ON p.location_id=l.id
                                    WHERE l.is_active=1 ORDER BY l.id""").fetchall()
    return pages.TemplateResponse(request=request, name="admin_profil.html",
                                  context={"user": user, "profile": profile, "locations": locations})


@router.put("/api/v1/admin/profile")
def update_admin(payload: AdminProfile, user=Depends(require_admin_api)):
    with get_write_connection() as conn:
        conn.execute("""UPDATE users SET full_name=?,phone=?,updated_at=datetime('now')
                        WHERE id=? AND role='admin'""", (payload.name, payload.phone, user.id))
        conn.execute("""INSERT INTO admin_profiles(user_id,bio,hours,address,latitude,longitude)
                        VALUES (?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
                        bio=excluded.bio,hours=excluded.hours,address=excluded.address,
                        latitude=excluded.latitude,longitude=excluded.longitude""",
                     (user.id, payload.bio, payload.hours, payload.address, payload.latitude, payload.longitude))
    return {"message": "Profil admin tersimpan."}


@router.put("/api/v1/admin/pickup-points/{location_id}")
def update_point(location_id: int, payload: Point, request: Request, user=Depends(require_admin_api)):
    with get_write_connection() as conn:
        found = conn.execute("UPDATE pickup_locations SET address=? WHERE id=? AND is_active=1",
                             (payload.address, location_id))
        if not found.rowcount:
            raise HTTPException(404, "Lokasi pengambilan tidak ditemukan.")
        conn.execute("""INSERT INTO pickup_points(location_id,latitude,longitude,confirmed)
                        VALUES (?,?,?,1) ON CONFLICT(location_id) DO UPDATE SET
                        latitude=excluded.latitude,longitude=excluded.longitude,confirmed=1""",
                     (location_id, payload.latitude, payload.longitude))
        conn.execute("""INSERT INTO audit_logs(user_id,action,target_table,target_id,ip_address,details)
                        VALUES (?,'UPDATE_PICKUP','pickup_locations',?,?,'Titik pengambilan diperbarui')""",
                     (user.id, str(location_id), request.client.host if request.client else "unknown"))
    return {"message": "Alamat dan pin pengambilan tersimpan."}
