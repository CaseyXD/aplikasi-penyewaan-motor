"""Pydantic v2 response & validation schemas (aligned with WP 2.1.3 & 3.3.2)."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

BookingStatus = Literal["Menunggu", "Dikonfirmasi", "Berjalan", "Selesai", "Dibatalkan"]
MotorStatus = Literal["Tersedia", "Disewa", "Perawatan"]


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


class RecentBookingItem(BaseModel):
    id: int
    booking_code: str
    customer_name: str
    customer_phone: str
    motor_name: str
    plate_number: str
    pickup_location: str
    start_date: str
    end_date: str
    duration_days: int
    total_cost: int
    status: BookingStatus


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


class AdminDashboardResponse(BaseModel):
    kpi: DashboardKPI
    recent_bookings: list[RecentBookingItem]
    fleet_overview: list[FleetOverviewItem]
    security_posture: SecurityPostureSummary
    gantt_phase_info: dict[str, str] = Field(default_factory=dict)
