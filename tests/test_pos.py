"""Tests for pos core logic."""

import pytest

import pos

@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    """Point the JSON store at a temp file so tests never touch real data."""
    monkeypatch.setattr(pos, "DATA_FILE", str(tmp_path / "pos.json"))
    return tmp_path

def test_add_list_delete_product():
    r = pos.add_product(**{'name': 'Test Name', 'price': 10.5, 'stock': 3})
    assert r["id"] == 1
    assert len(pos.list_products()) == 1
    deleted = pos.delete_product(1)
    assert deleted["id"] == 1
    assert pos.list_products() == []

def test_delete_missing_product_raises():
    with pytest.raises(pos.POSError):
        pos.delete_product(999)

def test_add_product_blank_required_raises():
    with pytest.raises(pos.POSError):
        pos.add_product(**{'name': '   ', 'price': 10.5, 'stock': 3})

def test_add_product_negative_raises():
    with pytest.raises(pos.POSError):
        pos.add_product(**{'name': 'Test Name', 'price': -1, 'stock': 3})

def test_add_list_delete_sale():
    pos.add_product(**{'name': 'Test Name', 'price': 10.5, 'stock': 3})
    r = pos.add_sale(**{'invoice_no': 'Test Invoice no.', 'product_id': 1, 'quantity': 3, 'unit_price': 10.5, 'total': 10.5, 'payment_method': 'cash', 'date': '2026-11-27'})
    assert r["id"] == 1
    assert len(pos.list_sales()) == 1
    deleted = pos.delete_sale(1)
    assert deleted["id"] == 1
    assert pos.list_sales() == []

def test_delete_missing_sale_raises():
    with pytest.raises(pos.POSError):
        pos.delete_sale(999)

def test_add_sale_negative_raises():
    with pytest.raises(pos.POSError):
        pos.add_sale(**{'invoice_no': 'Test Invoice no.', 'product_id': -1, 'quantity': 3, 'unit_price': 10.5, 'total': 10.5, 'payment_method': 'cash', 'date': '2026-11-27'})


def test_sale_auto_price_total_and_stock():
    pos.add_product(name="Chai", price=80.0, stock=10)
    s = pos.add_sale(invoice_no=None, product_id=1, quantity=2, unit_price=None, total=0.0, payment_method="cash", date="2026-11-27")
    assert s["unit_price"] == 80.0 and s["total"] == 160.0
    assert s["invoice_no"].startswith("INV-20261127")
    assert pos.get_product(1)["stock"] == 8
    assert pos.daily_revenue(__import__("datetime").date(2026, 11, 27)) == 160.0
    assert pos.receipt_total(s["invoice_no"]) == 160.0


def test_sale_oversell_blocked():
    pos.add_product(name="Chai", price=80.0, stock=1)
    with pytest.raises(pos.POSError):
        pos.add_sale(invoice_no=None, product_id=1, quantity=5, unit_price=80.0, total=0.0, payment_method="cash", date="2026-11-27")
