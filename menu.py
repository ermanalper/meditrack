# role -> [(label, endpoint)]; the first one is the page that opens after login
MENU = {
    "receptionist": [("Appointments", "appointments.index"), ("Patients", "patients.index")],
    "doctor": [("My appointments", "appointments.index"), ("My patients", "patients.my_patients")],
    "clinic_manager": [("Dashboard", "dashboard.index"), ("Appointments", "appointments.index"),
                       ("Staff", "staff.index"), ("Audit log", "audit.index")],
    "patient": [("My appointments", "appointments.index")],
    "purchasing_officer": [("Critical stock", "purchasing.critical_stock"),
                           ("Purchase orders", "purchasing.orders"), ("Suppliers", "purchasing.suppliers")],
}
