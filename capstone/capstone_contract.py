class ContractViolation(Exception):
    pass


def check_contract(orders):
    for order in orders:
        order_id = order.get("order_id")
        if not isinstance(order_id, int) or isinstance(order_id, bool) or order_id <= 0:
            raise ContractViolation(f"order_id {order_id!r} is not a whole number above 0")
