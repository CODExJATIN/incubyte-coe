import pytest

from order_contract import ContractViolation, check_contract


def test_rejects_a_quantity_that_is_not_a_whole_number():
    orders = [{"order_id": "1003", "items": [{"sku": "C2", "qty": "two"}]}]

    with pytest.raises(ContractViolation, match="order 1003.*qty"):
        check_contract(orders)
