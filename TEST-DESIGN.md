# Test Design — Sahyatri Coaches Refund Engine (Policy v3.2)

All expected values below were worked out by hand from `REFUND-POLICY.md` (rules R1–R12) using exact integer arithmetic in paise (Rs 1 = 100 paise) and round-half-up rounding. None were copied from running the engine.

## Quick 10-Case Edge Table (Rule R2 / R3 Time Boundaries)

| # | Rule | Case Description | Hours Before Departure | Base Fare (Rs) | Expected Charge (Rs) | Expected Base Refund (Rs) | Expected Outcome / Note |
| - | --- | --- | --- | --- | --- | --- | --- |
| 1 | R3 | Well above 72h slab | 96h 00m | 850.00 | 85.00 (10%) | 765.00 | WE-01; GST refund Rs 38.25, total Rs 803.25 |
| 2 | R3 | **Exactly 72h** (boundary) | 72h 00m | 850.00 | 85.00 (10%) | 765.00 | WE-02; `>= 72` keeps 10% |
| 3 | R3 | **1 min below 72h** | 71h 59m | 1200.00 | 300.00 (25%) | 900.00 | Drops into 25% slab |
| 4 | R3 | Mid 24–72h slab | 30h 00m | 1200.00 | 300.00 (25%) | 900.00 | WE-03; GST refund Rs 45.00, total Rs 945.00 |
| 5 | R3 | **Exactly 24h** (boundary) | 24h 00m | 1200.00 | 300.00 (25%) | 900.00 | WE-04; `>= 24` keeps 25% |
| 6 | R3 | **1 min below 24h** | 23h 59m | 640.00 | 320.00 (50%) | 320.00 | Drops into 50% slab |
| 7 | R3 | **Exactly 12h** (boundary) | 12h 00m | 640.00 | 320.00 (50%) | 320.00 | WE-06; `>= 12` keeps 50% |
| 8 | R3 | **1 min below 12h** | 11h 59m | 640.00 | 480.00 (75%) | 160.00 | Drops into 75% slab |
| 9 | R2/R3 | **Exactly 4h** (minimum allowed) | 4h 00m | 640.00 | 480.00 (75%) | 160.00 | WE-08; allowed, 75% slab |
| 10 | R2 | **1 min below 4h** | 3h 59m (3.983h) | 640.00 | — | — | Refused: `CancellationNotAllowed` |

---

## Full Policy-Based Test Matrix (`tests/test_policy.py` & `tests/test_worked_examples.py`)

| Rule | Condition / Boundary / Interaction | Input | Hand-Worked Expected Value | Test Name |
| --- | --- | --- | --- | --- |
| R1 | Summary string formatting (rupees & paise) | PNR `PNR99`, fare `85000p`, 96h, `upi` | `"PNR PNR99: refund Rs 803.25 to source in 3 working day(s)\n  seat L1: charge Rs 85.00, refund Rs 803.25"` | `test_r1_summary_formats_exact_rupees_and_paise` |
| R2 | Exact 4h allowed (direct & via `quote_refund`) | `64000p`, `h=4.0` | Charge `48000p`, base refund `16000p`, GST refund `800p`, total `16800p` | `test_r2_r3_exactly_4_hours_allowed_charges_75_percent`, `test_r2_direct_slab_percent_at_exact_4_hours` |
| R2 | 3h 59m (not rounded) refused | `64000p`, `h=3h59m` | Raises `CancellationNotAllowed` | `test_r2_one_minute_below_4_hours_refused` |
| R3 | Exact 72h boundary | `85000p`, `h=72h00m` | 10% = `8500p`, base `76500p`, GST `3825p`, total `80325p` | `test_r3_exactly_72_hours_charges_10_percent` |
| R3 | 1 min below 72h | `120000p`, `h=71h59m` | 25% = `30000p`, base `90000p`, GST `4500p`, total `94500p` | `test_r3_one_minute_below_72_hours_charges_25_percent` |
| R3 | Exact 24h boundary | `120000p`, `h=24h00m` | 25% = `30000p`, base `90000p`, GST `4500p`, total `94500p` | `test_r3_exactly_24_hours_charges_25_percent` |
| R3 | 1 min below 24h | `64000p`, `h=23h59m` | 50% = `32000p`, base `32000p`, GST `1600p`, total `33600p` | `test_r3_one_minute_below_24_hours_charges_50_percent` |
| R3 | Exact 12h boundary | `64000p`, `h=12h00m` | 50% = `32000p`, base `32000p`, GST `1600p`, total `33600p` | `test_r3_exactly_12_hours_charges_50_percent` |
| R3 | 1 min below 12h | `64000p`, `h=11h59m` | 75% = `48000p`, base `16000p`, GST `800p`, total `16800p` | `test_r3_one_minute_below_12_hours_charges_75_percent` |
| R4 | Age 59 (just below senior) | `90000p`, age `59`, `h=30h` | 25% = `22500p` (not halved) | `test_r4_age_59_is_not_senior` |
| R4 | Age 60 (exact senior boundary) | `120000p`, age `60`, `h=18h` | 50% = `60000p` → halved = `30000p`, total `94500p` | `test_r4_age_exactly_60_is_senior_and_halves_even_charge` |
| R4/R7 | Senior halving + GST half-up rounding | `90000p`, age `60`, `h=30h` | Charge `11250p`, base `78750p`, GST `4500 * 78750 / 90000 = 3937.5` → `3938p`, total `82688p` | `test_r4_senior_halving_rounds_half_up` |
| R5 | Minimum Rs 50 charge exact | `32000p`, age `22`, `h=96h` | 10% = `3200p` → min `5000p`, base `27000p`, GST `1350p`, total `28350p` | `test_r5_minimum_charge_50_rupees_exact` |
| R5 | Promotional fare below Rs 50 capped at fare | `4000p`, age `19`, `h=96h` | Charge `4000p`, base `0p`, GST `0p`, total `0p` | `test_r5_promo_fare_below_50_capped_at_fare` |
| R4+R5 | **Order rule**: senior halve BEFORE Rs 50 min | `70000p`, age `65`, `h=96h` | `7000` → halve `3500` → min `5000p` (expectedFailure: **DEF-01**) | `test_r4_r5_order_senior_halved_before_min_charge` |
| R6 | Exact 15m 0s after booking & exact 24h before departure | `110000p`, `dt=15m00s`, `h=24h` | Charge `0p`, base `110000p`, GST `5500p`, fee `0p`, total `115500p` | `test_r6_exact_15_minutes_and_exact_24_hours_is_free` |
| R6 | 15m 1s after booking (just past window) | `110000p`, `dt=15m01s`, `h=50h` | Normal 25% = `27500p` | `test_r6_15_minutes_1_second_after_booking_not_free` |
| R6 | Inside 15m but `h=23h59m` (< 24h) | `110000p`, `dt=10m`, `h=23h59m` | Normal 50% = `55000p` | `test_r6_inside_15_minutes_but_below_24_hours_not_free` |
| R7 | `percent_of` + `ratio_of` half-up rounding | `63330p`, `h=30h` | 25% = `15832.5` → `15833p`, base `47497p`, GST `3166.5` → `3167p`, GST refund `2375p`, total `49872p` | `test_r7_percent_half_up_exact` |
| R7 | `halve` even & odd half-up rounding | `30000p`, `30001p` | `15000p`, `15001p` | `test_r7_halve_even_and_odd_exact` |
| R8/R9/R10 | Operator cancels all seats (below Rs 200 cap) | 2 × `70000p`, `h=1h`, `operator` | Charge `0p`, fee `3000p`, goodwill `14000p`, total `150000p` | `test_r8_r9_r10_operator_cancels_all_seats_below_cap` |
| R8 | Operator cancels after departure | `134000p`, `h=-2h`, `operator` | Charge `0p`, fee `3000p`, goodwill `13400p`, total `143700p` | `test_r8_operator_cancels_after_departure` |
| R9 | Single seat hits Rs 200 cap | `250000p`, `h=1h`, `operator` | Goodwill `min(25000, 20000) = 20000p` | `test_r9_single_seat_hits_exact_200_rupee_cap` |
| R9 | **Multi-seat cap**: capped per request (not per seat) | 3 × `95000p`, `operator` | 10% of `285000p` = `28500p` → capped `20000p` (expectedFailure: **DEF-02**) | `test_r9_multi_seat_goodwill_capped_per_request` |
| R9 | **Multi-seat rounding**: round once on total fare | 2 × `10005p`, `operator` | 10% of `20010p` = `2001p` (expectedFailure: **DEF-02**) | `test_r9_multi_seat_goodwill_rounds_once_on_total` |
| R10 | Operator cancels 1 of 2 seats | 2 × `88000p`, cancel `L2`, `operator` | Fee refund `0p`, goodwill `8800p`, total `92400p` | `test_r10_operator_partial_cancellation_does_not_refund_fee` |
| R10 | Passenger cancels all seats | 2 × `80000p`, cancel `L1,L2`, `passenger` | Fee refund `0p`, goodwill `0p` | `test_r10_passenger_cancelling_all_seats_does_not_refund_fee` |
| R11 | All 4 payment modes exact destination & days | `wallet`, `upi`, `netbanking`, `card` | `("wallet", 0)`, `("source", 3)`, `("source", 5)`, `("source", 7)` | `test_r11_all_payment_modes_exact_days_and_destination` |
| R12 | Cancel at **exact** booking time | `cancelled_at == booked_at` | Valid; free window applies (`charge=0`, `total=105000p`) | `test_r12_cancel_at_exact_booking_time_is_valid` |
| R1–R12 | 24 valid worked examples via `subTest` | `worked_examples.csv` (except WE-11, WE-17) | Exact CSV values in paise | `test_valid_worked_examples` |
| R1/R7 | WE-11 corrected to written policy (**DOC-01**) | `L7:633.30:30;L8:633.30:31` | Total `99744p` (not CSV `94994p`) | `test_we11_follows_written_policy_not_csv_typo` |
| R9 | WE-17 multi-seat goodwill cap (**DEF-02**) | 3 × `950.00`, `operator` | Goodwill `20000p` (expectedFailure: **DEF-02**) | `test_we17_goodwill_capped_at_200_per_request` |
