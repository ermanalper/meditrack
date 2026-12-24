from datetime import date

from flask import Blueprint, render_template, request

import db
from auth import get_current_user, role_required

bp = Blueprint("appointments", __name__)

STATUSES = ["scheduled", "completed", "cancelled", "no_show"]
PAGE_SIZE = 20


@bp.get("/appointments")
@role_required("receptionist", "doctor", "clinic_manager", "patient")
def index():
    user = get_current_user()
    filters = {
        "patient": request.args.get("patient") or None,
        "status": request.args.get("status") or None,
        "from_date": request.args.get("from_date", type=date.fromisoformat),
        "to_date": request.args.get("to_date", type=date.fromisoformat),
        "sort": request.args.get("sort", "date"),
        "direction": request.args.get("direction", "DESC"),
    }
    page = max(request.args.get("page", 1, type=int), 1)

    rows, total = db.search_appointments(
        filters["patient"],
        user.patient_id if user.role == "patient" else None,  # a patient sees only their own
        user.staff_id if user.role == "doctor" else None,  # a doctor sees only their own
        filters["status"], filters["from_date"], filters["to_date"],
        filters["sort"], filters["direction"], page, PAGE_SIZE)

    return render_template("appointments.html", rows=rows, total=total, page=page,
                           last_page=max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1),
                           filters=filters, statuses=STATUSES)
