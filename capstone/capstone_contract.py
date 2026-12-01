from datetime import datetime

ACCEPTED_STATUSES = ["placed", "shipped", "delivered", "cancelled"]


class ContractViolation(Exception):
    pass


def check_contract(orders):
    for order in orders:
        order_id = order.get("order_id")
        if not isinstance(order_id, int) or isinstance(order_id, bool) or order_id <= 0:
            raise ContractViolation(f"order_id {order_id!r} is not a whole number above 0")
        for field in ["placed_at", "updated_at"]:
            if not is_iso_timestamp_with_timezone(order.get(field)):
                raise ContractViolation(f"order {order_id}: {field} {order.get(field)!r} is not an ISO timestamp with a timezone")
        if order.get("status") not in ACCEPTED_STATUSES:
            raise ContractViolation(f"order {order_id}: status {order.get('status')!r} is not one of {ACCEPTED_STATUSES}")


def is_iso_timestamp_with_timezone(value):
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False
