from decimal import Decimal, InvalidOperation

import pyodbc
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
from auth import role_required

bp = Blueprint("purchasing", __name__)

ROLE = "purchasing_officer"
SUPPLIER_FIELDS = ["Name", "TaxNo", "Email", "Street", "District", "City", "PostalCode"]
MAX_QTY = Decimal("99999999.99")  # largest value of decimal(10,2)


@bp.get("/critical-stock")
@role_required(ROLE)
def critical_stock():
    return render_template("critical_stock.html", rows=db.get_critical_stock())


@bp.get("/purchase-orders")
@role_required(ROLE)
def orders():
    return render_template("purchase_orders.html", lines=db.get_open_order_lines())


@bp.post("/purchase-orders/<int:order_id>/items/<int:item_id>/receive")
@role_required(ROLE)
def receive(order_id, item_id):
    qty = parse_qty(request.form.get("qty"))
    if qty is None:
        flash("Please enter a quantity greater than 0 with at most 2 decimals.")
        return redirect(url_for("purchasing.orders"))

    try:
        rc = db.receive_order(order_id, item_id, qty)
    except pyodbc.IntegrityError as e:  # the CHECK constraint said no, P4 rolled everything back
        if "CK_PurchaseOrderLine_ValidReceivedQty" not in str(e):
            raise
        line = db.get_order_line(order_id, item_id)
        flash(f"Order {order_id}: only {line['RemainingQty']} {line['Unit']} of {line['Item']} are still expected, "
              f"so {qty} cannot be received. The transaction was rolled back and nothing was saved.")
    else:
        flash({0: f"{qty} received for order {order_id}. The stock of the delivery branch is increased.",
               1: f"Order {order_id} is not open any more.",
               2: "This item is not in the order."}[rc])
    return redirect(url_for("purchasing.orders"))


@bp.get("/suppliers")
@role_required(ROLE)
def suppliers():
    return render_template("suppliers.html", suppliers=db.get_suppliers())


@bp.get("/suppliers/new")
@role_required(ROLE)
def new_supplier():
    return show_form(None, {})


@bp.get("/suppliers/<int:supplier_id>/edit")
@role_required(ROLE)
def edit_supplier(supplier_id):
    supplier = db.get_supplier(supplier_id)
    if supplier is None:
        abort(404)
    return show_form(supplier_id, supplier)


@bp.post("/suppliers/new")
@role_required(ROLE)
def new_supplier_post():
    return save(None)


@bp.post("/suppliers/<int:supplier_id>/edit")
@role_required(ROLE)
def edit_supplier_post(supplier_id):
    return save(supplier_id)


@bp.post("/suppliers/<int:supplier_id>/delete")
@role_required(ROLE)
def delete_supplier(supplier_id):
    rc = db.delete_supplier(supplier_id)
    if rc == 0:
        flash("The supplier is deleted.")
    elif rc == 2:
        flash("This supplier has items or purchase orders and cannot be deleted.")
    else:
        flash("This supplier does not exist any more.")
    return redirect(url_for("purchasing.suppliers"))


def parse_qty(text):
    # Decimal, not float: 0.1 + 0.2 must stay 0.3 for stock amounts
    try:
        qty = Decimal((text or "").strip())
    except InvalidOperation:
        return None
    if not qty.is_finite() or qty <= 0 or qty > MAX_QTY or qty != qty.quantize(Decimal("0.01")):
        return None
    return qty


def show_form(supplier_id, supplier):
    return render_template("supplier_form.html", supplier_id=supplier_id, supplier=supplier)


def save(supplier_id):
    supplier = {f: request.form.get(f, "").strip() or None for f in SUPPLIER_FIELDS}

    error = find_error(supplier)
    if error is None:
        try:
            rc, saved_id = db.save_supplier(supplier_id, supplier)
        except pyodbc.IntegrityError as e:  # a CHECK constraint of the table said no
            if "CK_Supplier_EmailFormat" not in str(e):
                raise
            error = "The email address is not valid."
        else:
            if rc == 0:
                flash(f"Supplier {saved_id} is saved.")
                return redirect(url_for("purchasing.suppliers"))
            error = "Another supplier has this tax number." if rc == 1 else "This supplier does not exist any more."

    flash(error)
    return show_form(supplier_id, supplier)  # keeps what the user typed


def find_error(supplier):
    if any(supplier[f] is None for f in SUPPLIER_FIELDS if f != "Email"):
        return "Please fill in all required fields."
    tax_no = supplier["TaxNo"]
    if not (len(tax_no) == 10 and tax_no.isascii() and tax_no.isdigit()):
        return "The tax number must have 10 digits."
    return None