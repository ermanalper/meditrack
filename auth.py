from functools import wraps

from flask import session, redirect, url_for, abort

from user_schema import User


def login_user(user_id: int, username: str, role:str, staff_id: int = -1, patient_id: int = -1) -> None:
    session.clear()
    session["user_id"] = user_id
    session["username"] = username
    session["role"] = role
    session["staff_id"] = staff_id
    session["patient_id"] = patient_id

def logout_user() -> None:
    session.clear()

def get_current_user() -> User:
    return User(
        user_id=session.get("user_id"),
        username=session.get("username"),
        role=session.get("role"),
        staff_id=session.get("staff_id"),
        patient_id=session.get("patient_id")
    )

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login")) # TODO login page
        return f(*args, **kwargs)
    return decorated_function

def role_required(*allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login")) # TODO login page
            if session.get("role") not in allowed_roles:
                abort(403)  # Forbidden
            return f(*args, **kwargs)
        return decorated_function
    return decorator