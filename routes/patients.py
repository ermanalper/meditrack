from datetime import date

import pyodbc
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
from auth import get_current_user, role_required

bp = Blueprint("patients", __name__)

SEXES = ["F", "M"]
BLOOD_TYPES = ["0+", "0-", "A+", "A-", "B+", "B-", "AB+", "AB-"]
TEXT_FIELDS = ["IdentityNo", "FirstName", "LastName", "Sex", "Email", "Street", "District", "City",
               "PostalCode", "BloodType"]
OPTIONAL_FIELDS = ["Email", "BloodType"]


@bp.get("/patients")
@role_required("receptionist")
def index():
    return render_template("patients.html", patients=db.get_patients())


@bp.get("/patients/new")
@role_required("receptionist")
def new():
    return show_form(None, {})


@bp.get("/patients/<int:patient_id>/edit")
@role_required("receptionist")
def edit(patient_id):
    patient = db.get_patient(patient_id)
    if patient is None:
        abort(404)
    patient["IdentityNo"] = None  # the view gives it masked, it must not be saved back
    return show_form(patient_id, patient)


@bp.post("/patients/new")
@role_required("receptionist")
def new_post():
    return save(None)


@bp.post("/patients/<int:patient_id>/edit")
@role_required("receptionist")
def edit_post(patient_id):
    return save(patient_id)


@bp.post("/patients/<int:patient_id>/delete")
@role_required("receptionist")
def delete(patient_id):
    rc = db.delete_patient(patient_id)
    if rc == 0:
        flash("The patient is deleted.")
    elif rc == 2:
        flash("This patient has appointments or insurance policies and cannot be deleted.")
    else:
        flash("This patient does not exist any more.")
    return redirect(url_for("patients.index"))


@bp.get("/my-patients")
@role_required("doctor")
def my_patients():
    return render_template("my_patients.html", patients=db.get_doctor_patients(get_current_user().staff_id))


@bp.get("/my-patients/<int:patient_id>")
@role_required("doctor")
def history(patient_id):
    patient = db.get_doctor_patient(get_current_user().staff_id, patient_id)
    if patient is None:
        abort(403)  # not a patient of this doctor
    return render_template("patient_history.html", patient=patient, records=db.get_patient_history(patient_id))


def show_form(patient_id, patient):
    return render_template("patient_form.html", patient_id=patient_id, patient=patient,
                           sexes=SEXES, blood_types=BLOOD_TYPES)


def save(patient_id):
    patient = {f: request.form.get(f, "").strip() or None for f in TEXT_FIELDS}
    patient["BirthDate"] = request.form.get("BirthDate", type=date.fromisoformat)

    error = find_error(patient_id, patient)
    if error is None:
        try:
            rc, saved_id = db.save_patient(patient_id, patient)
        except pyodbc.IntegrityError as e:  # a CHECK constraint of the table said no
            if "CK_Patient_EmailFormat" in str(e):
                error = "The email address is not valid."
            elif "CK_Patient_BirthDateNotInFuture" in str(e):
                error = "The birth date cannot be in the future."
            else:
                raise
        else:
            if rc == 0:
                flash(f"Patient {saved_id} is saved.")
                return redirect(url_for("patients.index"))
            error = "Another patient has this identity number." if rc == 1 else "This patient does not exist any more."

    flash(error)
    return show_form(patient_id, patient)  # keeps what the user typed


def find_error(patient_id, patient):
    optional = OPTIONAL_FIELDS + (["IdentityNo"] if patient_id else [])  # empty on edit = keep the old number
    if any(value is None for field, value in patient.items() if field not in optional):
        return "Please fill in all required fields."
    number = patient["IdentityNo"]
    if number and not (len(number) == 11 and number.isascii() and number.isdigit()):
        return "The identity number must have 11 digits."
    if patient["Sex"] not in SEXES:
        return "Please choose the sex from the list."
    if patient["BloodType"] and patient["BloodType"] not in BLOOD_TYPES:
        return "Please choose the blood type from the list."
    return None
