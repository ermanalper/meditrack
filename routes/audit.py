from datetime import date

from flask import Blueprint, render_template, request

import db
from auth import role_required

bp = Blueprint("audit", __name__)


@bp.get("/audit")
@role_required("clinic_manager")
def index():
    filters = {
        "operation": request.args.get("operation") or None,
        "record_id": request.args.get("record_id", "").strip() or None,
        "changed_by": request.args.get("changed_by", "").strip() or None,
        "from_date": request.args.get("from_date", type=date.fromisoformat),
        "to_date": request.args.get("to_date", type=date.fromisoformat),
    }
    return render_template("audit.html", entries=db.get_audit_log(**filters), filters=filters)
