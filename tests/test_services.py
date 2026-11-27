from decimal import Decimal

from app.services import calculate_order_total


def test_calculate_order_total_uses_decimal_and_combines_lines():
    total = calculate_order_total([
        (Decimal("3.50"), 2),
        (Decimal("1.25"), 1),
    ])

    assert total == Decimal("8.25")


def test_calculate_order_total_for_empty_order_is_zero():
    assert calculate_order_total([]) == Decimal("0.00")
