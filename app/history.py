"""Shared helper to read cancelled booking history snapshots from audit_logs."""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional


def load_cancelled_booking_history(
    conn: sqlite3.Connection,
    *,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    user_id: Optional[int] = None,
    limit: Optional[int] = 50,
) -> list[dict[str, Any]]:
    """Return cancelled booking snapshots stored in audit_logs after deletion from bookings."""
    if status_filter is not None and status_filter != "Dibatalkan":
        return []

    rows = conn.execute(
        """
        SELECT a.details,
               CASE WHEN json_valid(a.details) THEN
                   COALESCE(NULLIF(json_extract(a.details, '$.motor_cover_image'), ''), (
                       SELECT mi.image_url
                       FROM motor_images mi
                       WHERE mi.motor_id = json_extract(a.details, '$.motor_id')
                       ORDER BY mi.sort_order, mi.id
                       LIMIT 1
                   ))
               END AS motor_cover_image
        FROM audit_logs a
        WHERE action = 'CANCEL_AND_DELETE_BOOKING'
          AND (? IS NULL OR user_id = ?)
        ORDER BY id DESC
        """,
        (user_id, user_id),
    )

    search_q = search.strip().lower() if search and search.strip() else ""
    items: list[dict[str, Any]] = []

    for row in rows:
        try:
            item = json.loads(row["details"])
        except Exception:
            continue
        if not isinstance(item, dict) or "booking_code" not in item:
            continue

        if search_q:
            haystack = " ".join(
                str(item.get(k, ""))
                for k in ("booking_code", "customer_name", "customer_email", "motor_name")
            ).lower()
            if search_q not in haystack:
                continue

        # Older cancellations may predate the first photo upload for this motor.
        item["motor_cover_image"] = row["motor_cover_image"]
        items.append(item)
        if limit is not None and len(items) >= limit:
            break

    return items


def load_pending_change_requests_map(
    conn: sqlite3.Connection,
    booking_ids: list[int],
) -> dict[int, dict[str, Any]]:
    """Return latest unresolved ('Menunggu Konfirmasi') change requests keyed by booking_id."""
    if not booking_ids:
        return {}

    placeholders = ",".join("?" for _ in booking_ids)
    rows = conn.execute(
        f"""
        SELECT
            cr.id,
            cr.booking_id,
            cr.previous_status,
            cr.requested_motor_id,
            (m.brand || ' ' || m.model) AS requested_motor_name,
            m.plate_number AS requested_plate_number,
            cr.requested_pickup_location_id,
            pl.name AS requested_pickup_location,
            cr.requested_start_date,
            cr.requested_end_date,
            cr.requested_duration_days,
            cr.requested_total_cost,
            cr.requested_notes,
            cr.request_status,
            cr.created_at
        FROM booking_change_requests cr
        INNER JOIN motors m ON cr.requested_motor_id = m.id
        INNER JOIN pickup_locations pl ON cr.requested_pickup_location_id = pl.id
        WHERE cr.booking_id IN ({placeholders})
          AND cr.request_status = 'Menunggu Konfirmasi'
        ORDER BY cr.id DESC
        """,
        booking_ids,
    ).fetchall()

    result: dict[int, dict[str, Any]] = {}
    for row in rows:
        bid = int(row["booking_id"])
        if bid not in result:
            data = dict(row)
            data.pop("booking_id", None)
            result[bid] = data
    return result
