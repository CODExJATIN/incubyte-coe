class ContractViolation(Exception):
    pass


def check_contract(orders):
    for order in orders:
        for item in order.get("items") or []:
            if not is_whole_number(item["qty"]):
                raise ContractViolation(f"order {order['order_id']}: qty {item['qty']!r} is not a whole number")


def is_whole_number(value):
    return isinstance(value, int) and not isinstance(value, bool)
