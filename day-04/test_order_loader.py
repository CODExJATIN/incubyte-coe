from pathlib import Path

import duckdb
import pytest

from data_checks import duplicate_values, null_rows, unexpected_values
from order_contract import ContractViolation
from order_loader import load_orders, load_orders_file, reconcile


@pytest.fixture
def db():
    connection = duckdb.connect()
    yield connection
    connection.close()


def some_orders():
    return [
        {
            "order_id": "1001",
            "customer": {"name": "Asha", "email": "asha@example.com"},
            "items": [{"sku": "A1", "qty": 2}, {"sku": "A2", "qty": 1}],
        },
        {
            "order_id": "1002",
            "customer": {"name": "Ravi"},
            "items": [{"sku": "B7", "qty": 1}],
        },
        {
            "order_id": "1005",
            "customer": {"name": "Zoya", "email": "zoya@example.com"},
            "items": [],
        },
    ]


def test_loads_one_row_per_order_and_one_row_per_line(db):
    load_orders(db, some_orders())

    assert db.execute("select count(*) from orders").fetchone()[0] == 3
    assert db.execute("select count(*) from order_lines").fetchone()[0] == 3


def test_joining_lines_back_to_orders_loses_no_order_and_no_line(db):
    load_orders(db, some_orders())

    assert reconcile(db) == {
        "orders": 3,
        "orders_after_join": 3,
        "lines": 3,
        "lines_after_join": 3,
    }


SAMPLE_ORDERS_JSON = Path(__file__).parent / "orders.json"


def test_loads_the_nested_sample_file_without_losing_orders_or_lines(db):
    load_orders_file(db, SAMPLE_ORDERS_JSON)

    assert reconcile(db) == {
        "orders": 5,
        "orders_after_join": 5,
        "lines": 4,
        "lines_after_join": 4,
    }


def test_loads_empty_tables_when_there_are_no_orders(db):
    load_orders(db, [])

    assert reconcile(db) == {"orders": 0, "orders_after_join": 0, "lines": 0, "lines_after_join": 0}


def test_skips_an_order_with_no_order_id(db):
    orders = [
        {"order_id": "1001", "items": [{"sku": "A1", "qty": 2}]},
        {"customer": {"name": "Ghost"}, "items": [{"sku": "Z9", "qty": 1}]},
    ]

    load_orders(db, orders)

    assert reconcile(db) == {"orders": 1, "orders_after_join": 1, "lines": 1, "lines_after_join": 1}


def test_keeps_only_the_first_order_when_an_order_id_repeats(db):
    orders = [
        {"order_id": "1001", "items": [{"sku": "A1", "qty": 2}]},
        {"order_id": "1001", "items": [{"sku": "A9", "qty": 5}]},
    ]

    load_orders(db, orders)

    assert reconcile(db) == {"orders": 1, "orders_after_join": 1, "lines": 1, "lines_after_join": 1}
    assert db.execute("select sku from order_lines").fetchall() == [("A1",)]


def test_loads_nothing_when_the_file_breaks_the_contract(db, tmp_path):
    path = tmp_path / "orders.json"
    path.write_text(
        '[{"order_id": "1001", "items": [{"sku": "A1", "qty": 2}]},'
        ' {"order_id": "1003", "items": [{"sku": "C2", "qty": "two"}]}]'
    )

    with pytest.raises(ContractViolation, match="order 1003.*qty"):
        load_orders_file(db, path)

    assert db.execute("select count(*) from information_schema.tables").fetchone()[0] == 0


def test_the_tables_from_the_sample_file_pass_every_data_check(db):
    load_orders_file(db, SAMPLE_ORDERS_JSON)

    assert null_rows(db, "orders", "order_id") == 0
    assert duplicate_values(db, "orders", "order_id") == []
    assert unexpected_values(db, "orders", "channel", ["web", "mobile", "store"]) == []
    assert null_rows(db, "order_lines", "order_id") == 0
    assert null_rows(db, "order_lines", "sku") == 0


def test_reports_every_order_and_line_read_as_either_loaded_or_skipped(db):
    orders = [
        {"order_id": "1001", "items": [{"sku": "A1", "qty": 2}, {"sku": "A2", "qty": 1}]},
        {"order_id": "1002", "items": [{"sku": "B7", "qty": 1}]},
        {"order_id": "1001", "items": [{"sku": "A9", "qty": 5}]},
    ]

    report = load_orders(db, orders)

    assert report == {
        "orders_read": 3,
        "orders_loaded": 2,
        "orders_skipped": 1,
        "lines_read": 4,
        "lines_loaded": 3,
        "lines_skipped": 1,
    }


def test_the_sample_file_loads_every_order_and_line_it_reads(db):
    report = load_orders_file(db, SAMPLE_ORDERS_JSON)

    assert report == {
        "orders_read": 5,
        "orders_loaded": 5,
        "orders_skipped": 0,
        "lines_read": 4,
        "lines_loaded": 4,
        "lines_skipped": 0,
    }
