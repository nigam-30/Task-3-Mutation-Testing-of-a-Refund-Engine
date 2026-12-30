"""Data-driven tests for worked_examples.csv using subTest.

Expected values come from worked_examples.csv, except where an example
contradicts REFUND-POLICY.md (WE-11 -> DOC-01) or where the engine contradicts
REFUND-POLICY.md (WE-17 -> DEF-02).
"""
import csv
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from refund_engine import (
    Booking,
    Cancellation,
    CancellationNotAllowed,
    InvalidCancellation,
    Seat,
    quote_refund,
)

CSV_PATH = Path(__file__).resolve().parents[1] / "worked_examples.csv"
ERRORS = {
    "CancellationNotAllowed": CancellationNotAllowed,
    "InvalidCancellation": InvalidCancellation,
}

# Known disagreements documented in DEFECTS.md:
ENGINE_DEFECT_EXAMPLES = {"WE-17"}  # DEF-02: R9 goodwill cap per seat instead of per request
DOC_DEFECT_EXAMPLES = {"WE-11"}     # DOC-01: CSV total omits GST refund (949.94 vs 997.44)


def paise(text: str) -> int:
    return int(Decimal(text) * 100)


def parse_row(row):
    seats = []
    for item in row["seats"].split(";"):
        seat_no, fare, age = item.split(":")
        seats.append(Seat(seat_no, paise(fare), int(age)))
    booked_at = datetime.strptime(row["booked_at"], "%Y-%m-%d %H:%M")
    departure_at = datetime.strptime(row["departure_at"], "%Y-%m-%d %H:%M")
    cancelled_at = datetime.strptime(row["cancelled_at"], "%Y-%m-%d %H:%M")
    booking = Booking(row["example_id"], tuple(seats), booked_at, departure_at, row["payment_mode"])
    cancellation = Cancellation(tuple(row["seats_cancelled"].split(";")), cancelled_at, row["cancelled_by"])
    return booking, cancellation


class TestWorkedExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with CSV_PATH.open(encoding="utf-8") as fh:
            cls.rows = list(csv.DictReader(fh))

    def test_valid_worked_examples(self):
        for row in self.rows:
            ex_id = row["example_id"]
            if ex_id in ENGINE_DEFECT_EXAMPLES or ex_id in DOC_DEFECT_EXAMPLES:
                continue
            with self.subTest(example_id=ex_id, rule=row["rule"]):
                booking, cancellation = parse_row(row)
                if row["expected_error"]:
                    with self.assertRaises(ERRORS[row["expected_error"]]):
                        quote_refund(booking, cancellation)
                else:
                    q = quote_refund(booking, cancellation)
                    self.assertEqual(sum(s.charge_paise for s in q.seats), paise(row["expected_charge"]))
                    self.assertEqual(sum(s.base_refund_paise for s in q.seats), paise(row["expected_base_refund"]))
                    self.assertEqual(sum(s.gst_refund_paise for s in q.seats), paise(row["expected_gst_refund"]))
                    self.assertEqual(q.fee_refund_paise, paise(row["expected_fee_refund"]))
                    self.assertEqual(q.goodwill_credit_paise, paise(row["expected_goodwill_credit"]))
                    self.assertEqual(q.total_refund_paise, paise(row["expected_total_refund"]))
                    self.assertEqual(q.refund_to, row["expected_refund_to"])
                    self.assertEqual(q.refund_days, int(row["expected_refund_days"]))

    def test_we11_follows_written_policy_not_csv_typo(self):
        # DOC-01: WE-11 CSV says expected_total_refund=949.94, omitting GST refund 47.50.
        # Under R1, total = base_refund (949.94) + gst_refund (47.50) + fee (0.00) = 997.44.
        row = next(r for r in self.rows if r["example_id"] == "WE-11")
        booking, cancellation = parse_row(row)
        q = quote_refund(booking, cancellation)
        self.assertEqual(sum(s.charge_paise for s in q.seats), 31666)
        self.assertEqual(sum(s.base_refund_paise for s in q.seats), 94994)
        self.assertEqual(sum(s.gst_refund_paise for s in q.seats), 4750)
        self.assertEqual(q.total_refund_paise, 99744)

    @unittest.expectedFailure  # DEF-02: R9 goodwill cap applied per seat instead of per request
    def test_we17_goodwill_capped_at_200_per_request(self):
        row = next(r for r in self.rows if r["example_id"] == "WE-17")
        booking, cancellation = parse_row(row)
        q = quote_refund(booking, cancellation)
        self.assertEqual(q.goodwill_credit_paise, paise(row["expected_goodwill_credit"]))


if __name__ == "__main__":
    unittest.main()
