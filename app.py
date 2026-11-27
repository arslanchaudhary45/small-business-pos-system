#!/usr/bin/env python3
"""Small Business POS System — web UI (Flask).

Reuses the logic in pos.py; this file only adds HTTP routes and pages.
Run it with:

    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
Set the PORT environment variable to use a different port.
The command-line app still works exactly as before: python3 pos.py --help
"""

import os
import sys
from datetime import date, datetime

from flask import Flask, flash, redirect, render_template, request, url_for

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pos

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-key")

APP_NAME = "Small Business POS System"
APP_TAGLINE = "Manage sales, invoices, receipts, and daily revenue."

ENTITIES = [{'key': 'products', 'singular': 'product', 'label': 'Products', 'fields': [{'name': 'name', 'type': 'str', 'label': 'Name', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'price', 'type': 'float', 'label': 'Price (Rs)', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'stock', 'type': 'int', 'label': 'Stock', 'required': True, 'default': None, 'choices': None, 'step': None}]}, {'key': 'sales', 'singular': 'sale', 'label': 'Sales', 'fields': [{'name': 'invoice_no', 'type': 'str', 'label': 'Invoice no.', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'product_id', 'type': 'int', 'label': 'Product ID', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'quantity', 'type': 'int', 'label': 'Quantity', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'unit_price', 'type': 'float', 'label': 'Unit price (Rs)', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'total', 'type': 'float', 'label': 'Total (Rs)', 'required': False, 'default': 0.0, 'choices': None, 'step': None}, {'name': 'payment_method', 'type': 'select', 'label': 'Payment', 'required': False, 'default': 'cash', 'choices': ['cash', 'card', 'bank transfer'], 'step': None}, {'name': 'date', 'type': 'date', 'label': 'Date', 'required': True, 'default': None, 'choices': None, 'step': None}], 'extra_add': '    _p = find(data["products"], record["product_id"])\n    if _p is None:\n        raise POSError(f"No product with id {record[\'product_id\']}.")\n    if record["quantity"] > _p["stock"]:\n        raise POSError(f"Not enough stock for {_p[\'name\']}: have {_p[\'stock\']}, tried to sell {record[\'quantity\']}.")\n    if not record.get("unit_price"):\n        record["unit_price"] = _p["price"]\n    if not record.get("invoice_no"):\n        _today = record.get("date") or date.today().isoformat()\n        _n = sum(1 for s in data["sales"] if s.get("date") == _today) + 1\n        record["invoice_no"] = f"INV-{_today.replace(chr(45), chr(32))}-{_n:03d}".replace(" ", "")\n    record["total"] = round(record["quantity"] * record["unit_price"], 2)\n    _p["stock"] -= record["quantity"]'}]


def _entity(key):
    for e in ENTITIES:
        if e["key"] == key:
            return e
    return None


def _parse_field(field, raw):
    """Coerce one form value; returns None for blank, raises ValueError."""
    raw = (raw or "").strip()
    if not raw:
        return None
    typ = field["type"]
    if typ == "float":
        return float(raw)
    if typ == "int":
        return int(raw)
    if typ == "date":
        return datetime.strptime(raw, "%Y-%m-%d").date()
    return raw


def _display(record, field, data):
    """Human-readable cell value; resolves *_id fields to names."""
    value = record.get(field["name"])
    if value is None or value == "":
        return "–"
    name = field["name"]
    if name.endswith("_id"):
        plural = name[:-3] + "s"
        if plural.endswith("ys"):
            plural = plural[:-3] + "ies"
        for other in data.get(plural, []):
            if other["id"] == value:
                return other.get("name") or other.get("title") or str(value)
        return str(value)
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


@app.context_processor
def inject_globals():
    return {"app_name": APP_NAME, "app_tagline": APP_TAGLINE}


@app.route("/")
def index():
    data = pos.load_data()
    stats = pos.stats() if hasattr(pos, "stats") else []
    sections = []
    for e in ENTITIES:
        rows = []
        for r in data.get(e["key"], []):
            cells = [_display(r, f, data) for f in e["fields"]]
            rows.append({"id": r["id"], "cells": cells, "raw": r})
        sections.append({**e, "rows": rows})
    extra = {}
    if hasattr(pos, "index_extra"):
        extra = pos.index_extra(data) or {}
    return render_template("index.html", stats=stats, sections=sections, extra=extra)


@app.route("/add/<key>", methods=["POST"])
def add(key):
    e = _entity(key)
    if e is None:
        flash(f"Unknown section {key}.", "error")
        return redirect(url_for("index"))
    kwargs = {}
    try:
        for f in e["fields"]:
            kwargs[f["name"]] = _parse_field(f, request.form.get(f["name"]))
    except ValueError:
        flash("Check the numbers and dates — one value was invalid.", "error")
        return redirect(url_for("index"))
    try:
        record = getattr(pos, "add_" + e["singular"])(**kwargs)
    except Exception as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Added {e['singular']} #{record['id']}.", "success")
    return redirect(url_for("index"))


@app.route("/delete/<key>/<int:record_id>", methods=["POST"])
def delete(key, record_id):
    e = _entity(key)
    if e is None:
        flash(f"Unknown section {key}.", "error")
        return redirect(url_for("index"))
    try:
        getattr(pos, "delete_" + e["singular"])(record_id)
    except Exception as exc:
        flash(str(exc), "error")
    else:
        flash(f"Deleted {e['singular']} #{record_id}.", "success")
    return redirect(url_for("index"))


@app.route("/edit/<key>/<int:record_id>")
def edit_form(key, record_id):
    e = _entity(key)
    if e is None:
        flash(f"Unknown section {key}.", "error")
        return redirect(url_for("index"))
    try:
        record = getattr(pos, "get_" + e["singular"])(record_id)
    except Exception as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    return render_template("edit.html", entity=e, record=record)


@app.route("/edit/<key>/<int:record_id>", methods=["POST"])
def edit(key, record_id):
    e = _entity(key)
    if e is None:
        flash(f"Unknown section {key}.", "error")
        return redirect(url_for("index"))
    kwargs = {}
    try:
        for f in e["fields"]:
            kwargs[f["name"]] = _parse_field(f, request.form.get(f["name"]))
    except ValueError:
        flash("Check the numbers and dates — one value was invalid.", "error")
        return redirect(url_for("edit_form", key=key, record_id=record_id))
    try:
        getattr(pos, "update_" + e["singular"])(record_id, **kwargs)
    except Exception as exc:
        flash(str(exc), "error")
        return redirect(url_for("edit_form", key=key, record_id=record_id))
    flash(f"Updated {e['singular']} #{record_id}.", "success")
    return redirect(url_for("index"))



@app.route("/receipt/<invoice_no>")
def receipt(invoice_no):
    lines = pos.receipt_lines(invoice_no)
    if not lines:
        flash(f"No invoice {invoice_no}.", "error")
        return redirect(url_for("index"))
    data = pos.load_data()
    rows = []
    for s in lines:
        product = pos.find(data["products"], s["product_id"])
        rows.append({**s, "product_name": product["name"] if product else str(s["product_id"])})
    return render_template("receipt.html", invoice_no=invoice_no, rows=rows,
                           total=pos.receipt_total(invoice_no))


@app.route("/receipt-lookup", methods=["POST"])
def receipt_lookup():
    invoice_no = (request.form.get("invoice_no") or "").strip()
    if not invoice_no:
        flash("Enter an invoice number.", "error")
        return redirect(url_for("index"))
    return redirect(url_for("receipt", invoice_no=invoice_no))



if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port)
