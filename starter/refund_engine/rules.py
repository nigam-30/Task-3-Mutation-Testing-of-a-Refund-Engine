"""The rules of REFUND-POLICY.md v3.2, one small function per rule."""
from datetime import timedelta

from .errors import CancellationNotAllowed
from .money import halve, percent_of, ratio_of

NO_CANCEL_HOURS = 4                                  # R2
SLABS = ((72, 10), (24, 25), (12, 50), (4, 75))      # R3: (at least this many hours, charge %)
SENIOR_AGE = 60                                      # R4
MIN_CHARGE_PAISE = 5000                              # R5: Rs 50
FREE_WINDOW = timedelta(minutes=15)                  # R6
FREE_WINDOW_MIN_HOURS = 24                           # R6
GST_PERCENT = 5                                      # R7
GOODWILL_PERCENT = 10                                # R9
GOODWILL_CAP_PAISE = 20000                           # R9: Rs 200
REFUND_DAYS = {"wallet": 0, "upi": 3, "netbanking": 5, "card": 7}   # R11


def hours_before(departure_at, moment) -> float:
    """Hours from `moment` until departure (R2). Not rounded."""
    return (departure_at - moment).total_seconds() / 3600


def slab_percent(hours: float) -> int:
    """Cancellation charge percentage for a passenger cancellation (R3)."""
    for min_hours, percent in SLABS:
        if hours >= min_hours:
            return percent
    raise CancellationNotAllowed(f"passenger cancellation needs at least {NO_CANCEL_HOURS} hours")


def seat_charge(base_fare_paise: int, hours: float, passenger_age: int, in_free_window: bool) -> int:
    """Cancellation charge for one seat cancelled by the passenger (R3 to R6)."""
    if in_free_window and hours >= FREE_WINDOW_MIN_HOURS:
        return 0
    charge = percent_of(base_fare_paise, slab_percent(hours))
    charge = max(charge, MIN_CHARGE_PAISE)
    if passenger_age >= SENIOR_AGE:
        charge = halve(charge)
    if charge > base_fare_paise:
        charge = base_fare_paise
    return charge


def seat_gst(base_fare_paise: int) -> int:
    """GST collected on one seat (R7)."""
    return percent_of(base_fare_paise, GST_PERCENT)


def gst_refund(base_fare_paise: int, base_refund_paise: int) -> int:
    """GST refunded in proportion to the base fare refunded (R7)."""
    return ratio_of(seat_gst(base_fare_paise), base_refund_paise, base_fare_paise)


def goodwill_credit(base_fares_paise) -> int:
    """Wallet credit when the operator cancels (R9)."""
    total = 0
    for fare in base_fares_paise:
        total += min(percent_of(fare, GOODWILL_PERCENT), GOODWILL_CAP_PAISE)
    return total
