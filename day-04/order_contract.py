class ContractViolation(Exception):
    pass


def check_contract(orders):
    for position, order in enumerate(orders, start=1):
        if not is_non_blank_text(order.get("order_id")):
            raise ContractViolation(f"order number {position} in the file: order_id {order.get('order_id')!r} is missing or blank")
        for line_number, item in enumerate(order.get("items") or [], start=1):
            if not isinstance(item, dict):
                raise ContractViolation(f"order {order['order_id']}: line {line_number} is {item!r}, not an object")
            if not is_non_blank_text(item.get("sku")):
                raise ContractViolation(f"order {order['order_id']}: sku {item.get('sku')!r} is not a non-blank text")
            if not is_positive_whole_number(item.get("qty")):
                raise ContractViolation(f"order {order['order_id']}: qty {item.get('qty')!r} is not a whole number above 0")


def is_non_blank_text(value):
    return isinstance(value, str) and value.strip() != ""


def is_positive_whole_number(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0
