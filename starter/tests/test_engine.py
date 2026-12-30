"""The refund team's existing tests. Line coverage of refund_engine: 100%.

Do not delete these tests. Add your own tests in new files in this folder.
"""
import unittest
from datetime import datetime, timedelta

from refund_engine import (Booking, Cancellation, CancellationNotAllowed, InvalidCancellation,
                           Seat, quote_refund)
from refund_engine import rules

DEPART = datetime(2026, 12, 20, 21, 30)


def booking(*fares, ages=None, mode="upi", booked_hours_before=200):
    ages = ages or [30] * len(fares)
    seats = tuple(Seat(f"L{i + 1}", fare, age) for i, (fare, age) in enumerate(zip(fares, ages)))
    return Booking("K7Q2X", seats, DEPART - timedelta(hours=booked_hours_before), DEPART, mode)


def cancel(hours_before, *seat_nos, by="passenger"):
    return Cancellation(tuple(seat_nos) or ("L1",), DEPART - timedelta(hours=hours_before), by)


class RefundEngineTest(unittest.TestCase):
    def test_quote_has_one_line_per_cancelled_seat(self):
        quote = quote_refund(booking(80000, 80000), cancel(100, "L1"))
        self.assertEqual(len(quote.seats), 1)

    def test_early_cancellation_refunds_most_of_the_fare(self):
        quote = quote_refund(booking(80000), cancel(100))
        self.assertGreater(quote.total_refund_paise, 60000)

    def test_two_day_cancellation(self):
        line = quote_refund(booking(80000), cancel(30)).seats[0]
        self.assertGreater(line.charge_paise, 0)
        self.assertLess(line.base_refund_paise, 80000)

    def test_same_day_cancellation(self):
        line = quote_refund(booking(80000), cancel(18)).seats[0]
        self.assertAlmostEqual(line.base_refund_paise, 40000, delta=2000)

    def test_late_cancellation(self):
        line = quote_refund(booking(80000), cancel(6)).seats[0]
        self.assertGreater(line.charge_paise, line.base_refund_paise)

    def test_too_late_is_refused(self):
        with self.assertRaises(CancellationNotAllowed):
            quote_refund(booking(80000), cancel(2))

    def test_senior_pays_less(self):
        adult = quote_refund(booking(80000), cancel(30)).seats[0]
        senior = quote_refund(booking(80000, ages=[65]), cancel(30)).seats[0]
        self.assertLess(senior.charge_paise, adult.charge_paise)

    def test_minimum_charge(self):
        line = quote_refund(booking(30000), cancel(100)).seats[0]
        self.assertGreaterEqual(line.charge_paise, 5000)

    def test_promo_fare_charge_capped(self):
        line = quote_refund(booking(3000), cancel(100)).seats[0]
        self.assertLessEqual(line.charge_paise, 3000)

    def test_free_cancellation_window(self):
        b = booking(80000, booked_hours_before=100.1)
        line = quote_refund(b, cancel(100)).seats[0]
        self.assertEqual(line.charge_paise, 0)

    def test_operator_cancellation_refunds_everything(self):
        quote = quote_refund(booking(80000, 80000), cancel(1, "L1", "L2", by="operator"))
        self.assertGreaterEqual(quote.total_refund_paise, 160000)
        self.assertGreater(quote.goodwill_credit_paise, 0)

    def test_gst_is_refunded(self):
        line = quote_refund(booking(80000), cancel(100)).seats[0]
        self.assertGreater(line.gst_refund_paise, 0)

    def test_refund_destination(self):
        self.assertEqual(quote_refund(booking(80000, mode="wallet"), cancel(100)).refund_to, "wallet")
        self.assertEqual(quote_refund(booking(80000, mode="upi"), cancel(100)).refund_to, "source")

    def test_refund_days_known_for_all_modes(self):
        for mode in ("wallet", "upi", "netbanking", "card"):
            quote = quote_refund(booking(80000, mode=mode), cancel(100))
            self.assertIsInstance(quote.refund_days, int)

    def test_summary_mentions_pnr(self):
        quote = quote_refund(booking(80000), cancel(1, by="operator"))
        self.assertIn("K7Q2X", quote.summary())

    def test_invalid_requests_rejected(self):
        b = booking(80000, 80000)
        bad = [
            Cancellation(("L9",), DEPART - timedelta(hours=100)),
            Cancellation(("L1", "L1"), DEPART - timedelta(hours=100)),
            Cancellation((), DEPART - timedelta(hours=100)),
            Cancellation(("L1",), DEPART - timedelta(hours=100), by="agent"),
            Cancellation(("L1",), DEPART - timedelta(hours=300)),
        ]
        for c in bad:
            with self.assertRaises(InvalidCancellation):
                quote_refund(b, c)
        with self.assertRaises(InvalidCancellation):
            quote_refund(booking(80000, mode="cash"), cancel(100))

    def test_slab_below_minimum_hours(self):
        with self.assertRaises(CancellationNotAllowed):
            rules.slab_percent(3)


if __name__ == "__main__":
    unittest.main()
