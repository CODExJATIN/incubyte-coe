class ContractViolation(Exception):
    pass


def check_contract(orders):
    for order in orders:
        for item in order["items"]:
            if not isinstance(item["qty"], int):
                raise ContractViolation(f"order {order['order_id']}: qty {item['qty']!r} is not a whole number")
