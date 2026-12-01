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
