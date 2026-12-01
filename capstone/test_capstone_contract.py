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
