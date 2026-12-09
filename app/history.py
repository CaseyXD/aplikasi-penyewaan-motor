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
    email: Optional[str] = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Return cancelled booking snapshots stored in audit_logs after deletion from bookings."""
    if status_filter is not None and status_filter != "Dibatalkan":
        return []

    rows = conn.execute(
        """
        SELECT details
        FROM audit_logs
        WHERE action = 'CANCEL_AND_DELETE_BOOKING'
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()

    search_q = search.strip().lower() if search and search.strip() else ""
    email_q = email.strip().lower() if email and email.strip() else ""
    items: list[dict[str, Any]] = []

    for row in rows:
        try:
            item = json.loads(row["details"])
        except Exception:
            continue
        if not isinstance(item, dict) or "booking_code" not in item:
            continue

        if email_q and str(item.get("customer_email", "")).lower() != email_q:
            continue

        if search_q:
            haystack = " ".join(
                str(item.get(k, ""))
                for k in ("booking_code", "customer_name", "customer_email", "motor_name")
            ).lower()
            if search_q not in haystack:
                continue

        items.append(item)

    return items
