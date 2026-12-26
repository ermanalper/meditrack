from flask import Flask, flash, redirect, render_template, request, url_for
from routes import appointments, audit, dashboard, patients, purchasing, staff

import config
import db
from auth import get_current_user, login_required, login_user, logout_user, verify_password
from menu import MENU
from routes import appointments, audit, dashboard, patients, staff
app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # other sites cannot send forms as our user
app.register_blueprint(appointments.bp)
app.register_blueprint(patients.bp)
app.register_blueprint(dashboard.bp)
app.register_blueprint(staff.bp)
app.register_blueprint(audit.bp)
app.register_blueprint(purchasing.bp)


@app.context_processor
def add_menu():
    # every template can use "menu"
    return {"menu": MENU.get(get_current_user().role, [])}

@app.get("/")
@login_required
def home():
    user = get_current_user()
    if user.role in MENU:
        return redirect(url_for(MENU[user.role][0][1]))
    return render_template("home.html", user=user)
@app.get("/login")
def login():
    return render_template("login.html")


@app.post("/login")
def login_post():
    row = db.get_user(request.form["username"].strip())
    if row is None or not row["IsActive"] or not verify_password(request.form["password"], row):
        flash("Wrong username or password.")
        return redirect(url_for("login"))

    db.record_login(row["UserID"]) # to update LastLoginAt
    login_user(row["UserID"], row["Username"], row["Role"], row["StaffID"], row["PatientID"])
    return redirect(url_for("home"))


@app.post("/logout")
def logout():
    logout_user()
    return redirect(url_for("login"))


ERRORS = {
    403: "You do not have permission to open this page.",
    404: "This page or record does not exist.",
    500: "Something went wrong on our side. Please try again later.",
}

@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(500)
def show_error(error):
    return render_template("error.html", message=ERRORS[error.code]), error.code


if __name__ == '__main__':
    app.run()
