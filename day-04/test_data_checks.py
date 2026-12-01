import duckdb
import pytest

from data_checks import duplicate_values, null_rows, unexpected_values


@pytest.fixture
def db():
    connection = duckdb.connect()
    yield connection
    connection.close()


def test_counts_the_rows_where_a_column_is_null(db):
    db.execute("create table orders as select * from (values ('1001'), (null), ('1003'), (null)) t(order_id)")

    assert null_rows(db, "orders", "order_id") == 2


def test_lists_the_values_that_appear_more_than_once(db):
    db.execute(
        "create table orders as select * from (values ('1001'), ('1002'), ('1001'), ('1003'), ('1002'), ('1001')) t(order_id)"
    )

    assert duplicate_values(db, "orders", "order_id") == ["1001", "1002"]


def test_lists_the_values_outside_the_accepted_list_and_ignores_nulls(db):
    db.execute(
        "create table orders as select * from (values ('web'), ('fax'), ('mobile'), (null), ('Web'), ('fax')) t(channel)"
    )

    assert unexpected_values(db, "orders", "channel", ["web", "mobile", "store"]) == ["Web", "fax"]
