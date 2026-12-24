from contextlib import closing
from datetime import date
from typing import Any

import pyodbc

import config

Row = dict[str, Any]

def get_connection():
    return pyodbc.connect(config.DB_CONNECTION, autocommit=True)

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
# STORED PROCEDURES END