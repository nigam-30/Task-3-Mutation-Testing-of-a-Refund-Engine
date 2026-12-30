# Task 3: Mutation Testing of a Refund Engine

> **Summary of Findings (Read First):**
> - **Code untouched:** `refund_engine/` combined fingerprint is **`88dd674036000414`**.
> - **Mutation score:** raised from **37.1% (33/89 killed)** to **92.1% (82/89 killed)** while line coverage stayed **100.0%**.
> - **Urgent defects found:**
>   1. **DEF-01 (High, R4/R5):** `seat_charge()` applies the Rs 50 minimum **before** senior citizen halving instead of **after**.
>   2. **DEF-02 (High, R9):** `goodwill_credit()` rounds and caps goodwill at Rs 200 **per seat** instead of **per request** on total base fare.
>   3. **DOC-01 (Medium, R1/R7):** `worked_examples.csv` row `WE-11` omits GST refund in `expected_total_refund` (`949.94` instead of `997.44`).
> - **All remaining 7 survivors** are documented in [SURVIVORS.md](SURVIVORS.md) (2 provably equivalent, 5 dataclass `frozen=True` flags).

---

## Why a Program Can Have Mistakes Although All Tests Are Green

All 17 original tests in `test_engine.py` pass and execute 100% of the lines in `refund_engine/`, yet they only catch 37.1% of small deliberate bugs (mutants). Line coverage measures whether a statement **ran**, not whether a test **checked the exact right result**. Because the original tests used weak assertions such as "greater than 60000" or "less than the adult charge", they never checked exact slab boundaries (72h, 24h, 12h, 4h), exact rounding, or exact paise amounts. As a result, off-by-one boundary shifts, rounding errors, and wrong rule ordering can silently slip into production with every test green. Mutation testing reveals these blind spots by introducing small faults and checking whether the test suite actually fails. Writing exact, policy-derived assertions closed every policy blind spot and raised the mutation score to 92.1%.

---

## Ten-Case Edge Table (Rule R2 / R3 Time Boundaries)

| # | Rule | Case | Time Before Departure | Base Fare (Rs) | Expected Charge (Rs) | Expected Outcome |
| - | --- | --- | --- | --- | --- | --- |
| 1 | R3 | Well above 72h | 96h 00m | 850.00 | 85.00 (10%) | WE-01; total refund Rs 803.25 |
| 2 | R3 | **Exactly 72h** | 72h 00m | 850.00 | 85.00 (10%) | WE-02; `>= 72` keeps 10% |
| 3 | R3 | **1 min below 72h** | 71h 59m | 1200.00 | 300.00 (25%) | Drops into 25% slab |
| 4 | R3 | Mid 24–72h slab | 30h 00m | 1200.00 | 300.00 (25%) | WE-03; total refund Rs 945.00 |
| 5 | R3 | **Exactly 24h** | 24h 00m | 1200.00 | 300.00 (25%) | WE-04; `>= 24` keeps 25% |
| 6 | R3 | **1 min below 24h** | 23h 59m | 640.00 | 320.00 (50%) | Drops into 50% slab |
| 7 | R3 | **Exactly 12h** | 12h 00m | 640.00 | 320.00 (50%) | WE-06; `>= 12` keeps 50% |
| 8 | R3 | **1 min below 12h** | 11h 59m | 640.00 | 480.00 (75%) | Drops into 75% slab |
| 9 | R2/R3 | **Exactly 4h** | 4h 00m | 640.00 | 480.00 (75%) | WE-08; allowed, 75% slab |
| 10 | R2 | **1 min below 4h** | 3h 59m (3.983h) | 640.00 | — | Refused: `CancellationNotAllowed` |

---

## Key Deliverables

| File | Description |
| --- | --- |
| [starter/refund_engine/](starter/refund_engine/) | Unchanged code under test (fingerprint `88dd674036000414`) |
| [starter/tests/test_engine.py](starter/tests/test_engine.py) | Original 17 tests (unchanged) |
| [starter/tests/test_policy.py](starter/tests/test_policy.py) | Exact policy-based tests for R1–R12, boundaries, rounding, rule order, and summary |
| [starter/tests/test_worked_examples.py](starter/tests/test_worked_examples.py) | Data-driven `subTest` suite for all 26 rows of `worked_examples.csv` |
| [TEST-DESIGN.md](TEST-DESIGN.md) | Full test design matrix with hand-worked expected values |
| [DEFECTS.md](DEFECTS.md) | Detailed reports for `DEF-01`, `DEF-02`, and `DOC-01` |
| [SURVIVORS.md](SURVIVORS.md) | Verdict and proof for all 7 remaining survivors |
| [TEST-STRENGTH-NOTE.md](TEST-STRENGTH-NOTE.md) | One-page summary note for the refund team (with urgent fixes first) |
| [reports/mutation_before.csv](reports/mutation_before.csv) | Baseline mutation report (37.1%) |
| [reports/mutation_after.csv](reports/mutation_after.csv) | Post-test mutation report (92.1%) |
| [reports/coverage_before.txt](reports/coverage_before.txt) | Baseline line coverage (100.0%) |
| [reports/coverage_after.txt](reports/coverage_after.txt) | Post-test line coverage (100.0%) |

---

## Commands Run & Pasted Output

Run from `starter/`:

### 1. Fingerprint (`python ../tools/fingerprint.py`)

```text
73fc03293120fb0d  refund_engine/__init__.py
7dc79844edf4aa93  refund_engine/engine.py
4f90329200c4e30d  refund_engine/errors.py
cf97eda87a18573c  refund_engine/money.py
0bfd04b27ef3c8ac  refund_engine/rules.py
combined fingerprint: 88dd674036000414
```

### 2. Full Test Suite (`python -m unittest discover -s tests -t .`)

```text
...............................x............xx...x
----------------------------------------------------------------------
Ran 50 tests in 0.022s

OK (expected failures=4)
```

### 3. Mutation Testing — Before (`python ../tools/mutate.py --out ../reports/mutation_before.csv`)

```text
Mutants: 89  killed: 33  timeout: 0  survived: 56
Mutation score: 37.1%  ((killed + timeout) / total)
Survivors: M001 M002 M003 M004 M006 M007 M008 M012 M014 M017 M019 M020 M021 M022 M029 M032 M036 M037 M038 M039 M042 M044 M046 M047 M048 M049 M050 M051 M052 M053 M054 M055 M056 M057 M058 M059 M060 M061 M062 M063 M064 M065 M066 M067 M068 M069 M070 M071 M072 M075 M076 M079 M083 M085 M087 M089
Report written to ../reports/mutation_before.csv
```

### 4. Mutation Testing — After (`python ../tools/mutate.py --out ../reports/mutation_after.csv`)

```text
Mutants: 89  killed: 82  timeout: 0  survived: 7
Mutation score: 92.1%  ((killed + timeout) / total)
Survivors: M001 M003 M004 M006 M008 M036 M085
Report written to ../reports/mutation_after.csv
```

### 5. Line Coverage (`python ../tools/linecov.py --out ../reports/coverage_after.txt`)

```text
Tests run: 50  failures: 0  errors: 0  expected failures: 4

File                                Stmts   Miss   Cover   Missing lines
refund_engine/__init__.py               3      0  100.0%   
refund_engine/engine.py                83      0  100.0%   
refund_engine/errors.py                 2      0  100.0%   
refund_engine/money.py                  8      0  100.0%   
refund_engine/rules.py                 39      0  100.0%   
TOTAL                                 135      0  100.0%
```

*Data notice: all data is synthetic and created for Torodo. Sahyatri Coaches, its policy, passengers and amounts are fictional.*
