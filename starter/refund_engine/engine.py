"""Public entry point: quote_refund(booking, cancellation) -> RefundQuote."""
from dataclasses import dataclass
from datetime import datetime

from . import rules
from .errors import CancellationNotAllowed, InvalidCancellation
from .money import rupees

PASSENGER = "passenger"
OPERATOR = "operator"


@dataclass(frozen=True)
class Seat:
    seat_no: str
    base_fare_paise: int
    passenger_age: int


@dataclass(frozen=True)
class Booking:
    pnr: str
    seats: tuple
    booked_at: datetime
    departure_at: datetime
    payment_mode: str
    convenience_fee_paise: int = 3000


@dataclass(frozen=True)
class Cancellation:
    seat_nos: tuple
    cancelled_at: datetime
    by: str = PASSENGER


@dataclass(frozen=True)
class SeatRefund:
    seat_no: str
    base_fare_paise: int
    charge_paise: int
    base_refund_paise: int
    gst_refund_paise: int

    @property
    def total_paise(self) -> int:
        return self.base_refund_paise + self.gst_refund_paise


@dataclass(frozen=True)
class RefundQuote:
    pnr: str
    seats: tuple
    fee_refund_paise: int
    goodwill_credit_paise: int
    refund_to: str
    refund_days: int

    @property
    def total_refund_paise(self) -> int:
        return sum(s.total_paise for s in self.seats) + self.fee_refund_paise

    def summary(self) -> str:
        lines = [f"PNR {self.pnr}: refund {rupees(self.total_refund_paise)} to {self.refund_to}"
                 f" in {self.refund_days} working day(s)"]
        for s in self.seats:
            lines.append(f"  seat {s.seat_no}: charge {rupees(s.charge_paise)}, refund {rupees(s.total_paise)}")
        if self.goodwill_credit_paise:
            lines.append(f"  goodwill wallet credit {rupees(self.goodwill_credit_paise)}")
        return "\n".join(lines)


def quote_refund(booking: Booking, cancellation: Cancellation) -> RefundQuote:
    """Work out the refund for cancelling some or all seats of a booking."""
    _validate(booking, cancellation)
    by_no = {s.seat_no: s for s in booking.seats}
    chosen = [by_no[no] for no in cancellation.seat_nos]
    hours = rules.hours_before(booking.departure_at, cancellation.cancelled_at)
    operator = cancellation.by == OPERATOR
    if not operator and hours < rules.NO_CANCEL_HOURS:
        raise CancellationNotAllowed(f"{hours:.2f} hours before departure is too late to cancel")
    in_window = cancellation.cancelled_at - booking.booked_at <= rules.FREE_WINDOW

    seat_refunds = []
    for seat in chosen:
        if operator:
            charge = 0
        else:
            charge = rules.seat_charge(seat.base_fare_paise, hours, seat.passenger_age, in_window)
        base_refund = seat.base_fare_paise - charge
        gst = rules.gst_refund(seat.base_fare_paise, base_refund)
        seat_refunds.append(SeatRefund(seat.seat_no, seat.base_fare_paise, charge, base_refund, gst))

    all_seats = len(chosen) == len(booking.seats)
    fee_refund = booking.convenience_fee_paise if operator and all_seats else 0
    goodwill = rules.goodwill_credit([s.base_fare_paise for s in chosen]) if operator else 0
    refund_to = "wallet" if booking.payment_mode == "wallet" else "source"
    return RefundQuote(
        pnr=booking.pnr,
        seats=tuple(seat_refunds),
        fee_refund_paise=fee_refund,
        goodwill_credit_paise=goodwill,
        refund_to=refund_to,
        refund_days=rules.REFUND_DAYS[booking.payment_mode],
    )


def _validate(booking: Booking, cancellation: Cancellation) -> None:
    if cancellation.by not in (PASSENGER, OPERATOR):
        raise InvalidCancellation(f"unknown canceller: {cancellation.by!r}")
    if not cancellation.seat_nos:
        raise InvalidCancellation("no seats to cancel")
    if len(set(cancellation.seat_nos)) != len(cancellation.seat_nos):
        raise InvalidCancellation("a seat is listed twice")
    known = {s.seat_no for s in booking.seats}
    unknown = [no for no in cancellation.seat_nos if no not in known]
    if unknown:
        raise InvalidCancellation(f"seat(s) not in booking {booking.pnr}: {', '.join(unknown)}")
    if booking.payment_mode not in rules.REFUND_DAYS:
        raise InvalidCancellation(f"unknown payment mode: {booking.payment_mode!r}")
    if cancellation.cancelled_at < booking.booked_at:
        raise InvalidCancellation("cancellation time is before booking time")
