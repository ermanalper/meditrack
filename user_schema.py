from dataclasses import dataclass

'''
session["user_id"] = user_id
    session["username"] = username
    session["role"] = role
    session["staff_id"] = staff_id
    session["patient_id"] = patient_id
'''
@dataclass(frozen=True)
class User:
    user_id: int
    username: str
    role : str
    staff_id : int
    patient_id: int