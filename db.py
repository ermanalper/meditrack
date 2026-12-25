from contextlib import closing
from datetime import date, datetime
from typing import Any
from decimal import Decimal

import pyodbc
from flask import has_request_context, session

import config

Row = dict[str, Any]

def get_connection():
    conn = pyodbc.connect(config.DB_CONNECTION, autocommit=True)
    if has_request_context() and "username" in session:
        # only a name for AuditLog.ChangedBy, it gives no permissions
        conn.execute("EXEC sp_set_session_context N'AppUser', ?", session["username"])
    return conn

def query(sql: str, *params: Any) -> list[Row]:
    with closing(get_connection()) as conn:
        cursor = conn.execute(sql, *params)
        columns = [c[0] for c in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

def call(proc: str, *params: Any, returns_id: bool = False) -> tuple[int, int | None]:
    args = ["?"] * len(params)
    if returns_id:
        args.append("@id OUTPUT")

    # rc : return code
    sql = f"""SET NOCOUNT ON;  
        DECLARE @rc int, @id int;
        EXEC @rc = dbo.{proc} {", ".join(args)};
        SELECT @rc, @id;"""
    with closing(get_connection()) as conn:
        rc, new_id = conn.execute(sql, *params).fetchone() # .execute() replaces ?s with params
        return rc, new_id

def get_user(username: str) -> Row | None:
    rows = query("""SELECT UserID, Username, PasswordHash, PasswordSalt,
                           Role, StaffID, PatientID, IsActive
                    FROM dbo.UserAccount WHERE Username = ?""", username)
    if (len(rows) > 1):
        raise Exception("Multiple users with the same username")
    return rows[0] if rows else None
# VIEWS BEGIN
def get_patients() -> list[Row]:
    return query("SELECT * FROM dbo.vw_PatientsWoIdNo ORDER BY FirstName, LastName")

def get_patient(patient_id: int) -> Row | None:
    rows = query("SELECT * FROM dbo.vw_PatientsWoIdNo WHERE PatientID = ?", patient_id)
    return rows[0] if rows else None

def get_doctors() -> list[Row]:
    return query("""SELECT * FROM dbo.vw_StaffList
                    WHERE StaffType = 'doctor' AND IsActive = 1 ORDER BY FirstName, LastName""")

def get_appointment(appointment_id: int) -> Row | None:
    rows = query("SELECT * FROM dbo.vw_AppointmentDetails WHERE AppointmentID = ?", appointment_id)
    return rows[0] if rows else None

def get_doctor_patients(doctor_id: int) -> list[Row]:
    return query("SELECT * FROM dbo.vw_DoctorPatients WHERE DoctorID = ? ORDER BY FirstName, LastName", doctor_id)

def get_doctor_patient(doctor_id: int, patient_id: int) -> Row | None:
    # None = this patient is not a patient of this doctor
    rows = query("SELECT * FROM dbo.vw_DoctorPatients WHERE DoctorID = ? AND PatientID = ?", doctor_id, patient_id)
    return rows[0] if rows else None

def get_branch_summary() -> list[Row]:
    return query("SELECT * FROM dbo.vw_BranchAppointmentsSummary ORDER BY BranchName")

def get_monthly_income() -> list[Row]:
    # only the month totals of the ROLLUP; the 'TOTAL' row sorts last
    return query("""SELECT * FROM dbo.vw_MonthlyIncome
                    WHERE Branch = 'All branches' AND Specialty = 'All specialties' ORDER BY [Month]""")

def get_critical_stock() -> list[Row]:
    # the view has one row per supplier, 1 = the cheapest
    return query("SELECT * FROM dbo.vw_CriticalStock WHERE PriceRank = 1 ORDER BY Branch, Item")

def get_rescheduled_chains() -> list[Row]:
    return query("SELECT * FROM dbo.vw_RescheduledAppointmentsChain ORDER BY FirstAppointmentID, Level")

def get_staff() -> list[Row]:
    return query("SELECT * FROM dbo.vw_StaffList ORDER BY IsActive DESC, FirstName, LastName")

def get_staff_member(staff_id: int) -> Row | None:
    rows = query("SELECT * FROM dbo.vw_StaffList WHERE StaffID = ?", staff_id)
    return rows[0] if rows else None

def get_audit_log(operation: str | None, record_id: str | None, changed_by: str | None,
                  from_date: date | None, to_date: date | None) -> list[Row]:
    # shortcut: shows the newest 200 entries, add paging when that is not enough
    return query("""DECLARE @op varchar(10) = ?, @record varchar(50) = ?, @by nvarchar(128) = ?, @from date = ?, @to date = ?;
                    SELECT TOP (200) * FROM dbo.vw_AuditLog
                    WHERE (@op IS NULL OR Operation = @op) AND (@record IS NULL OR RecordID = @record)
                      AND (@by IS NULL OR ChangedBy = @by) AND (@from IS NULL OR ChangedAt >= @from)
                      AND (@to IS NULL OR ChangedAt < DATEADD(day, 1, @to))
                    ORDER BY AuditID DESC""", operation, record_id, changed_by, from_date, to_date)


def get_open_order_lines() -> list[Row]:
    # lines of the orders that can still be received
    return query("""SELECT * FROM dbo.vw_PurchaseOrderLines
                    WHERE Status IN ('sent', 'partially_received')
                    ORDER BY ExpectedDate, PurchaseOrderID, Item""")

def get_order_line(order_id: int, item_id: int) -> Row | None:
    rows = query("SELECT * FROM dbo.vw_PurchaseOrderLines WHERE PurchaseOrderID = ? AND ItemID = ?",
                 order_id, item_id)
    return rows[0] if rows else None

def get_suppliers() -> list[Row]:
    return query("SELECT * FROM dbo.vw_SupplierList ORDER BY Name")

def get_supplier(supplier_id: int) -> Row | None:
    rows = query("SELECT * FROM dbo.vw_SupplierList WHERE SupplierID = ?", supplier_id)
    return rows[0] if rows else None
# VIEWS END

# STORED PROCEDURES BEGIN
def search_appointments(patient_name: str | None, patient_id: int | None, doctor_id: int | None,
                        status: str | None, from_date: date | None, to_date: date | None, sort: str, direction: str,
                        page: int, page_size: int) -> tuple[list[Row], int]:
    sql = """SET NOCOUNT ON;
        DECLARE @total int;
        EXEC dbo.sp_SearchAppointments @PatientName = ?, @PatientID = ?, @DoctorID = ?, @Status = ?,
            @FromDate = ?, @ToDate = ?, @SortBy = ?, @SortDir = ?, @PageNumber = ?, @PageSize = ?, @TotalRows = @total OUTPUT;
        SELECT @total;"""
    with closing(get_connection()) as conn:
        cursor = conn.execute(sql, patient_name, patient_id, doctor_id, status, from_date, to_date,
                              sort, direction, page, page_size)
        columns = [c[0] for c in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        cursor.nextset()  # second result: SELECT @total
        return rows, cursor.fetchone()[0]

def record_login(user_id: int) -> None:
    call("sp_RecordLogin", user_id)

'''
@PatientID int,
@DoctorID int,
@AppointmentStart datetime2,
@Channel varchar(20),
@RegisteredByStaffID int = NULL,
@AppointmentID int OUTPUT
'''
def book_appointment(patient_id: int, doctor_id: int, appointment_start: datetime, channel: str,
                     registered_by_staff_id: int | None) -> tuple[int, int | None]:
    # return code: 0 = booked, 1 = past time, 2 = slot is not free; the id is None if not booked
    return call("sp_BookAppointment", patient_id, doctor_id, appointment_start, channel,
                registered_by_staff_id, returns_id=True)

def postpone_appointment(appointment_id: int, new_start: datetime) -> tuple[int, int | None]:
    # return code: 0 = postponed, 1 = past time, 2 = slot is not free, 3 = not found or not scheduled
    # the id is the new appointment; the old one is cancelled
    return call("sp_PostponeAppointment", appointment_id, new_start, returns_id=True)

def cancel_appointment(appointment_id: int, reason: str) -> int:
    # return code: 0 = cancelled, 1 = invalid reason, 3 = not found or not scheduled
    return call("sp_CancelAppointment", appointment_id, reason)[0]

def save_patient(patient_id: int | None, p: Row) -> tuple[int, int | None]:
    # patient_id None = add; IdentityNo None on edit = keep the old number
    # return code: 0 = saved, 1 = identity number belongs to another patient, 3 = not found
    return call("sp_SavePatient", patient_id, p["IdentityNo"], p["FirstName"], p["LastName"], p["BirthDate"],
                p["Sex"], p["Email"], p["Street"], p["District"], p["City"], p["PostalCode"], p["BloodType"],
                returns_id=True)

def delete_patient(patient_id: int) -> int:
    # return code: 0 = deleted, 2 = has appointments or policies, 3 = not found
    return call("sp_DeletePatient", patient_id)[0]

def save_staff(staff_id: int | None, s: Row) -> tuple[int, int | None]:
    # staff_id None = add; IdentityNo None on edit = keep the old number
    # return code: 0 = saved, 1 = identity number is taken, 2 = branch manager cannot move, 3 = not found
    return call("sp_SaveStaff", staff_id, s["IdentityNo"], s["FirstName"], s["LastName"], s["StaffType"],
                s["Specialty"], s["Title"], s["Email"], s["HireDate"], s["BranchID"], returns_id=True)

def delete_staff(staff_id: int) -> int:
    # return code: 0 = deactivated, 1 = manages a branch, 2 = has upcoming appointments, 3 = not found or inactive
    return call("sp_DeleteStaff", staff_id)[0]


def receive_order(order_id: int, item_id: int, qty: Decimal) -> int:
    # return code: 0 = received, 1 = order is not open, 2 = item is not in the order
    # more than the remaining quantity breaks CK_PurchaseOrderLine_ValidReceivedQty:
    # the procedure rolls back and raises pyodbc.IntegrityError
    return call("sp_ReceiveOrder", order_id, item_id, qty)[0]

def save_supplier(supplier_id: int | None, s: Row) -> tuple[int, int | None]:
    # supplier_id None = add; return code: 0 = saved, 1 = tax number is taken, 3 = not found
    return call("sp_SaveSupplier", supplier_id, s["Name"], s["TaxNo"], s["Email"], s["Street"],
                s["District"], s["City"], s["PostalCode"], returns_id=True)

def delete_supplier(supplier_id: int) -> int:
    # return code: 0 = deleted, 2 = has items or orders, 3 = not found
    return call("sp_DeleteSupplier", supplier_id)[0]
# STORED PROCEDURES END

# FUNCTIONS BEGIN
def get_free_slots(doctor_id: int, from_date: date, to_date: date) -> list[Row]:
    return query("SELECT * FROM dbo.fn_FreeSlots(?, ?, ?)", doctor_id, from_date, to_date)

def get_patient_history(patient_id: int) -> list[Row]:
    return query("SELECT * FROM dbo.fn_PatientHistory(?) ORDER BY RecordDate DESC, ExaminationID", patient_id)
# FUNCTIONS END