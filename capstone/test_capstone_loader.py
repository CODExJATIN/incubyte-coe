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
