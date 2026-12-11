[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/Tyo-106/knapsack-blitz/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/Tyo-106/knapsack-blitz/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
Bounty: https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313

# 0/1 Knapsack Blitz — Fast Exact Python Solver

Exact pure-Python (standard library only, minimal C-module imports) solver for the 0/1 Knapsack problem in `main.py`, reading `/input/<id>.in` and writing `/output/<id>.out` (with local fallback to `./input/*.in` -> `./output/*.out`).

## Methods & Adaptive Dispatch

Each test case is parsed in bulk via `list(map(int, raw.split()))` and routed to the cheapest exact algorithm for its structure:

1. **Fast Trivial & All-Fit Pruning**:
   - Inline handling for `N <= 2` and `W == 0`.
   - C-level `sum(ws) <= W` check answers all-fit batches (e.g., `3 x 15,000` items) in microseconds.
   - Filters `weight > W` and `value == 0` items; immediately returns if `sum_w <= W` or `m <= 2`.

2. **Weight-Bucket Top-`W // w` Pruning (`N > W`)**:
   - For huge `N` and small `W` (e.g., `N = 20,000, W = 60`), groups values by weight `w` and retains only the `W // w` largest values per weight via `heapq.nlargest`, collapsing `20,000` items to at most `sum_{w=1}^{60} floor(60/w) = 280` items.

3. **Exact `O(N log N)` Convex Merge for Small Values (`v in {1, 2, 3, 4}`)**:
   - For small-value / huge-weight instances (e.g., `N = 500, v in 1..4`), uses exact min-plus convolution of convex prefix-weight sequences across residue classes `mod 2` and `mod 4` for `{1, 2, 4}` combined via a linear two-pointer scan with `{3}`.

4. **Exact Rational Efficiency Ordering & Constant-Ratio Bitset DP**:
   - Sorts by `v / w` descending via C-level tuple sort, then resolves any float64 ties with exact cross-multiplication (`v_i * w_j >= v_j * w_i`).
   - If all items share the exact same `v / w` ratio (e.g., subset-sum `v == w`) and `W <= 200,000`, solves via GCD-scaled Python big-int bitset DP (`bits |= (bits << w) & mask`).

5. **Lagrangian Variable Fixing + 2-Multiplier Cardinality Bound + Budgeted B&B**:
   - Computes greedy lower bounds around the break item `b` and fixes provably forced (`x_i = 1`) and excluded (`x_j = 0`) items using the Dantzig Lagrangian multiplier `lambda = v_b / w_b`.
   - For larger remaining cores (`nr > 16`), applies GCD weight scaling, a 1-swap lower bound improvement, and an exact 2-multiplier (capacity + cardinality `sum x_i <= K`) Lagrangian bound & variable fixing pass that closes strongly correlated instances (`v ~ w + 800`) immediately.
   - Runs a budgeted Branch-and-Bound pass (600 nodes; lightweight recursive DFS for `nr <= 18`, prefix-sum `bisect_right` iterative DFS for larger `nr`) which solves uncorrelated instances (including uncorrelated `N = 30` MITM and medium DP cases) in `< 0.3 ms`.

6. **Exact Fallback Solvers**:
   - **Packed-Int Expanding Core DP**: Balanced core expansion outward from the break item with exact Lagrangian and Pareto pruning for hard correlated DP instances that survive reduction.
   - **Packed-Int Meet-in-the-Middle (`nr <= 30`)**: Interleaved halves generated via incremental Timsort merges of `(w << shift) | v`, C-level running maximum via `itertools.accumulate(..., max)`, and a sentinel packed-int two-pointer scan.
   - **Capacity DP & Value DP**: Specialized list-comprehension inner loops with GCD weight scaling and `[lo, hi]` suffix-weight / reachability windowing.

## Benchmark Results

Measured with `python3 test_solver.py` (CPU time via `time.process_time()`, median of 3 runs after warmup, including full parsing & formatting):

| Shape | Cases | Items | Baseline v0 | Iteration 1 | Iteration 2 (Final) |
|---|---:|---:|---:|---:|---:|
| `1_edge_cases_50` | 50 | 103 | 0.12 ms | 0.11 ms | 0.10 ms |
| `2_small_1500` | 1500 | 11,813 | 34.28 ms | 23.22 ms | 22.80 ms |
| `3_all_fit_3x15000` | 3 | 45,000 | 14.55 ms | 14.97 ms | 14.66 ms |
| `4_n20000_w4000_250usable` | 1 | 20,000 | 6.61 ms | 6.22 ms | 6.31 ms |
| `4b_n20000_w4000_250corr` | 1 | 20,000 | 6.44 ms | 6.29 ms | 6.37 ms |
| `5_mixed_40` | 40 | 3,334 | 3.05 ms | 2.98 ms | 2.88 ms |
| `6a_mitm_26_28_30_uncorr` | 3 | 84 | 0.21 ms | 0.21 ms | 0.21 ms |
| `6b_mitm_26_28_30_hardcorr` | 3 | 84 | 81.73 ms | 38.93 ms | 37.69 ms |
| `7a_n150_w8000_w_plus_800` | 1 | 150 | 0.15 ms | 0.16 ms | 0.14 ms |
| `7b_n150_w8000_subsetsum` | 1 | 150 | 0.10 ms | 0.19 ms | 0.17 ms |
| `7c_n150_w8000_tightcorr` | 1 | 150 | 0.11 ms | 0.18 ms | 0.13 ms |
| `7d_n150_w8000_exact_w800` | 1 | 150 | 128.98 ms | 28.36 ms | 0.24 ms |
| `7e_n150_w7999_even_subset` | 1 | 150 | 123.94 ms | 0.11 ms | 0.16 ms |
| `8_n20000_w60` | 1 | 20,000 | 9.51 ms | 6.73 ms | 6.93 ms |
| `9_20cases_n80_120_w500_800` | 20 | 1,980 | 2.81 ms | 4.53 ms | 2.75 ms |
| `10_2cases_n500_v1_4` | 2 | 1,000 | 0.97 ms | 1.18 ms | 1.00 ms |
| **TOTAL (all 16 shapes)** | **1,630** | **123,772** | **413.54 ms** | **134.37 ms** | **102.53 ms** |

## Running Tests & Benchmarks

```bash
python3 test_solver.py          # Run correctness suite + benchmarks
python3 test_solver.py --bench  # Run benchmarks only
```
