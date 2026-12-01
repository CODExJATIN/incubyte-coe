from datetime import date
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from capstone_loader import load_batch_file

HERE = Path(__file__).parent


@pytest.fixture
def connection():
    connection = duckdb.connect()
    yield connection
    connection.close()


def count(connection, table):
    return connection.execute(f"select count(*) from {table}").fetchone()[0]


def test_first_batch_loads_6_orders_and_8_lines(connection):
    load_batch_file(connection, HERE / "orders_batch1.json")

    assert count(connection, "orders") == 6
    assert count(connection, "order_lines") == 8


def status_of(connection, order_id):
    return connection.execute("select status from orders where order_id = ?", [order_id]).fetchone()[0]


def test_second_batch_merges_into_the_first(connection):
    load_batch_file(connection, HERE / "orders_batch1.json")
    load_batch_file(connection, HERE / "orders_batch2.json")

    assert count(connection, "orders") == 8
    assert count(connection, "order_lines") == 11
    assert status_of(connection, 2003) == "cancelled"
    assert status_of(connection, 2005) == "delivered"


def test_daily_revenue_counts_only_orders_that_are_not_cancelled_by_utc_day(connection):
    connection.execute("set TimeZone = 'Asia/Kolkata'")

    load_batch_file(connection, HERE / "orders_batch1.json")
    load_batch_file(connection, HERE / "orders_batch2.json")

    assert connection.execute("select order_date, revenue from daily_revenue order by order_date").fetchall() == [
        (date(2026, 11, 20), Decimal("5298.00")),
        (date(2026, 11, 21), Decimal("1749.00")),
        (date(2026, 11, 22), Decimal("4398.00")),
        (date(2026, 11, 23), Decimal("4947.00")),
    ]


TABLES = ["orders", "order_lines", "daily_revenue"]


def copy_tables(connection):
    for table in TABLES:
        connection.execute(f"create table {table}_before as select * from {table}")


def rows_that_differ(connection, table):
    return connection.execute(
        f"""
        select count(*) from (
            (select * from {table} except all select * from {table}_before)
            union all
            (select * from {table}_before except all select * from {table})
        )
        """
    ).fetchone()[0]


@pytest.mark.parametrize("rerun_file", ["orders_batch2.json", "orders_batch1.json"])
def test_loading_a_batch_again_changes_nothing(connection, rerun_file):
    load_batch_file(connection, HERE / "orders_batch1.json")
    load_batch_file(connection, HERE / "orders_batch2.json")
    copy_tables(connection)

    load_batch_file(connection, HERE / rerun_file)

    for table in TABLES:
        assert rows_that_differ(connection, table) == 0, table
