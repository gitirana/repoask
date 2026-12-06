from decimal import Decimal

TAX_RATE = Decimal("0.12")


def invoice_total(subtotal: Decimal) -> Decimal:
    return (subtotal * (1 + TAX_RATE)).quantize(Decimal("0.01"))


def apply_discount(subtotal: Decimal, percent: int) -> Decimal:
    if not 0 <= percent <= 50:
        raise ValueError("discount must be between 0 and 50 percent")
    return subtotal * (Decimal(100 - percent) / 100)
