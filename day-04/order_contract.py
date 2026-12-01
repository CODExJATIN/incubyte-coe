class ContractViolation(Exception):
    pass


def check_contract(orders):
    for order in orders:
        for item in order.get("items") or []:
            if not is_non_blank_text(item.get("sku")):
                raise ContractViolation(f"order {order['order_id']}: sku {item.get('sku')!r} is not a non-blank text")
            if not is_positive_whole_number(item["qty"]):
                raise ContractViolation(f"order {order['order_id']}: qty {item['qty']!r} is not a whole number above 0")


def is_non_blank_text(value):
    return isinstance(value, str) and value.strip() != ""


def is_positive_whole_number(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0
