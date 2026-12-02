import json
from pathlib import Path

import pytest

from capstone_contract import ContractViolation, check_contract


@pytest.mark.parametrize(
    "order_id",
    [
        pytest.param("2001", id="text"),
        pytest.param(None, id="null"),
        pytest.param(2001.5, id="decimal"),
        pytest.param(True, id="boolean"),
        pytest.param(0, id="zero"),
        pytest.param(-5, id="negative"),
    ],
)
def test_rejects_an_order_id_that_is_not_a_whole_number_above_0(order_id):
    with pytest.raises(ContractViolation, match="order_id"):
        check_contract([{"order_id": order_id}])


@pytest.mark.parametrize("field", ["placed_at", "updated_at"])
@pytest.mark.parametrize(
    "timestamp",
    [
        pytest.param("2026-11-04 14:30:00", id="no-timezone"),
        pytest.param("2026-11-31T10:00:00Z", id="no-such-day"),
        pytest.param("yesterday", id="not-a-date"),
        pytest.param(20261120, id="number"),
        pytest.param(None, id="null"),
    ],
)
def test_rejects_a_timestamp_that_is_not_iso_with_a_timezone(field, timestamp):
    order = {"order_id": 2001, "placed_at": "2026-11-20T09:10:00Z", "updated_at": "2026-11-20T09:10:00Z"}
    order[field] = timestamp

    with pytest.raises(ContractViolation, match=f"order 2001.*{field}"):
        check_contract([order])


@pytest.mark.parametrize(
    "status",
    [
        pytest.param("refunded", id="unknown"),
        pytest.param("Delivered", id="wrong-case"),
        pytest.param("", id="empty"),
        pytest.param(None, id="null"),
    ],
)
def test_rejects_a_status_that_is_not_an_accepted_value(status):
    order = {"order_id": 2001, "placed_at": "2026-11-20T09:10:00Z", "updated_at": "2026-11-20T09:10:00Z", "status": status}

    with pytest.raises(ContractViolation, match="order 2001.*status"):
        check_contract([order])


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(None, id="null-line"),
        pytest.param("junk", id="text-line"),
        pytest.param({"qty": 1, "price": 250.0}, id="no-sku"),
        pytest.param({"sku": "  ", "qty": 1, "price": 250.0}, id="blank-sku"),
        pytest.param({"sku": "A1", "qty": "two", "price": 250.0}, id="text-qty"),
        pytest.param({"sku": "A1", "qty": 2.5, "price": 250.0}, id="decimal-qty"),
        pytest.param({"sku": "A1", "qty": 0, "price": 250.0}, id="zero-qty"),
        pytest.param({"sku": "A1", "qty": True, "price": 250.0}, id="boolean-qty"),
        pytest.param({"sku": "A1", "qty": 1, "price": "250"}, id="text-price"),
        pytest.param({"sku": "A1", "qty": 1, "price": -1.0}, id="negative-price"),
        pytest.param({"sku": "A1", "qty": 1, "price": None}, id="null-price"),
        pytest.param({"sku": "A1", "qty": 1, "price": True}, id="boolean-price"),
    ],
)
def test_rejects_a_line_that_breaks_the_contract(line):
    order = {
        "order_id": 2001,
        "placed_at": "2026-11-20T09:10:00Z",
        "updated_at": "2026-11-20T09:10:00Z",
        "status": "placed",
        "items": [{"sku": "B7", "qty": 1, "price": 3499.0}, line],
    }

    with pytest.raises(ContractViolation, match="order 2001: line 2"):
        check_contract([order])


@pytest.mark.parametrize("file_name", ["orders_batch1.json", "orders_batch2.json"])
def test_accepts_the_real_batch_files(file_name):
    with open(Path(__file__).parent / file_name) as file:
        check_contract(json.load(file))
