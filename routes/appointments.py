from datetime import date, datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
from auth import get_current_user, role_required

bp = Blueprint("appointments", __name__)

STATUSES = ["scheduled", "completed", "cancelled", "no_show"]
PAGE_SIZE = 20
CHANNELS = ["reception", "phone"]  # "online" is for patients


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


@bp.get("/appointments/new")
@role_required("receptionist")
def new():
    doctor_id = request.args.get("doctor_id", type=int)
    day = request.args.get("day", type=date.fromisoformat)

    slots = []
    if doctor_id and day:
        slots = [s for s in db.get_free_slots(doctor_id, day, day) if s["SlotStart"] > datetime.now()]

    return render_template("new_appointment.html", doctors=db.get_doctors(), patients=db.get_patients(),
                           slots=slots, doctor_id=doctor_id, day=day, channels=CHANNELS)


@bp.post("/appointments/new")
@role_required("receptionist")
def new_post():
    patient_id = request.form.get("patient_id", type=int)
    doctor_id = request.form.get("doctor_id", type=int)
    start = request.form.get("start", type=datetime.fromisoformat)
    channel = request.form.get("channel")
    if not patient_id or not doctor_id or not start or channel not in CHANNELS:
        abort(400)  # the form always sends these

    rc, appointment_id = db.book_appointment(patient_id, doctor_id, start, channel, get_current_user().staff_id)
    if rc == 0:
        flash(f"Appointment {appointment_id} is booked.")
        return redirect(url_for("appointments.index"))

    flash("This time is in the past." if rc == 1 else "This slot is not free any more. Please choose another one.")
    return redirect(url_for("appointments.new", doctor_id=doctor_id, day=start.date()))
