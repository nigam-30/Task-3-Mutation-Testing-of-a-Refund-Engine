# Defects Found — Sahyatri Coaches Refund Engine (Policy v3.2)

> **Executive Summary:** Two code defects (`DEF-01`, `DEF-02`) cause the refund engine to miscalculate passenger charges and operator goodwill credits relative to `REFUND-POLICY.md` v3.2. One documentation defect (`DOC-01`) exists in `worked_examples.csv`. Neither `refund_engine/` nor `worked_examples.csv` was modified; failing policy tests are marked `@unittest.expectedFailure` with the defect ID.

| ID | Location | Type | Rule | Severity | Summary | Failing Test(s) |
| --- | --- | --- | --- | --- | --- | --- |
| **DEF-01** | `refund_engine/rules.py:37-39` (`seat_charge`) | Code defect | R4, R5 | High | Minimum charge (Rs 50) is applied **before** senior halving instead of **after** | `test_r4_r5_order_senior_halved_before_min_charge` |
| **DEF-02** | `refund_engine/rules.py:55-60` (`goodwill_credit`) | Code defect | R9 | High | Goodwill 10% rounding and Rs 200 cap are applied **per seat** instead of **per request** on total base fare | `test_r9_multi_seat_goodwill_capped_per_request`, `test_r9_multi_seat_goodwill_rounds_once_on_total`, `test_we17_goodwill_capped_at_200_per_request` |
| **DOC-01** | `worked_examples.csv` (`WE-11`) | Documentation defect | R1, R7 | Medium | `expected_total_refund` omits the GST refund (states `949.94` instead of `997.44`) | `test_we11_follows_written_policy_not_csv_typo` (passes against policy) |

---

## DEF-01: Senior halving (R4) and Rs 50 minimum charge (R5) applied in wrong order

- **Rule violated:** R4 and R5 (`REFUND-POLICY.md`). R5 explicitly defines the order per seat:
  > "So the order for each seat is: slab charge (R3), then senior halving (R4), then the Rs 50 minimum, then the base-fare cap."
- **Where:** `starter/refund_engine/rules.py`, function `seat_charge`:
  ```python
  charge = percent_of(base_fare_paise, slab_percent(hours))
  charge = max(charge, MIN_CHARGE_PAISE)
  if passenger_age >= SENIOR_AGE:
      charge = halve(charge)
  if charge > base_fare_paise:
      charge = base_fare_paise
  ```
- **Reproducing input:** Seat base fare `Rs 700.00` (70000 paise), passenger age `65` (senior), cancelled `96` hours before departure by `passenger`.
- **Expected (from policy):**
  1. R3 slab charge: 10% of 70000 = `7000` paise (Rs 70.00)
  2. R4 senior halving: 7000 / 2 = `3500` paise (Rs 35.00)
  3. R5 minimum charge: `max(3500, 5000)` = **`5000` paise (Rs 50.00)**
- **Actual (from engine):**
  1. R3 slab charge: 10% of 70000 = `7000` paise
  2. R5 minimum charge (too early): `max(7000, 5000)` = `7000` paise
  3. R4 senior halving (too late): `halve(7000)` = **`3500` paise (Rs 35.00)**
- **Impact:** Senior passengers on low-to-medium fares cancelling early are undercharged by up to Rs 25 per seat (e.g., on a Rs 300 fare at 96h, policy charges Rs 50.00 while the engine charges Rs 25.00).
- **Recommended fix:** Swap the `max(charge, MIN_CHARGE_PAISE)` line to run **after** the `if passenger_age >= SENIOR_AGE: charge = halve(charge)` block.
- **Test:** `tests/test_policy.py::TestRuleR4AndR5SeniorMinAndCap::test_r4_r5_order_senior_halved_before_min_charge` (`@unittest.expectedFailure`).

---

## DEF-02: Operator goodwill credit (R9) capped and rounded per seat instead of per request

- **Rule violated:** R9 (`REFUND-POLICY.md`):
  > "When the operator cancels, the passenger also gets a goodwill wallet credit of **10% of the total base fare of the seats in the request**, rounded half up to the paisa, **capped at Rs 200 per request**."
- **Where:** `starter/refund_engine/rules.py`, function `goodwill_credit`:
  ```python
  def goodwill_credit(base_fares_paise) -> int:
      total = 0
      for fare in base_fares_paise:
          total += min(percent_of(fare, GOODWILL_PERCENT), GOODWILL_CAP_PAISE)
      return total
  ```
- **Reproducing input A (cap violation — WE-17):** 3 seats of `Rs 950.00` (95000 paise each; total base fare `Rs 2,850.00`), cancelled by `operator`.
  - **Expected (from policy):** 10% of 285000 = 28500, capped at **`20000` paise (Rs 200.00)** per request.
  - **Actual (from engine):** `min(9500, 20000) × 3` = **`28500` paise (Rs 285.00)** — overpays Rs 85.00!
- **Reproducing input B (rounding drift):** 2 seats of `Rs 100.05` (10005 paise each; total base fare `20010` paise), cancelled by `operator`.
  - **Expected (from policy):** 10% of 20010 = **`2001` paise (Rs 20.01)**.
  - **Actual (from engine):** `percent_of(10005, 10) + percent_of(10005, 10)` = `1001 + 1001` = **`2002` paise (Rs 20.02)** — overpays 1 paisa.
- **Impact:** Direct financial overpayment on multi-seat operator cancellations totaling more than Rs 2,000, plus 1-paisa rounding drift on multi-seat odd fares.
- **Recommended fix:**
  ```python
  return min(percent_of(sum(base_fares_paise), GOODWILL_PERCENT), GOODWILL_CAP_PAISE)
  ```
- **Tests:**
  - `tests/test_policy.py::TestRuleR8R9R10OperatorGoodwillAndFee::test_r9_multi_seat_goodwill_capped_per_request` (`@unittest.expectedFailure`)
  - `tests/test_policy.py::TestRuleR8R9R10OperatorGoodwillAndFee::test_r9_multi_seat_goodwill_rounds_once_on_total` (`@unittest.expectedFailure`)
  - `tests/test_worked_examples.py::TestWorkedExamples::test_we17_goodwill_capped_at_200_per_request` (`@unittest.expectedFailure`)

---

## DOC-01: `worked_examples.csv` row `WE-11` omits GST refund from total

- **Rule violated:** R1 (`REFUND-POLICY.md`):
  > "The **total refund** is the sum of every seat's base refund and GST refund, plus the convenience fee refund."
- **Where:** `worked_examples.csv`, row `WE-11` (`L7:633.30:30;L8:633.30:31`, cancelled between 24h and 72h).
- **Arithmetic check:**
  - `expected_charge` = `316.66` (158.33 × 2)
  - `expected_base_refund` = `949.94` (474.97 × 2)
  - `expected_gst_refund` = `47.50` (23.75 × 2)
  - `expected_fee_refund` = `0.00`
  - **Policy total (`base + gst + fee`):** `949.94 + 47.50 + 0.00` = **`997.44`**
  - **CSV `expected_total_refund`:** **`949.94`** (off by `47.50` — GST refund was left out).
- **Status:** The policy wins. `test_we11_follows_written_policy_not_csv_typo` asserts the policy total (`99744` paise) and **passes** on the engine.
- **Recommended fix:** Update `WE-11` column `expected_total_refund` in `worked_examples.csv` from `949.94` to `997.44`.
