"""Money helpers. Every amount is an integer number of paise (Rs 1 = 100 paise)."""


def percent_of(amount_paise: int, percent: int) -> int:
    """percent % of an amount, rounded half up to the nearest paisa."""
    return (amount_paise * percent * 2 + 100) // 200


def ratio_of(amount_paise: int, numerator: int, denominator: int) -> int:
    """amount x numerator / denominator, rounded half up to the nearest paisa."""
    return (2 * amount_paise * numerator + denominator) // (2 * denominator)


def halve(amount_paise: int) -> int:
    """Half of an amount, rounded half up to the nearest paisa."""
    return (amount_paise + 1) // 2


def rupees(amount_paise: int) -> str:
    """Format paise as rupees with two decimals, for example 123456 -> 'Rs 1234.56'."""
    return f"Rs {amount_paise // 100}.{amount_paise % 100:02d}"
