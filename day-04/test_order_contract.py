import pytest

from order_contract import ContractViolation, check_contract


def test_rejects_a_quantity_that_is_not_a_whole_number():
    orders = [{"order_id": "1003", "items": [{"sku": "C2", "qty": "two"}]}]

    with pytest.raises(ContractViolation, match="order 1003.*qty"):
        check_contract(orders)


@pytest.mark.parametrize(
    "order",
    [
        pytest.param({"order_id": "1001", "items": [{"sku": "A1", "qty": 2}]}, id="normal"),
        pytest.param({"order_id": "1004", "items": []}, id="empty-items"),
        pytest.param({"order_id": "1005"}, id="no-items-field"),
        pytest.param({"order_id": "1007", "items": None}, id="null-items"),
    ],
)
def test_accepts_an_order_that_keeps_to_the_contract(order):
    check_contract([order])


@pytest.mark.parametrize(
    "bad_qty",
    [
        pytest.param("two", id="text"),
        pytest.param(2.7, id="decimal"),
        pytest.param(True, id="boolean"),
        pytest.param(None, id="null"),
    ],
)
def test_rejects_a_quantity_that_is_not_an_integer(bad_qty):
    orders = [{"order_id": "1003", "items": [{"sku": "C2", "qty": bad_qty}]}]

    with pytest.raises(ContractViolation, match="order 1003.*qty"):
        check_contract(orders)


@pytest.mark.parametrize(
    "bad_qty",
    [
        pytest.param(0, id="zero"),
        pytest.param(-1, id="negative"),
    ],
)
def test_rejects_a_quantity_below_one(bad_qty):
    orders = [{"order_id": "1003", "items": [{"sku": "C2", "qty": bad_qty}]}]

    with pytest.raises(ContractViolation, match="order 1003.*qty"):
        check_contract(orders)


@pytest.mark.parametrize(
    "line",
    [
        pytest.param({"qty": 1}, id="no-sku"),
        pytest.param({"sku": None, "qty": 1}, id="null-sku"),
        pytest.param({"sku": "", "qty": 1}, id="empty-sku"),
        pytest.param({"sku": "   ", "qty": 1}, id="blank-sku"),
        pytest.param({"sku": 42, "qty": 1}, id="number-sku"),
    ],
)
def test_rejects_a_line_without_a_text_sku(line):
    orders = [{"order_id": "1003", "items": [line]}]

    with pytest.raises(ContractViolation, match="order 1003.*sku"):
        check_contract(orders)


@pytest.mark.parametrize(
    "order",
    [
        pytest.param({"items": []}, id="no-order-id"),
        pytest.param({"order_id": None, "items": []}, id="null-order-id"),
        pytest.param({"order_id": "", "items": []}, id="empty-order-id"),
        pytest.param({"order_id": "  ", "items": []}, id="blank-order-id"),
    ],
)
def test_rejects_an_order_without_an_order_id(order):
    with pytest.raises(ContractViolation, match="order_id"):
        check_contract([order])


def test_rejects_a_line_with_no_qty():
    orders = [{"order_id": "1003", "items": [{"sku": "C2"}]}]

    with pytest.raises(ContractViolation, match="order 1003.*qty"):
        check_contract(orders)


@pytest.mark.parametrize(
    "bad_line",
    [
        pytest.param(None, id="null-line"),
        pytest.param("junk", id="text-line"),
        pytest.param(["E5", 1], id="list-line"),
    ],
)
def test_rejects_a_line_that_is_not_an_object(bad_line):
    orders = [{"order_id": "1008", "items": [{"sku": "E5", "qty": 1}, bad_line]}]

    with pytest.raises(ContractViolation, match="order 1008.*line 2"):
        check_contract(orders)
