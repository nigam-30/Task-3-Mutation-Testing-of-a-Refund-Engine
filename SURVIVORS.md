# Surviving Mutants Analysis

After adding policy-based exact-value tests (`tests/test_policy.py` and `tests/test_worked_examples.py`), the mutation score rose from **37.1% (33/89)** to **92.1% (82/89)**. Every policy-relevant mutant is killed (**82/82 = 100%**). Only **7 mutants** survived: **2 are provably equivalent**, and **5 mutate dataclass immutability flags** outside the written refund policy.

| ID | File & Line | Operator | Original → Mutant | Verdict | Reasoning |
| --- | --- | --- | --- | --- | --- |
| `M001` | `refund_engine/engine.py:13` | CRP | `@dataclass(frozen=True)` → `frozen=False` (`Seat`) | **Not worth killing** | `REFUND-POLICY.md` specifies refund calculations, not Python dataclass mutability. No refund calculation calls mutating attribute assignment on `Seat`. |
| `M003` | `refund_engine/engine.py:20` | CRP | `@dataclass(frozen=True)` → `frozen=False` (`Booking`) | **Not worth killing** | Same as `M001`: immutability of `Booking` is an internal API safeguard, not a refund policy rule (R1–R12). |
| `M004` | `refund_engine/engine.py:30` | CRP | `@dataclass(frozen=True)` → `frozen=False` (`Cancellation`) | **Not worth killing** | Same as `M001`: `Cancellation` mutability does not affect any quote output unless a caller deliberately mutates the object. |
| `M006` | `refund_engine/engine.py:37` | CRP | `@dataclass(frozen=True)` → `frozen=False` (`SeatRefund`) | **Not worth killing** | Same as `M001`: policy tests assert computed field values, not `FrozenInstanceError` on write. |
| `M008` | `refund_engine/engine.py:50` | CRP | `@dataclass(frozen=True)` → `frozen=False` (`RefundQuote`) | **Not worth killing** | Same as `M001`: immutability of the returned quote dataclass is outside R1–R12. |
| `M036` | `refund_engine/money.py:6` | CRP | `amount_paise * percent * 2 + 100` → `+ 101` | **Equivalent** | **Proof:** For every integer `amount_paise` and `percent`, let `N = amount_paise * percent`. Then `2N + 100` is always **even**, and the divisor `200` is **even**. Write `2N + 100 = 200q + r` where `r` is even and `0 ≤ r ≤ 198`. Adding 1 gives `2N + 101 = 200q + (r + 1)` with `1 ≤ r + 1 ≤ 199 < 200`. Floor division by `200` therefore returns `q` in both cases for **every integer input**. |
| `M085` | `refund_engine/rules.py:40` | ROR-B | `if charge > base_fare_paise:` → `>=` | **Equivalent** | **Proof:** The body of the branch is `charge = base_fare_paise`. When `charge == base_fare_paise`, entering the branch assigns `charge` the exact value it already holds. For `charge > base_fare_paise` and `charge < base_fare_paise`, both versions behave identically. No input can distinguish them. |

---

## Verification Notes

- **`M036` edge check:** Even at half-up boundaries like `N = 50` (0.5 paisa):
  - Original: `(2 * 50 + 100) // 200 = 200 // 200 = 1`
  - Mutant: `(2 * 50 + 101) // 200 = 201 // 200 = 1`
  And just below half-up (`N = 49`):
  - Original: `(2 * 49 + 100) // 200 = 198 // 200 = 0`
  - Mutant: `(2 * 49 + 101) // 200 = 199 // 200 = 0`
- **Why we did not artificially kill `M001, M003, M004, M006, M008`:** Testing `FrozenInstanceError` would raise the raw score to 87/89 (97.8%), but it tests an implementation detail rather than `REFUND-POLICY.md`. Leaving them explicitly categorized as *not worth killing* gives an honest picture of policy test strength (**92.1% overall; 100% of killable policy mutants**).
