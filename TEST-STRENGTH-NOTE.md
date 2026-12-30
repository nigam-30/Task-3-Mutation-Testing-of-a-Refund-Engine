# Test Strength Note — Sahyatri Coaches Refund Engine

> **Summary — Most Urgent Fixes First**
> - **DEF-02 (High, R9):** Operator goodwill credit is capped at Rs 200 and rounded **per seat** instead of **per request** on total base fare (`rules.py:55-60`). Multi-seat operator cancellations over Rs 2,000 overpay (e.g., WE-17 pays Rs 285.00 instead of Rs 200.00).
> - **DEF-01 (High, R4/R5):** Rs 50 minimum charge is applied **before** senior citizen halving instead of **after** (`rules.py:37-39`), undercharging seniors on low/mid fares by up to Rs 25/seat (e.g., Rs 700 fare at 96h charges Rs 35.00 instead of Rs 50.00).
> - **DOC-01 (Medium, R1/R7):** `worked_examples.csv` row `WE-11` omits the GST refund in `expected_total_refund` (`949.94` instead of `997.44`).
> - **Test strength:** Mutation score jumped from **37.1% (33/89)** to **92.1% (82/89)** with zero changes to `refund_engine/` (fingerprint `88dd674036000414`).

## Before vs After

| Metric | Original Suite (`test_engine.py`) | Strengthened Suite (`+test_policy.py`, `+test_worked_examples.py`) |
| --- | --- | --- |
| Tests run | 17 passed | 50 passed (4 `@unittest.expectedFailure` naming DEF-01/DEF-02) |
| Line coverage | 100.0% (135/135) | 100.0% (135/135) |
| Mutation score | **37.1%** (33 killed, 56 survived) | **92.1%** (82 killed, 7 survived) |
| Policy mutants killed | 33 / 82 (40.2%) | **82 / 82 (100.0%)** |

## Why 100% Line Coverage Still Let Bugs Through

Line coverage only proves that Python *executed* a line during the test run — not that the test asserted the right answer. The original 17 tests used weak checks like `assertGreater(quote.total_refund_paise, 60000)` and `assertGreaterEqual(line.charge_paise, 5000)`. That let every boundary (`72h`, `24h`, `12h`, `4h`, `15m`, age `60`), rounding helper (`percent_of`, `ratio_of`, `halve`), and rule-ordering line run at 100% coverage while 56 of 89 small deliberate bugs passed silently.

## Three Survivors Killed by the New Tests

1. **`M076` (`rules.py:27`, `hours >= min_hours` → `hours > min_hours`):** Survived the original suite because tests only checked interior hours (`100`, `30`, `18`, `6`). Killed by `test_r3_exactly_72_hours_charges_10_percent` (and exact 24h, 12h, and 4h boundary tests).
2. **`M047` (`money.py:16`, `(amount_paise + 1) // 2` → `+ 2`):** Survived because the original senior test only checked `senior.charge_paise < adult.charge_paise`. Killed by `test_r7_halve_even_and_odd_exact` and `test_r4_age_exactly_60_is_senior_and_halves_even_charge`, which assert exact paise.
3. **`M068` (`rules.py:15`, `GOODWILL_CAP_PAISE = 20000` → `20001`):** Survived because the original operator test only checked `goodwill_credit_paise > 0`. Killed by `test_r9_single_seat_hits_exact_200_rupee_cap`, which asserts exact `20000` paise.

## Remaining 7 Survivors

Of the 7 surviving mutants, **2 are provably equivalent** (`M036` and `M085` — see `SURVIVORS.md` for proofs) and **5 change `@dataclass(frozen=True)` to `frozen=False`** (`M001`, `M003`, `M004`, `M006`, `M008`), which are internal immutability flags outside `REFUND-POLICY.md`.

## CI Recommendation

**Yes — add a mutation-score gate in CI for `refund_engine/`.** The package is small (135 statements, 89 mutants) and the entire mutation run finishes in **~31 seconds** using the standard library. Recommended policy: run `tools/mutate.py` on every pull request touching `refund_engine/` and fail the build if the mutation score drops below **90%**.
