"""Pydantic v2 response & validation schemas (aligned with WP 2.1.3 & 3.3.2)."""

from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

BookingStatus = Literal["Menunggu", "Dikonfirmasi", "Berjalan", "Selesai", "Dibatalkan"]
MotorStatus = Literal["Tersedia", "Disewa", "Perawatan"]
TransmissionType = Literal["Automatic", "Manual"]
UserRole = Literal["admin", "customer"]
NotificationEventType = Literal["PESANAN_BARU", "PEMBATALAN", "UBAH_JADWAL"]
ChangeRequestStatus = Literal["Menunggu Konfirmasi", "Disetujui", "Ditolak"]
PaymentMethodType = Literal[
    "Transfer Bank - Virtual Account",
    "QRIS",
    "E-Wallet",
    "Kartu Kredit/Debit",
    "Bayar di Tempat (COD)",
]
PaymentStatusType = Literal["Menunggu Pembayaran", "Lunas"]
DocumentValidationStatus = Literal["Valid", "Menunggu Validasi", "Ditolak"]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^[0-9+\-\s()]{8,25}$")


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class OrderStatusSummary(BaseModel):
    Menunggu: int = 0
    Dikonfirmasi: int = 0
    Berjalan: int = 0
    Selesai: int = 0
    Dibatalkan: int = 0


class FleetStatusSummary(BaseModel):
    Tersedia: int = 0
    Disewa: int = 0
    Perawatan: int = 0
    total_units: int = 0


class DashboardKPI(BaseModel):
    total_orders: int
    active_orders: int
    pending_orders: int
    total_revenue_idr: int
    total_customers: int
    orders_by_status: OrderStatusSummary
    fleet_by_status: FleetStatusSummary


class BookingChangeRequestInfo(BaseModel):
    id: int
    previous_status: Literal["Menunggu", "Dikonfirmasi"]
    requested_motor_id: int
    requested_motor_name: str
    requested_plate_number: str
    requested_pickup_location_id: int
    requested_pickup_location: str
    requested_start_date: str
    requested_end_date: str
    requested_duration_days: int
    requested_total_cost: int
    requested_notes: str
    request_status: ChangeRequestStatus
    created_at: str


class RecentBookingItem(BaseModel):
    created_at: Optional[str] = None
    paid_at: Optional[str] = None
    daily_rate_snapshot: Optional[int] = None
    pickup_address: Optional[str] = None
    user_id: Optional[int] = None
    avatar: Optional[str] = None
    motor_cover_image: Optional[str] = None
    payment_method: Optional[str] = None
    payment_channel: Optional[str] = None
    notes: Optional[str] = None
    payment_status: Optional[PaymentStatusType] = None
    document_id: Optional[int] = None
    account_document_status: Optional[str] = None
    id: int
    booking_code: str
    customer_name: str
    customer_phone: str
    motor_name: str
    plate_number: str
    motor_status: Optional[MotorStatus] = None
    pickup_location: str
    start_date: str
    end_date: str
    duration_days: int
    total_cost: int
    status: BookingStatus
    pending_change_request: Optional[BookingChangeRequestInfo] = None


class FleetOverviewItem(BaseModel):
    id: int
    plate_number: str
    brand: str
    model: str
    category_name: str
    daily_rate: int
    status: MotorStatus


class SecurityPostureSummary(BaseModel):
    db_engine: str
    db_location: str
    journal_mode: str
    foreign_keys_enabled: bool
    read_only_dashboard_queries: bool
    password_hashing: str
    rate_limit_rule: str
    recent_audit_events: int


class AdminNotificationItem(BaseModel):
    id: int
    event_type: NotificationEventType
    booking_code: str
    title: str
    message: str
    is_read: bool
    created_at: str


class AdminDashboardResponse(BaseModel):
    kpi: DashboardKPI
    recent_bookings: list[RecentBookingItem]
    running_bookings: list[RecentBookingItem] = Field(default_factory=list)
    fleet_overview: list[FleetOverviewItem]
    security_posture: SecurityPostureSummary
    notifications: list[AdminNotificationItem] = Field(default_factory=list)
    notification_count: int = 0
    notification_page: int = 1
    notification_pages: int = 1
    unread_notification_count: int = 0
    gantt_phase_info: dict[str, str] = Field(default_factory=dict)


# --- Fitur Autentikasi & RBAC ---


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_login_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Format email tidak valid.")
        return cleaned


class RegisterBuyerRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=120)
    phone: str = Field(..., min_length=8, max_length=25)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Nama lengkap minimal 2 karakter.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_reg_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Format email tidak valid.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_reg_phone(cls, value: str) -> str:
        cleaned = value.strip()
        if not _PHONE_RE.match(cleaned):
            raise ValueError("Format nomor telepon tidak valid.")
        return cleaned


class AuthUserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    phone: str
    role: UserRole


class AuthLoginResponse(BaseModel):
    message: str
    redirect_to: str
    user: AuthUserResponse


# --- Fitur 11: Katalog & Pencarian Motor ---


class MotorCategoryItem(BaseModel):
    id: int
    name: str
    description: str


class PickupLocationItem(BaseModel):
    id: int
    name: str
    area: str
    address: str


class MotorBookedRange(BaseModel):
    start_date: str
    end_date: str
    status: BookingStatus


class MotorCatalogItem(BaseModel):
    id: int
    category_id: int
    category_name: str
    plate_number: str
    brand: str
    model: str
    year: int
    cc: int
    transmission: TransmissionType
    daily_rate: int
    status: MotorStatus
    specs_summary: str
    description: str = ""
    description_en: str = ""
    cover_image: Optional[str] = None
    available_for_dates: bool = True


class MotorDetailResponse(MotorCatalogItem):
    rental_count: int = Field(ge=0)
    category_description: str
    images: list[str] = Field(default_factory=list)
    booked_ranges: list[MotorBookedRange] = Field(default_factory=list)


class MotorFilterOptionsResponse(BaseModel):
    categories: list[MotorCategoryItem]
    transmissions: list[TransmissionType]
    statuses: list[MotorStatus]
    min_daily_rate: int
    max_daily_rate: int


class MotorCatalogResponse(BaseModel):
    items: list[MotorCatalogItem]
    total: int
    available_count: int


# --- Fitur 12: Pemesanan & Penyewaan ---


class BookingCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=100)
    customer_email: str = Field(..., min_length=5, max_length=120)
    customer_phone: str = Field(..., min_length=8, max_length=25)
    motor_id: int = Field(..., ge=1)
    pickup_location_id: int = Field(..., ge=1)
    start_date: date
    end_date: date
    notes: str = Field(default="", max_length=300)
    payment_method: PaymentMethodType = Field(default="Transfer Bank - Virtual Account")
    payment_channel: str = Field(default="BCA Virtual Account", min_length=2, max_length=60)

    @field_validator("payment_channel")
    @classmethod
    def clean_payment_channel(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned or "BCA Virtual Account"

    @field_validator("customer_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Nama pelanggan minimal 2 karakter.")
        return cleaned

    @field_validator("customer_email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Format email tidak valid.")
        return cleaned

    @field_validator("customer_phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        cleaned = value.strip()
        if not _PHONE_RE.match(cleaned):
            raise ValueError("Format nomor telepon tidak valid.")
        return cleaned

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_date_range(self) -> "BookingCreateRequest":
        if self.end_date <= self.start_date:
            raise ValueError("Tanggal selesai harus setelah tanggal mulai.")
        if (self.end_date - self.start_date).days > 60:
            raise ValueError("Durasi sewa maksimal 60 hari per pemesanan.")
        return self


class BookingCancelRequest(BaseModel):
    customer_email: str = Field(..., min_length=5, max_length=120)
    reason: Optional[str] = Field(default="", max_length=200)

    @field_validator("customer_email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Format email tidak valid.")
        return cleaned


class BookingItem(BaseModel):
    id: int
    booking_code: str
    customer_name: str
    customer_email: str
    customer_phone: str
    motor_id: int
    motor_name: str
    plate_number: str
    motor_status: Optional[MotorStatus] = None
    motor_year: Optional[int] = None
    motor_cc: Optional[int] = None
    motor_transmission: Optional[TransmissionType] = None
    motor_cover_image: Optional[str] = None
    category_name: str
    pickup_location_id: int
    pickup_location: str
    pickup_area: str
    pickup_address: str = ""
    pickup_latitude: Optional[float] = None
    pickup_longitude: Optional[float] = None
    pickup_confirmed: bool = False
    start_date: str
    end_date: str
    duration_days: int
    daily_rate_snapshot: int
    total_cost: int
    status: BookingStatus
    notes: str
    payment_method: str = "Transfer Bank - Virtual Account"
    payment_channel: str = "BCA Virtual Account"
    payment_status: str = "Menunggu Pembayaran"
    payment_reference: str = ""
    paid_at: Optional[str] = None
    document_status: str = "Valid"
    created_at: str
    can_auto_cancel: bool = False
    pending_change_request: Optional[BookingChangeRequestInfo] = None


class BookingListResponse(BaseModel):
    items: list[BookingItem]
    total: int


class BookingCreateResponse(BaseModel):
    message: str
    booking: BookingItem


class BookingUpdateRequest(BaseModel):
    motor_id: int = Field(..., ge=1)
    pickup_location_id: int = Field(..., ge=1)
    start_date: date
    end_date: date
    notes: str = Field(default="", max_length=300)
    payment_method: PaymentMethodType = Field(default="Transfer Bank - Virtual Account")
    payment_channel: str = Field(default="BCA Virtual Account", min_length=2, max_length=60)

    @field_validator("payment_channel")
    @classmethod
    def clean_payment_channel(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned or "BCA Virtual Account"

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_date_range(self) -> "BookingUpdateRequest":
        if self.end_date <= self.start_date:
            raise ValueError("Tanggal selesai harus setelah tanggal mulai.")
        if (self.end_date - self.start_date).days > 60:
            raise ValueError("Durasi sewa maksimal 60 hari per pemesanan.")
        return self


class BookingDeleteResponse(BaseModel):
    message: str
    booking_code: str


class ProfileUpdateRequest(BaseModel):
    current_password: Optional[str] = Field(default=None, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=120)
    phone: str = Field(..., min_length=8, max_length=25)
    new_password: Optional[str] = Field(default=None, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Nama minimal 2 karakter.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Format email tidak valid.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        cleaned = value.strip()
        if not _PHONE_RE.match(cleaned):
            raise ValueError("Format nomor telepon tidak valid.")
        return cleaned

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        if len(value) < 8:
            raise ValueError("Password baru minimal 8 karakter.")
        return value


class AccountDeleteRequest(BaseModel):
    current_password: Optional[str] = Field(default=None, max_length=128)
    confirmation: str = Field(..., min_length=1, max_length=20)

    @field_validator("confirmation")
    @classmethod
    def validate_confirmation(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if cleaned != "HAPUS":
            raise ValueError("Ketik HAPUS untuk mengonfirmasi penghapusan akun.")
        return cleaned


class BookingChangeSubmitResponse(BaseModel):
    message: str
    booking: BookingItem


class AdminBookingActionResponse(BaseModel):
    message: str
    booking_code: str
    booking_status: BookingStatus
    motor_status: MotorStatus


class PaymentDebugResponse(BaseModel):
    message: str
    booking: BookingItem
