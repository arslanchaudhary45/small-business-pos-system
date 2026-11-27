#!/usr/bin/env python3
"""Small Business POS System — Manage sales, invoices, receipts, and daily revenue.

Architecture
------------
This module is the **service layer**: pure functions that own the data
and the rules. They raise :class:`POSError` on bad input or a missing
record instead of printing or exiting, so the command-line app and
the Flask web app (``app.py``) can both use them. Data is stored as
JSON in ``pos.json`` next to this file. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pos.json")

DATA_KEYS = ['products', 'sales']

class POSError(ValueError):
    """Raised when an operation is invalid (bad input, missing record)."""


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def load_data() -> dict:
    """Load the whole store; missing/corrupt file -> empty store."""
    if not os.path.exists(DATA_FILE):
        return {k: [] for k in DATA_KEYS}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: {DATA_FILE} is corrupted; starting empty.",
                  file=sys.stderr)
            return {k: [] for k in DATA_KEYS}
    if not isinstance(data, dict):
        return {k: [] for k in DATA_KEYS}
    for k in DATA_KEYS:
        data.setdefault(k, [])
    return data


def save_data(data: dict) -> None:
    """Persist the whole store as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(items: list[dict]) -> int:
    """Return the next free id for a list of records."""
    return max((r["id"] for r in items), default=0) + 1


def find(items: list[dict], record_id: int) -> dict | None:
    """Return the record with ``record_id``, or ``None``."""
    for r in items:
        if r["id"] == record_id:
            return r
    return None


def parse_date(value: str, name: str = "date") -> date:
    """Parse a ``YYYY-MM-DD`` string; raise POSError on bad input."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise POSError(f"invalid {name} {value!r}: expected YYYY-MM-DD")


def parse_float(value, name: str = "value") -> float:
    """Parse a number; raise POSError on bad input."""
    try:
        return float(value)
    except (TypeError, ValueError):
        raise POSError(f"invalid {name} {value!r}: expected a number")


def parse_int(value, name: str = "value") -> int:
    """Parse an integer; raise POSError on bad input."""
    try:
        return int(value)
    except (TypeError, ValueError):
        raise POSError(f"invalid {name} {value!r}: expected a whole number")


def _require_str(value, name: str) -> str:
    value = (value or "").strip() if isinstance(value, str) else value
    if not value or not isinstance(value, str):
        raise POSError(f"{name} is required.")
    return value


def _validate(field: dict, value):
    """Validate/coerce one field value; returns the stored value."""
    name, typ = field["name"], field["type"]
    if value is None or value == "":
        if field.get("required"):
            raise POSError(f"{field['label']} is required.")
        return field.get("default")
    if typ == "str":
        value = str(value).strip()
        if field.get("required") and not value:
            raise POSError(f"{field['label']} is required.")
        return value
    if typ == "float":
        value = parse_float(value, field["label"])
        if value < 0:
            raise POSError(f"{field['label']} cannot be negative.")
        return value
    if typ == "int":
        value = parse_int(value, field["label"])
        if value < 0:
            raise POSError(f"{field['label']} cannot be negative.")
        return value
    if typ == "date":
        if isinstance(value, date):
            return value.isoformat()
        return parse_date(str(value), field["label"]).isoformat()
    if typ == "select":
        value = str(value).strip()
        if value not in (field.get("choices") or []):
            raise POSError(f"invalid {field['label']} {value!r}: expected one of "
                        f"{chr(44).join(field['choices'])}.")
        return value
    return value


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

FIELDS_PRODUCT = [{'name': 'name', 'type': 'str', 'label': 'Name', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'price', 'type': 'float', 'label': 'Price (Rs)', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'stock', 'type': 'int', 'label': 'Stock', 'required': True, 'default': None, 'choices': None, 'step': None}]


def add_product(name=None, price=None, stock=None) -> dict:
    """Create a product, persist it and return it."""
    data = load_data()
    record = {"id": next_id(data["products"])}
    for field in FIELDS_PRODUCT:
        record[field["name"]] = _validate(field, locals()[field["name"]])
    data["products"].append(record)
    save_data(data)
    return record


def list_products() -> list[dict]:
    """Return all products."""
    return load_data()["products"]


def get_product(record_id: int) -> dict:
    """Return one product or raise POSError."""
    record = find(load_data()["products"], record_id)
    if record is None:
        raise POSError(f"No product with id {record_id}.")
    return record


def update_product(record_id: int, name=None, price=None, stock=None) -> tuple[dict, list[str]]:
    """Update a product; returns ``(record, changed_fields)``."""
    data = load_data()
    record = find(data["products"], record_id)
    if record is None:
        raise POSError(f"No product with id {record_id}.")
    changed: list[str] = []
    for field in FIELDS_PRODUCT:
        value = locals()[field["name"]]
        if value is not None and value != "":
            record[field["name"]] = _validate(field, value)
            changed.append(field["label"])
    if not changed:
        raise POSError("Nothing to change.")
    save_data(data)
    return record, changed


def delete_product(record_id: int) -> dict:
    """Delete a product and return it."""
    data = load_data()
    record = find(data["products"], record_id)
    if record is None:
        raise POSError(f"No product with id {record_id}.")
    data["products"].remove(record)
    save_data(data)
    return record


def format_product(record: dict) -> str:
    """Render one product as a line for the command line."""
    bits = [f"{f['name']}={record.get(f['name'], '-')}" for f in FIELDS_PRODUCT]
    return f"[{record['id']}] " + " | ".join(bits)

# ---------------------------------------------------------------------------
# Sales
# ---------------------------------------------------------------------------

FIELDS_SALE = [{'name': 'invoice_no', 'type': 'str', 'label': 'Invoice no.', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'product_id', 'type': 'int', 'label': 'Product ID', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'quantity', 'type': 'int', 'label': 'Quantity', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'unit_price', 'type': 'float', 'label': 'Unit price (Rs)', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'total', 'type': 'float', 'label': 'Total (Rs)', 'required': False, 'default': 0.0, 'choices': None, 'step': None}, {'name': 'payment_method', 'type': 'select', 'label': 'Payment', 'required': False, 'default': 'cash', 'choices': ['cash', 'card', 'bank transfer'], 'step': None}, {'name': 'date', 'type': 'date', 'label': 'Date', 'required': True, 'default': None, 'choices': None, 'step': None}]


def add_sale(invoice_no=None, product_id=None, quantity=None, unit_price=None, total=None, payment_method=None, date=None) -> dict:
    """Create a sale, persist it and return it."""
    data = load_data()
    record = {"id": next_id(data["sales"])}
    for field in FIELDS_SALE:
        record[field["name"]] = _validate(field, locals()[field["name"]])
    _p = find(data["products"], record["product_id"])
    if _p is None:
        raise POSError(f"No product with id {record['product_id']}.")
    if record["quantity"] > _p["stock"]:
        raise POSError(f"Not enough stock for {_p['name']}: have {_p['stock']}, tried to sell {record['quantity']}.")
    if not record.get("unit_price"):
        record["unit_price"] = _p["price"]
    if not record.get("invoice_no"):
        _today = record.get("date") or date.today().isoformat()
        _n = sum(1 for s in data["sales"] if s.get("date") == _today) + 1
        record["invoice_no"] = f"INV-{_today.replace(chr(45), chr(32))}-{_n:03d}".replace(" ", "")
    record["total"] = round(record["quantity"] * record["unit_price"], 2)
    _p["stock"] -= record["quantity"]
    data["sales"].append(record)
    save_data(data)
    return record


def list_sales() -> list[dict]:
    """Return all sales."""
    return load_data()["sales"]


def get_sale(record_id: int) -> dict:
    """Return one sale or raise POSError."""
    record = find(load_data()["sales"], record_id)
    if record is None:
        raise POSError(f"No sale with id {record_id}.")
    return record


def update_sale(record_id: int, invoice_no=None, product_id=None, quantity=None, unit_price=None, total=None, payment_method=None, date=None) -> tuple[dict, list[str]]:
    """Update a sale; returns ``(record, changed_fields)``."""
    data = load_data()
    record = find(data["sales"], record_id)
    if record is None:
        raise POSError(f"No sale with id {record_id}.")
    changed: list[str] = []
    for field in FIELDS_SALE:
        value = locals()[field["name"]]
        if value is not None and value != "":
            record[field["name"]] = _validate(field, value)
            changed.append(field["label"])
    if not changed:
        raise POSError("Nothing to change.")
    save_data(data)
    return record, changed


def delete_sale(record_id: int) -> dict:
    """Delete a sale and return it."""
    data = load_data()
    record = find(data["sales"], record_id)
    if record is None:
        raise POSError(f"No sale with id {record_id}.")
    data["sales"].remove(record)
    save_data(data)
    return record


def format_sale(record: dict) -> str:
    """Render one sale as a line for the command line."""
    bits = [f"{f['name']}={record.get(f['name'], '-')}" for f in FIELDS_SALE]
    return f"[{record['id']}] " + " | ".join(bits)


def daily_revenue(day: date | None = None) -> float:
    """Revenue from sales on ``day`` (default: today)."""
    day = (day or date.today()).isoformat()
    return sum(s["total"] for s in load_data()["sales"] if s.get("date") == day)


def total_revenue() -> float:
    """Revenue from all sales."""
    return sum(s["total"] for s in load_data()["sales"])


def receipt_lines(invoice_no: str) -> list[dict]:
    """All sale lines belonging to one invoice number."""
    return [s for s in load_data()["sales"] if s.get("invoice_no") == invoice_no]


def receipt_total(invoice_no: str) -> float:
    """Total of one invoice."""
    return sum(s["total"] for s in receipt_lines(invoice_no))


def stats() -> list[dict]:
    """Dashboard stat cards."""
    data = load_data()
    return [
        {"label": "Products", "value": len(data["products"]), "class": ""},
        {"label": "Sales today (Rs)", "value": f"{daily_revenue():,.0f}", "class": ""},
        {"label": "Total revenue (Rs)", "value": f"{total_revenue():,.0f}", "class": ""},
        {"label": "Invoices", "value": len({s.get("invoice_no") for s in data["sales"]}), "class": ""},
    ]


# ---------------------------------------------------------------------------
# Command-line interface
# ---------------------------------------------------------------------------

def _cmd(fn, *args, **kwargs) -> int:
    """Run a service call, printing errors instead of crashing."""
    try:
        result = fn(*args, **kwargs)
    except POSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, dict):
        print(f"OK: {result}")
    elif isinstance(result, list):
        if not result:
            print("No records found.")
        for r in result:
            print(r if isinstance(r, str) else r)
    elif result is not None:
        print(result)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(prog="pos.py",
        description="Small Business POS System — Manage sales, invoices, receipts, and daily revenue.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add-product", help="Add a product.")
    p.add_argument("--name", default=None, help="Name.")
    p.add_argument("--price", type=parse_float, default=None, help="Price (Rs).")
    p.add_argument("--stock", type=parse_int, default=None, help="Stock.")
    p.set_defaults(func=lambda a: _cmd(add_product, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_PRODUCT}))

    p = sub.add_parser("list-products", help="List products.")
    p.set_defaults(func=lambda a: _cmd(list_products))

    p = sub.add_parser("delete-product", help="Delete a product.")
    p.add_argument("id", type=int, help="Product id.")
    p.set_defaults(func=lambda a: _cmd(delete_product, a.id))

    p = sub.add_parser("edit-product", help="Edit a product.")
    p.add_argument("id", type=int, help="Products id.")
    p.add_argument("--name", default=None, help="New name.")
    p.add_argument("--price", type=parse_float, default=None, help="New price (rs).")
    p.add_argument("--stock", type=parse_int, default=None, help="New stock.")
    p.set_defaults(func=lambda a: _cmd(update_product, a.id, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_PRODUCT}))

    p = sub.add_parser("add-sale", help="Add a sale.")
    p.add_argument("--invoice-no", default=None, help="Invoice no..")
    p.add_argument("--product-id", type=parse_int, default=None, help="Product ID.")
    p.add_argument("--quantity", type=parse_int, default=None, help="Quantity.")
    p.add_argument("--unit-price", type=parse_float, default=None, help="Unit price (Rs).")
    p.add_argument("--total", type=parse_float, default=None, help="Total (Rs).")
    p.add_argument("--payment-method", choices=['cash', 'card', 'bank transfer'], default=None, help="Payment.")
    p.add_argument("--date", type=parse_date, default=None, help="Date.")
    p.set_defaults(func=lambda a: _cmd(add_sale, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_SALE}))

    p = sub.add_parser("list-sales", help="List sales.")
    p.set_defaults(func=lambda a: _cmd(list_sales))

    p = sub.add_parser("delete-sale", help="Delete a sale.")
    p.add_argument("id", type=int, help="Sale id.")
    p.set_defaults(func=lambda a: _cmd(delete_sale, a.id))

    p = sub.add_parser("edit-sale", help="Edit a sale.")
    p.add_argument("id", type=int, help="Sales id.")
    p.add_argument("--invoice-no", default=None, help="New invoice no..")
    p.add_argument("--product-id", type=parse_int, default=None, help="New product id.")
    p.add_argument("--quantity", type=parse_int, default=None, help="New quantity.")
    p.add_argument("--unit-price", type=parse_float, default=None, help="New unit price (rs).")
    p.add_argument("--total", type=parse_float, default=None, help="New total (rs).")
    p.add_argument("--payment-method", choices=['cash', 'card', 'bank transfer'], default=None, help="New payment.")
    p.add_argument("--date", type=parse_date, default=None, help="New date.")
    p.set_defaults(func=lambda a: _cmd(update_sale, a.id, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_SALE}))


    p = sub.add_parser("daily", help="Show today's revenue.")
    p.add_argument("--date", type=parse_date, default=None, help="Day as YYYY-MM-DD (default: today).")
    p.set_defaults(func=lambda a: _cmd(lambda: f"Revenue on {(a.date or date.today()).isoformat()}: Rs {daily_revenue(a.date):,.2f}"))
    p = sub.add_parser("receipt", help="Show one invoice receipt.")
    p.add_argument("invoice_no", help="Invoice number, e.g. INV-20261127-001.")
    p.set_defaults(func=lambda a: _cmd(lambda: "\n".join(
        [f"Receipt {a.invoice_no}"] +
        [f"  [{s['id']}] product {s['product_id']} x{s['quantity']} @ {s['unit_price']} = {s['total']}" for s in receipt_lines(a.invoice_no)] +
        [f"Total: Rs {receipt_total(a.invoice_no):,.2f}"]) if receipt_lines(a.invoice_no) else (_ for _ in ()).throw(POSError(f"No invoice {a.invoice_no}."))))

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
