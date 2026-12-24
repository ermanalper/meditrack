from datetime import date

import pyodbc
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
from auth import role_required

bp = Blueprint("staff", __name__)

STAFF_TYPES = ["doctor", "receptionist", "lab_technician", "purchasing_officer", "biomedical_technician",
               "clinic_manager"]
TITLES = ["Dr.", "Uzm. Dr.", "Doç. Dr.", "Prof. Dr."]


@bp.get("/staff")
@role_required("clinic_manager")
def index():
    return render_template("staff.html", staff=db.get_staff())


@bp.get("/staff/new")
@role_required("clinic_manager")
def new():
    return show_form(None, {})


@bp.get("/staff/<int:staff_id>/edit")
@role_required("clinic_manager")
def edit(staff_id):
    member = get_member(staff_id)
    member["IdentityNo"] = None  # the view gives it masked, it must not be saved back
    return show_form(staff_id, member)


@bp.post("/staff/new")
@role_required("clinic_manager")
def new_post():
    return save(None, request.form.get("StaffType"))


@bp.post("/staff/<int:staff_id>/edit")
@role_required("clinic_manager")
def edit_post(staff_id):
    return save(staff_id, get_member(staff_id)["StaffType"])  # the type never changes


@bp.post("/staff/<int:staff_id>/delete")
@role_required("clinic_manager")
def delete(staff_id):
    rc = db.delete_staff(staff_id)
    if rc == 0:
        flash("The staff member is deactivated and cannot log in any more.")
    elif rc == 1:
        flash("This person manages a branch and cannot be deactivated.")
    elif rc == 2:
        flash("This doctor has upcoming appointments. Postpone or cancel them first.")
    else:
        flash("This staff member does not exist or is already inactive.")
    return redirect(url_for("staff.index"))


def get_member(staff_id):
    member = db.get_staff_member(staff_id)
    if member is None:
        abort(404)
    return member


def show_form(staff_id, member):
    return render_template("staff_form.html", staff_id=staff_id, member=member, staff_types=STAFF_TYPES,
                           titles=TITLES, branches=db.get_branch_summary())


def save(staff_id, staff_type):
    member = {f: request.form.get(f, "").strip() or None
              for f in ["IdentityNo", "FirstName", "LastName", "Email", "Specialty", "Title"]}
    member["StaffType"] = staff_type
    member["HireDate"] = request.form.get("HireDate", type=date.fromisoformat)
    member["BranchID"] = request.form.get("BranchID", type=int)
    if staff_type != "doctor":  # only doctors have these; the empty title is '' in the table
        member["Specialty"], member["Title"] = None, ""

    error = find_error(staff_id, member)
    if error is None:
        try:
            rc, saved_id = db.save_staff(staff_id, member)
        except pyodbc.IntegrityError as e:  # a CHECK constraint of the table said no
            if "CK_Staff_EmailFormat" not in str(e):
                raise
            error = "The email address is not valid."
        else:
            if rc == 0:
                flash(f"Staff member {saved_id} is saved.")
                return redirect(url_for("staff.index"))
            error = {1: "Another staff member has this identity number.",
                     2: "This person manages a branch and cannot move to another one.",
                     3: "This staff member does not exist any more."}[rc]

    flash(error)
    return show_form(staff_id, member)  # keeps what the user typed


def find_error(staff_id, member):
    required = ["FirstName", "LastName", "Email", "HireDate", "BranchID"]
    if staff_id is None:
        required.append("IdentityNo")  # empty on edit = keep the old number
    if any(member[f] is None for f in required):
        return "Please fill in all required fields."
    number = member["IdentityNo"]
    if number and not (len(number) == 11 and number.isascii() and number.isdigit()):
        return "The identity number must have 11 digits."
    if member["StaffType"] not in STAFF_TYPES:
        return "Please choose the staff type from the list."
    if member["StaffType"] == "doctor" and (member["Specialty"] is None or member["Title"] not in TITLES):
        return "A doctor needs a specialty and a title."
    return None
