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
