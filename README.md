# MediTrack: Multi-Branch Outpatient Clinic Management System (Step #4)

Role-based web application of CSE3055 Group G30 on the database built in Step #3.
The application makes no database changes: every insert, update and delete goes through a stored procedure,
and lists, reports and the dashboard read views and table-valued functions.

## Stack

| Part | Version |
|---|---|
| Python | 3.14 (3.10 or newer works) |
| Flask (Jinja2 templates) | 3.1.3 |
| pyodbc | 5.5.0 |
| python-dotenv | 1.2.4 |
| Microsoft ODBC Driver for SQL Server | 18 |
| SQL Server | 2022 |
| Bootstrap (CDN) and Google Fonts | 5.3.3 |

## 1. Build the database

Run the Step #3 script from inside its `sql` folder:

```
# Windows (Windows authentication)
sqlcmd -S localhost -E -C -f 65001 -W -s "|" -i 00_run_all.sql -o ../results/run_all_output.txt
# macOS / Linux with SQL Server in Docker
sqlcmd -S localhost -U sa -P "<password>" -C -f 65001 -W -s "|" -i 00_run_all.sql -o ../results/run_all_output.txt
```

This creates the database `CSE3055_150123002` with its tables, data, views, procedures and the demo accounts.

## 2. Install the ODBC driver

- Windows: install "Microsoft ODBC Driver 18 for SQL Server" from Microsoft.
- macOS: `brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release && brew install msodbcsql18`

Check with `odbcinst -q -d` (macOS / Linux): the list must contain `[ODBC Driver 18 for SQL Server]`.

## 3. Install and run the application

From this folder:

```
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Edit `.env`: choose the `DB_CONNECTION` line for your system, write your password and a random `SECRET_KEY`.
`.env` is in `.gitignore` and must never be committed; there is no password in the source code.

```
flask --app app run
```

Open http://127.0.0.1:5000 (http, not https).

## Demo accounts

The password of every demo account is `Demo2026!` (stored as a salted SHA2_512 hash in `UserAccount`).

| Role | Username | Screens |
|---|---|---|
| receptionist | `ayse.celik` | appointment search, new / postpone / cancel appointment, patients |
| doctor | `ahmet.yilmaz` | own appointments, own patients and patient history |
| clinic_manager (admin) | `hakan.ozturk` | dashboard, appointments, staff, audit log |
| purchasing_officer | `emre.aydin` | critical stock, receiving purchase orders, suppliers |
| patient | `sinan.cetin` | own appointments |

## Project structure

```
app.py          application, login, logout, menu of each role
config.py       reads DB_CONNECTION and SECRET_KEY from .env
db.py           the only file that talks to the database (one function per view / procedure / function)
auth.py         password check, session, login_required and role_required
menu.py         menu of each role
routes/         one Flask blueprint per module
templates/      Jinja2 pages (base.html holds the layout and the theme)
static/img/     logo and illustrations
```

## Notes

- Every SQL statement uses `?` parameters; values are never put into the SQL text.
- Return codes of the procedures and the known constraint errors are shown as messages on the page.
- Each connection sends the username with `sp_set_session_context`, so `AuditLog.ChangedBy` shows the application user.