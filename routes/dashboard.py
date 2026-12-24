from flask import Blueprint, render_template

import db
from auth import role_required

bp = Blueprint("dashboard", __name__)


@bp.get("/dashboard")
@role_required("clinic_manager")
def index():
    return render_template("dashboard.html", branches=db.get_branch_summary(), income=db.get_monthly_income(),
                           stock=db.get_critical_stock(), chains=db.get_rescheduled_chains())
