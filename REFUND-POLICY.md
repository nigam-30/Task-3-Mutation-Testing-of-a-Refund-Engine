# Sahyatri Coaches (fictional) · Refund policy v3.2

**Owner:** Customer Policy team · **In force from:** 1 December 2026 · **Applies to:** every online booking

This is the policy the refund engine (`refund_engine/`) must implement. When this document and any other source disagree (code, comments, worked examples), **this document wins**.

Each rule has an id (R1 to R12). Use the ids in your test names, test docstrings and defect reports.

## Definitions

- **Booking:** one PNR. It has 1 to 6 seats, a booking time, a departure time, a payment mode and a convenience fee.
- **Seat:** a seat number, the passenger's age, and the seat's **base fare** (the fare before GST).
- **Cancellation request:** a list of seat numbers from one booking, the time of the request, and who cancels: the `passenger` or the `operator` (Sahyatri itself, for example after a breakdown).
- All money is handled in **paise** (Rs 1 = 100 paise). "Round half up" means 0.5 paisa and above goes up: 112.5 paise becomes 113 paise.
- All times are India Standard Time.

## R1 · What a refund quote contains

For every cancelled seat: the cancellation **charge**, the **base refund** (base fare minus charge) and the **GST refund**. For the whole request: the **convenience fee refund**, any **goodwill credit**, where the money goes, and in how many working days. The **total refund** is the sum of every seat's base refund and GST refund, plus the convenience fee refund. Goodwill credit is not part of the total refund (it goes to the wallet separately).

## R2 · When a passenger may cancel

Let **h** be the time from the cancellation request to departure, in hours, **not rounded** (for example 3 hours 59 minutes is 3.983 hours). A passenger may cancel only if **h is 4 or more**. Otherwise the request is refused with `CancellationNotAllowed`. This includes requests after departure.

## R3 · Cancellation charge slabs (passenger)

The charge for each seat is a percentage of that seat's base fare, rounded half up to the paisa:

| Hours before departure (h) | Charge |
| --- | --- |
| 72 or more | 10% |
| 24 or more, but less than 72 | 25% |
| 12 or more, but less than 24 | 50% |
| 4 or more, but less than 12 | 75% |

## R4 · Senior citizens

If the passenger on a seat is **60 or older**, the slab charge from R3 for that seat is **halved** (rounded half up to the paisa).

## R5 · Minimum and maximum charge

After R4, the charge for a seat is **at least Rs 50**. The charge can never be **more than the seat's base fare**. (Promotional fares can be below Rs 50; for those the charge equals the fare.)

So the order for each seat is: slab charge (R3), then senior halving (R4), then the Rs 50 minimum, then the base-fare cap.

## R6 · Free-cancellation window

If the passenger cancels **within 15 minutes of booking** (15 minutes 0 seconds still counts) **and h is 24 or more**, the charge for every seat is **zero**. R3, R4 and R5 do not apply in this case. The convenience fee is still not refunded (R10).

## R7 · GST

GST is 5% of each seat's base fare, rounded half up to the paisa. The **GST refund** for a seat is that seat's GST multiplied by (base refund ÷ base fare), rounded half up to the paisa.

## R8 · Operator cancellation

When the **operator** cancels, the charge is **zero** for every cancelled seat, whatever the time, even after departure. R2 to R6 do not apply.

## R9 · Goodwill credit

When the operator cancels, the passenger also gets a goodwill wallet credit of **10% of the total base fare of the seats in the request**, rounded half up to the paisa, **capped at Rs 200 per request**. Passengers who cancel themselves get no goodwill credit.

## R10 · Convenience fee

Every booking has a convenience fee of **Rs 30** (one fee per booking, not per seat).

- It is refunded **in full** only when the **operator cancels every seat** of the booking.
- It is **never** refunded when the passenger cancels, including inside the free-cancellation window, and including when the passenger cancels every seat.
- When the operator cancels only some seats, it is not refunded.

## R11 · Where the money goes, and when

| Payment mode | Refund goes to | Working days |
| --- | --- | --- |
| `wallet` | `wallet` | 0 |
| `upi` | `source` | 3 |
| `netbanking` | `source` | 5 |
| `card` | `source` | 7 |

## R12 · Invalid requests

These requests are refused with `InvalidCancellation`: an empty seat list; the same seat listed twice; a seat that is not in the booking; a canceller other than `passenger` or `operator`; a payment mode not in R11; a request time earlier than the booking time. A request at exactly the booking time is valid.

## Two examples in words

1. A passenger books seat L1 (base fare Rs 850, age 34) and cancels 96 hours before departure, paid by UPI. R3 gives 10%, so the charge is Rs 85.00 and the base refund is Rs 765.00. GST on the seat is Rs 42.50, so the GST refund is 42.50 × 765 ÷ 850 = Rs 38.25. Total refund Rs 803.25 to the source account in 3 working days. No fee refund, no goodwill credit.
2. The operator cancels both seats of a booking (Rs 700 each) one hour before departure. Charge zero on both. Base refund Rs 1,400.00, GST refund Rs 70.00, convenience fee Rs 30.00 refunded (all seats cancelled by the operator), total refund Rs 1,500.00. Goodwill credit: 10% of Rs 1,400 = Rs 140.00, below the Rs 200 cap, to the wallet.

More examples are in `worked_examples.csv`. They were typed by the policy team by hand.
