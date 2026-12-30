"""Policy-based exact-value tests for Sahyatri refund engine (REFUND-POLICY.md v3.2).

Every expected value in this file is worked out by hand from REFUND-POLICY.md
(rules R1-R12), never copied from running the engine.
Tests that disagree with the current engine are marked @unittest.expectedFailure
with the matching defect ID from DEFECTS.md.
"""
import unittest
from datetime import datetime, timedelta

from refund_engine import (
    Booking,
    Cancellation,
    CancellationNotAllowed,
    InvalidCancellation,
    Seat,
    quote_refund,
)
from refund_engine import rules

DEPART = datetime(2026, 12, 18, 21, 30)


def make_booking(
    fares_paise,
    ages=None,
    mode="upi",
    booked_delta=timedelta(hours=216),
    convenience_fee_paise=3000,
    pnr="SAH101",
):
    ages = ages or [30] * len(fares_paise)
    seats = tuple(
        Seat(f"L{i + 1}", fare, age)
        for i, (fare, age) in enumerate(zip(fares_paise, ages))
    )
    return Booking(
        pnr=pnr,
        seats=seats,
        booked_at=DEPART - booked_delta,
        departure_at=DEPART,
        payment_mode=mode,
        convenience_fee_paise=convenience_fee_paise,
    )


def make_cancel(hours_before=None, *seat_nos, by="passenger", cancelled_at=None):
    moment = cancelled_at if cancelled_at is not None else DEPART - timedelta(hours=hours_before)
    return Cancellation(tuple(seat_nos) or ("L1",), moment, by)


class TestRuleR2AndR3SlabsAndBoundaries(unittest.TestCase):
    """Exact time boundaries for R2 (minimum 4h) and R3 (72h/24h/12h/4h slabs)."""

    def test_r3_exactly_72_hours_charges_10_percent(self):
        # Fare Rs 850.00 (85000p), h = 72.0 exactly -> R3 slab 10%.
        # Charge = 8500p. Base refund = 76500p.
        # GST = 5% of 85000 = 4250p. GST refund = 4250 * 76500 / 85000 = 3825p.
        # Total = 76500 + 3825 = 80325p.
        q = quote_refund(make_booking([85000]), make_cancel(72))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 8500)
        self.assertEqual(s.base_refund_paise, 76500)
        self.assertEqual(s.gst_refund_paise, 3825)
        self.assertEqual(q.total_refund_paise, 80325)
        self.assertEqual(q.fee_refund_paise, 0)
        self.assertEqual(q.goodwill_credit_paise, 0)

    def test_r3_one_minute_below_72_hours_charges_25_percent(self):
        # h = 71h 59m (not rounded!) -> R3 slab 25%.
        # Fare Rs 1200.00 (120000p) -> charge 30000p, base refund 90000p, GST refund 4500p.
        t = DEPART - timedelta(hours=71, minutes=59)
        q = quote_refund(make_booking([120000]), make_cancel(cancelled_at=t))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 30000)
        self.assertEqual(s.base_refund_paise, 90000)
        self.assertEqual(s.gst_refund_paise, 4500)
        self.assertEqual(q.total_refund_paise, 94500)

    def test_r3_exactly_24_hours_charges_25_percent(self):
        # h = 24.0 exactly -> R3 slab 25%.
        q = quote_refund(make_booking([120000]), make_cancel(24))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 30000)
        self.assertEqual(s.base_refund_paise, 90000)
        self.assertEqual(s.gst_refund_paise, 4500)
        self.assertEqual(q.total_refund_paise, 94500)

    def test_r3_one_minute_below_24_hours_charges_50_percent(self):
        # h = 23h 59m -> R3 slab 50%.
        # Fare Rs 640.00 (64000p) -> charge 32000p, base refund 32000p, GST refund 1600p.
        t = DEPART - timedelta(hours=23, minutes=59)
        q = quote_refund(make_booking([64000]), make_cancel(cancelled_at=t))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 32000)
        self.assertEqual(s.base_refund_paise, 32000)
        self.assertEqual(s.gst_refund_paise, 1600)
        self.assertEqual(q.total_refund_paise, 33600)

    def test_r3_exactly_12_hours_charges_50_percent(self):
        # h = 12.0 exactly -> R3 slab 50%.
        q = quote_refund(make_booking([64000]), make_cancel(12))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 32000)
        self.assertEqual(s.base_refund_paise, 32000)
        self.assertEqual(s.gst_refund_paise, 1600)
        self.assertEqual(q.total_refund_paise, 33600)

    def test_r3_one_minute_below_12_hours_charges_75_percent(self):
        # h = 11h 59m -> R3 slab 75%.
        # Fare Rs 640.00 (64000p) -> charge 48000p, base refund 16000p, GST refund 800p.
        t = DEPART - timedelta(hours=11, minutes=59)
        q = quote_refund(make_booking([64000]), make_cancel(cancelled_at=t))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 48000)
        self.assertEqual(s.base_refund_paise, 16000)
        self.assertEqual(s.gst_refund_paise, 800)
        self.assertEqual(q.total_refund_paise, 16800)

    def test_r2_r3_exactly_4_hours_allowed_charges_75_percent(self):
        # h = 4.0 exactly -> allowed (R2), R3 slab 75%.
        q = quote_refund(make_booking([64000]), make_cancel(4))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 48000)
        self.assertEqual(s.base_refund_paise, 16000)
        self.assertEqual(s.gst_refund_paise, 800)
        self.assertEqual(q.total_refund_paise, 16800)

    def test_r2_one_minute_below_4_hours_refused(self):
        # h = 3h 59m = 3.983h (< 4, not rounded) -> CancellationNotAllowed.
        t = DEPART - timedelta(hours=3, minutes=59)
        with self.assertRaises(CancellationNotAllowed):
            quote_refund(make_booking([64000]), make_cancel(cancelled_at=t))

    def test_r2_direct_slab_percent_at_exact_4_hours(self):
        self.assertEqual(rules.slab_percent(4), 75)


class TestRuleR4AndR5SeniorMinAndCap(unittest.TestCase):
    """Exact senior citizen age boundary, halving rounding, Rs 50 min, fare cap, and rule order."""

    def test_r4_age_59_is_not_senior(self):
        # Fare Rs 900.00 (90000p), h = 30h -> 25% = 22500p (not halved).
        q = quote_refund(make_booking([90000], ages=[59]), make_cancel(30))
        self.assertEqual(q.seats[0].charge_paise, 22500)

    def test_r4_age_exactly_60_is_senior_and_halves_even_charge(self):
        # Fare Rs 1200.00 (120000p), age 60, h = 18h -> 50% = 60000p -> halved = 30000p.
        # Base refund = 90000p, GST = 6000p, GST refund = 4500p, total = 94500p.
        q = quote_refund(make_booking([120000], ages=[60]), make_cancel(18))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 30000)
        self.assertEqual(s.base_refund_paise, 90000)
        self.assertEqual(s.gst_refund_paise, 4500)
        self.assertEqual(q.total_refund_paise, 94500)

    def test_r4_senior_halving_rounds_half_up(self):
        # Fare Rs 900.00 (90000p), age 60, h = 30h -> 25% = 22500p -> halved = 11250p.
        # Base refund = 78750p. GST = 5% of 90000 = 4500p.
        # GST refund = 4500 * 78750 / 90000 = 3937.5p -> round half up = 3938p.
        q = quote_refund(make_booking([90000], ages=[60]), make_cancel(30))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 11250)
        self.assertEqual(s.base_refund_paise, 78750)
        self.assertEqual(s.gst_refund_paise, 3938)
        self.assertEqual(q.total_refund_paise, 82688)

    def test_r5_minimum_charge_50_rupees_exact(self):
        # Fare Rs 320.00 (32000p), age 22, h = 96h -> 10% = 3200p -> min 5000p.
        q = quote_refund(make_booking([32000], ages=[22]), make_cancel(96))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 5000)
        self.assertEqual(s.base_refund_paise, 27000)
        self.assertEqual(s.gst_refund_paise, 1350)
        self.assertEqual(q.total_refund_paise, 28350)

    def test_r5_promo_fare_below_50_capped_at_fare(self):
        # Fare Rs 40.00 (4000p), age 19, h = 96h -> charge capped at 4000p, refund 0p.
        q = quote_refund(make_booking([4000], ages=[19]), make_cancel(96))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 4000)
        self.assertEqual(s.base_refund_paise, 0)
        self.assertEqual(s.gst_refund_paise, 0)
        self.assertEqual(q.total_refund_paise, 0)

    @unittest.expectedFailure  # DEF-01: R4/R5 order bug — engine applies Rs 50 min before senior halving
    def test_r4_r5_order_senior_halved_before_min_charge(self):
        # Policy R5 order: slab (R3) -> senior halve (R4) -> Rs 50 min (R5) -> fare cap (R5).
        # Fare Rs 700.00 (70000p), age 65, h = 96h:
        #   R3: 10% of 70000 = 7000p
        #   R4: halved = 3500p
        #   R5: max(3500, 5000) = 5000p  (engine returns 3500p!)
        q = quote_refund(make_booking([70000], ages=[65]), make_cancel(96))
        self.assertEqual(q.seats[0].charge_paise, 5000)


class TestRuleR6FreeWindow(unittest.TestCase):
    """Exact 15-minute window and 24-hour departure boundary for R6."""

    def test_r6_exact_15_minutes_and_exact_24_hours_is_free(self):
        # Booked 24h 15m before departure, cancelled exactly 15m 0s after booking (h = 24.0).
        b = make_booking([110000], booked_delta=timedelta(hours=24, minutes=15))
        q = quote_refund(b, make_cancel(cancelled_at=b.booked_at + timedelta(minutes=15)))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 0)
        self.assertEqual(s.base_refund_paise, 110000)
        self.assertEqual(s.gst_refund_paise, 5500)
        self.assertEqual(q.fee_refund_paise, 0)  # R10: fee never refunded for passenger
        self.assertEqual(q.total_refund_paise, 115500)

    def test_r6_15_minutes_1_second_after_booking_not_free(self):
        # 1 second past the 15-minute window -> normal 25% slab applies.
        b = make_booking([110000], booked_delta=timedelta(hours=50, minutes=16))
        t = b.booked_at + timedelta(minutes=15, seconds=1)
        q = quote_refund(b, make_cancel(cancelled_at=t))
        self.assertEqual(q.seats[0].charge_paise, 27500)  # 25% of 110000

    def test_r6_inside_15_minutes_but_below_24_hours_not_free(self):
        # Cancelled 10m after booking, 23h 59m before departure -> R3 50% slab applies.
        b = make_booking([110000], booked_delta=timedelta(hours=24, minutes=9))
        t = b.booked_at + timedelta(minutes=10)
        q = quote_refund(b, make_cancel(cancelled_at=t))
        self.assertEqual(q.seats[0].charge_paise, 55000)  # 50% of 110000


class TestRuleR7Rounding(unittest.TestCase):
    """Round-half-up arithmetic for percent_of, ratio_of, and halve."""

    def test_r7_percent_half_up_exact(self):
        # 10% of 105p = 10.5p -> 11p. 5% of 110p = 5.5p -> 6p.
        # Fare Rs 1.05 (105p): 5% = 5.25 -> 5p.
        # Fare Rs 633.30 (63330p), 25% -> 15832.5p -> 15833p charge.
        # Base refund = 63330 - 15833 = 47497p.
        # GST = 5% of 63330 = 3166.5p -> 3167p.
        # GST refund = 3167 * 47497 / 63330 = 2375.249... -> 2375p.
        q = quote_refund(make_booking([63330]), make_cancel(30))
        s = q.seats[0]
        self.assertEqual(s.charge_paise, 15833)
        self.assertEqual(s.base_refund_paise, 47497)
        self.assertEqual(s.gst_refund_paise, 2375)
        self.assertEqual(q.total_refund_paise, 49872)

    def test_r7_halve_even_and_odd_exact(self):
        # Direct exact checks on policy half-up rounding helper.
        self.assertEqual(rules.halve(30000), 15000)
        self.assertEqual(rules.halve(30001), 15001)


class TestRuleR8R9R10OperatorGoodwillAndFee(unittest.TestCase):
    """Operator cancellation, goodwill credit, convenience fee, and multi-seat cap order."""

    def test_r8_r9_r10_operator_cancels_all_seats_below_cap(self):
        # 2 seats x Rs 700.00 (70000p), operator cancels 1h before departure.
        # Charge = 0, base refund = 140000p, GST = 7000p, fee = 3000p (default).
        # Total = 150000p. Goodwill = 10% of 140000 = 14000p (< 20000p cap).
        b = make_booking([70000, 70000], mode="upi")
        q = quote_refund(b, make_cancel(1, "L1", "L2", by="operator"))
        self.assertEqual(q.seats[0].charge_paise, 0)
        self.assertEqual(q.seats[1].charge_paise, 0)
        self.assertEqual(q.fee_refund_paise, 3000)
        self.assertEqual(q.goodwill_credit_paise, 14000)
        self.assertEqual(q.total_refund_paise, 150000)

    def test_r8_operator_cancels_after_departure(self):
        # Operator cancels 2h after departure -> still full refund + fee + goodwill.
        t = DEPART + timedelta(hours=2)
        q = quote_refund(make_booking([134000]), make_cancel(cancelled_at=t, by="operator"))
        self.assertEqual(q.seats[0].charge_paise, 0)
        self.assertEqual(q.fee_refund_paise, 3000)
        self.assertEqual(q.goodwill_credit_paise, 13400)
        self.assertEqual(q.total_refund_paise, 143700)

    def test_r9_single_seat_hits_exact_200_rupee_cap(self):
        # Single seat Rs 2500.00 (250000p): 10% = 25000p -> capped at 20000p (Rs 200).
        q = quote_refund(make_booking([250000]), make_cancel(1, by="operator"))
        self.assertEqual(q.goodwill_credit_paise, 20000)

    @unittest.expectedFailure  # DEF-02: R9 goodwill cap applied per seat instead of per request
    def test_r9_multi_seat_goodwill_capped_per_request(self):
        # WE-17: 3 seats x Rs 950.00 = Rs 2850.00 total base fare.
        # Policy R9: 10% of total (285000p) = 28500p -> capped at 20000p per request.
        # Engine sums min(9500, 20000) three times = 28500p!
        b = make_booking([95000, 95000, 95000])
        q = quote_refund(b, make_cancel(10, "L1", "L2", "L3", by="operator"))
        self.assertEqual(q.goodwill_credit_paise, 20000)

    @unittest.expectedFailure  # DEF-02: R9 rounding also happens per seat instead of on total fare
    def test_r9_multi_seat_goodwill_rounds_once_on_total(self):
        # 2 seats x Rs 100.05 (10005p) = 20010p total.
        # Policy R9: 10% of 20010p = 2001p.
        # Engine sums round(1000.5) + round(1000.5) = 1001 + 1001 = 2002p.
        b = make_booking([10005, 10005])
        q = quote_refund(b, make_cancel(10, "L1", "L2", by="operator"))
        self.assertEqual(q.goodwill_credit_paise, 2001)

    def test_r10_operator_partial_cancellation_does_not_refund_fee(self):
        # Operator cancels 1 of 2 seats -> fee refund is 0.
        b = make_booking([88000, 88000], mode="netbanking")
        q = quote_refund(b, make_cancel(10, "L2", by="operator"))
        self.assertEqual(q.fee_refund_paise, 0)
        self.assertEqual(q.goodwill_credit_paise, 8800)
        self.assertEqual(q.total_refund_paise, 92400)

    def test_r10_passenger_cancelling_all_seats_does_not_refund_fee(self):
        # Passenger cancels all seats -> fee refund is STILL 0.
        b = make_booking([80000, 80000])
        q = quote_refund(b, make_cancel(96, "L1", "L2", by="passenger"))
        self.assertEqual(q.fee_refund_paise, 0)
        self.assertEqual(q.goodwill_credit_paise, 0)


class TestRuleR11R12AndSummary(unittest.TestCase):
    """Exact refund destinations, working days, R12 exact boundary, and summary formatting."""

    def test_r11_all_payment_modes_exact_days_and_destination(self):
        expected = [
            ("wallet", "wallet", 0),
            ("upi", "source", 3),
            ("netbanking", "source", 5),
            ("card", "source", 7),
        ]
        for mode, dest, days in expected:
            with self.subTest(mode=mode):
                q = quote_refund(make_booking([99000], mode=mode), make_cancel(80))
                self.assertEqual(q.refund_to, dest)
                self.assertEqual(q.refund_days, days)

    def test_r12_cancel_at_exact_booking_time_is_valid(self):
        # Policy R12: "A request at exactly the booking time is valid."
        b = make_booking([100000], booked_delta=timedelta(hours=50))
        q = quote_refund(b, make_cancel(cancelled_at=b.booked_at))
        self.assertEqual(q.seats[0].charge_paise, 0)  # inside free window and >= 24h
        self.assertEqual(q.total_refund_paise, 105000)

    def test_r1_summary_formats_exact_rupees_and_paise(self):
        q = quote_refund(make_booking([85000], pnr="PNR99"), make_cancel(96))
        expected = (
            "PNR PNR99: refund Rs 803.25 to source in 3 working day(s)\n"
            "  seat L1: charge Rs 85.00, refund Rs 803.25"
        )
        self.assertEqual(q.summary(), expected)


if __name__ == "__main__":
    unittest.main()
