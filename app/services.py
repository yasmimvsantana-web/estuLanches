from decimal import Decimal
from typing import Iterable


def calculate_order_total(lines: Iterable[tuple[Decimal, int]]) -> Decimal:
    return sum((price * quantity for price, quantity in lines), Decimal("0.00"))
