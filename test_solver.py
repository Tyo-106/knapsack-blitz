import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

import main as solver


def brute_force(ws, vs, W):
    n = len(ws)
    best = 0
    for mask in range(1 << n):
        sw = 0
        sv = 0
        for i in range(n):
            if (mask >> i) & 1:
                sw += ws[i]
                if sw > W:
                    break
                sv += vs[i]
        else:
            if sv > best:
                best = sv
    return best


def textbook_cap_dp(ws, vs, W):
    dp = [0] * (W + 1)
    for w, v in zip(ws, vs):
        if w > W or v == 0:
            continue
        for c in range(W, w - 1, -1):
            nv = dp[c - w] + v
            if nv > dp[c]:
                dp[c] = nv
    return dp[W]


def textbook_val_dp(ws, vs, W):
    items = [(w, v) for w, v in zip(ws, vs) if w <= W and v > 0]
    total_v = sum(v for _, v in items)
    inf = W + 1
    dp = [inf] * (total_v + 1)
    dp[0] = 0
    for w, v in items:
        for val in range(total_v, v - 1, -1):
            nw = dp[val - v] + w
            if nw < dp[val]:
                dp[val] = nw
    for val in range(total_v, -1, -1):
        if dp[val] <= W:
            return val
    return 0


def format_batch(cases):
    lines = [str(len(cases))]
    for ws, vs, W in cases:
        lines.append(f"{len(ws)} {W}")
        for w, v in zip(ws, vs):
            lines.append(f"{w} {v}")
    return ("\n".join(lines) + "\n").encode("ascii")


def run_correctness_tests():
    rng = random.Random(20261210)
    print("Running correctness tests...")

    # 1. Explicit edge cases
    edge_cases = [
        ([], [], 0, 0),
        ([], [], 10**18, 0),
        ([1], [100], 0, 0),
        ([10], [100], 9, 0),
        ([10], [100], 10, 100),
        ([10], [0], 10, 0),
        ([10**12, 10**12], [10**9, 10**9], 10**18, 2 * 10**9),
        ([10**12, 10**12], [10**9, 10**9], 10**12, 10**9),
        ([10**12, 10**12 + 1], [10**9, 10**9], 10**12, 10**9),
        ([1, 2, 3], [0, 0, 0], 10, 0),
        ([5, 5, 5], [10, 20, 30], 10, 50),
        ([5, 5, 5], [10, 20, 30], 15, 60),
        ([10**12 - 1, 10**12 - 2, 10**12 - 3], [10**9, 10**9, 10**9], 2 * 10**12 - 5, 2 * 10**9),
    ]
    # Float64 ratio-collision adversarial case:
    # Choose pairs where v1/w1 == v2/w2 in float64 but differ rationally
    # w1 = 10^12, v1 = 10^9; w2 = 10^12 - 1, v2 = 10^9 (ratio differs by ~1e-15, still distinct)
    # Use very close fractions: k*a vs k*a+1 around 10^12
    adv_ws = [10**12 - 1, 10**12, 10**12 - 2, 5 * 10**11, 5 * 10**11 + 1]
    adv_vs = [10**9, 10**9, 10**9 - 1, 5 * 10**8, 5 * 10**8]
    edge_cases.append((adv_ws, adv_vs, 15 * 10**11, brute_force(adv_ws, adv_vs, 15 * 10**11)))

    for idx, (ws, vs, W, expected) in enumerate(edge_cases):
        got = solver.solve_case(ws, vs, W)
        assert got == expected, f"Edge case {idx} failed: got {got}, expected {expected}"
    print(f"  [PASS] {len(edge_cases)} edge cases")

    # 2. Random small cases vs brute force (including testing individual sub-solvers)
    small_count = 0
    for trial in range(400):
        n = rng.randint(0, 14)
        mode = trial % 8
        if mode == 0:  # general small
            ws = [rng.randint(1, 50) for _ in range(n)]
            vs = [rng.randint(0, 100) for _ in range(n)]
            W = rng.randint(0, max(1, sum(ws) + 10))
        elif mode == 1:  # huge weights & values
            ws = [rng.randint(10**10, 10**12) for _ in range(n)]
            vs = [rng.randint(10**7, 10**9) for _ in range(n)]
            W = int(sum(ws) * rng.uniform(0.2, 0.8)) if n else 0
        elif mode == 2:  # strongly correlated
            ws = [rng.randint(1, 200) for _ in range(n)]
            vs = [w + 50 + rng.randint(-5, 5) for w in ws]
            W = int(sum(ws) * rng.uniform(0.3, 0.7)) if n else 0
        elif mode == 3:  # subset sum (v == w)
            ws = [rng.randint(1, 100) for _ in range(n)]
            vs = list(ws)
            W = int(sum(ws) * rng.uniform(0.3, 0.7)) if n else 0
        elif mode == 4:  # values in {1..4}
            ws = [rng.randint(1, 10**12) for _ in range(n)]
            vs = [rng.randint(1, 4) for _ in range(n)]
            W = int(sum(ws) * rng.uniform(0.1, 0.9)) if n else 0
        elif mode == 5:  # values in {0..4}, some zero, missing some values
            choices = rng.sample([0, 1, 2, 3, 4], rng.randint(1, 5))
            ws = [rng.randint(1, 1000) for _ in range(n)]
            vs = [rng.choice(choices) for _ in range(n)]
            W = int(sum(ws) * rng.uniform(0.1, 0.9)) if n else 0
        elif mode == 6:  # tiny W, many duplicate weights
            W = rng.randint(1, 10)
            ws = [rng.randint(1, W + 3) for _ in range(n)]
            vs = [rng.randint(0, 1000) for _ in range(n)]
        else:  # near-identical ratios
            base = rng.randint(10**8, 10**9)
            ws = [base * rng.randint(1, 10) + rng.randint(-2, 2) for _ in range(n)]
            ws = [max(1, w) for w in ws]
            vs = [max(0, w // 1000 + rng.randint(-1, 1)) for w in ws]
            W = int(sum(ws) * rng.uniform(0.3, 0.7)) if n else 0

        expected = brute_force(ws, vs, W)
        got = solver.solve_case(ws, vs, W)
        assert got == expected, f"Small trial {trial} (mode={mode}) failed: got {got}, expected {expected}"

        # Also directly test sub-solvers on usable items
        items = [(w, v) for w, v in zip(ws, vs) if w <= W and v > 0]
        if items:
            sv = sum(v for _, v in items)
            assert solver._solve_mitm(list(items), W, sv) == expected, f"MITM failed trial {trial}"
            if W <= 500:
                assert solver._solve_cap_dp(list(items), W) == expected, f"CapDP failed trial {trial}"
            sorted_items = sorted(items, key=lambda x: x[1] / x[0], reverse=True)
            for i in range(len(sorted_items) - 1):
                if sorted_items[i][1] * sorted_items[i + 1][0] < sorted_items[i + 1][1] * sorted_items[i][0]:
                    j = i + 1
                    cur = sorted_items[j]
                    while j > 0 and sorted_items[j - 1][1] * cur[0] < cur[1] * sorted_items[j - 1][0]:
                        sorted_items[j] = sorted_items[j - 1]
                        j -= 1
                    sorted_items[j] = cur
            ok_ec, ans_ec = solver._solve_expanding_core(sorted_items, W, 0, max_states=10000)
            assert ok_ec and ans_ec == expected, f"ExpandingCore failed trial {trial}: {ok_ec}, {ans_ec} vs {expected}"
            if sv <= 500:
                assert solver._solve_val_dp(list(items), W, sv) == expected, f"ValDP failed trial {trial}"
            if max(v for _, v in items) <= 4:
                assert solver._solve_v1234(list(items), W) == expected, f"v1234 failed trial {trial}"
        small_count += 1
    print(f"  [PASS] {small_count} random small cases + sub-solver cross-checks vs brute force")

    # 3. Medium cases vs textbook DP
    med_tests = []
    # Capacity DP random
    for _ in range(15):
        n = rng.randint(40, 80)
        W = rng.randint(200, 500)
        ws = [rng.randint(1, W) for _ in range(n)]
        vs = [rng.randint(1, 10**6) for _ in range(n)]
        med_tests.append(("cap_rand", ws, vs, W, "cap"))
    # Strongly correlated N=100 W=1500 (noisy, exact, and even-weight odd-W)
    for _ in range(5):
        n = 100
        W = 1500
        ws = [rng.randint(1, 300) for _ in range(n)]
        vs = [w + 800 + rng.randint(-20, 20) for w in ws]
        med_tests.append(("strong_corr_noisy", ws, vs, W, "cap"))
    for _ in range(5):
        n = 100
        W = 1500
        ws = [rng.randint(1, 300) for _ in range(n)]
        vs = [w + 800 for w in ws]
        med_tests.append(("strong_corr_exact", ws, vs, W, "cap"))
    for _ in range(5):
        n = 100
        W = 1499
        ws = [rng.randint(1, 150) * 2 for _ in range(n)]
        vs = [w + 800 + rng.randint(-5, 5) for w in ws]
        med_tests.append(("strong_corr_even_oddW", ws, vs, W, "cap"))
    # Subset sum N=80 W=1000 and even-weight odd-W
    for _ in range(5):
        n = 80
        W = 1000
        ws = [rng.randint(1, 200) for _ in range(n)]
        vs = list(ws)
        med_tests.append(("subset_sum", ws, vs, W, "cap"))
    for _ in range(3):
        n = 80
        W = 999
        ws = [rng.randint(1, 100) * 2 for _ in range(n)]
        vs = list(ws)
        med_tests.append(("subset_sum_even_oddW", ws, vs, W, "cap"))
    # Huge N, tiny W (N=2000, W=60)
    for _ in range(5):
        n = 2000
        W = 60
        ws = [rng.randint(1, 80) for _ in range(n)]
        vs = [rng.randint(0, 10**6) for _ in range(n)]
        med_tests.append(("huge_n_tiny_w", ws, vs, W, "cap"))
    # Value DP v in 0..10
    for _ in range(10):
        n = rng.randint(40, 80)
        ws = [rng.randint(10**8, 10**12) for _ in range(n)]
        vs = [rng.randint(0, 10) for _ in range(n)]
        W = int(sum(ws) * rng.uniform(0.2, 0.6))
        med_tests.append(("val_dp_0_10", ws, vs, W, "val"))
    # Value DP N=300, v in 1..4
    for _ in range(5):
        n = 300
        ws = [rng.randint(10**9, 10**12) for _ in range(n)]
        vs = [rng.randint(1, 4) for _ in range(n)]
        W = int(sum(ws) * 0.3)
        med_tests.append(("val_dp_1_4", ws, vs, W, "val"))

    for idx, (tag, ws, vs, W, ref_kind) in enumerate(med_tests):
        expected = textbook_cap_dp(ws, vs, W) if ref_kind == "cap" else textbook_val_dp(ws, vs, W)
        got = solver.solve_case(ws, vs, W)
        assert got == expected, f"Medium test {idx} ({tag}) failed: got {got}, expected {expected}"
    print(f"  [PASS] {len(med_tests)} medium cases vs textbook DP")

    # 4. End-to-end CLI test using local ./input -> ./output fallback with closed stdin
    tmpdir = tempfile.mkdtemp(prefix="knapsack_e2e_")
    try:
        os.makedirs(os.path.join(tmpdir, "input"))
        cases = [
            ([10, 20, 30], [60, 100, 120], 50),
            ([], [], 100),
            ([5, 4, 6, 3], [10, 40, 30, 50], 10),
        ]
        expected_lines = [str(brute_force(ws, vs, W)) for ws, vs, W in cases]
        in_file = os.path.join(tmpdir, "input", "sample42.in")
        with open(in_file, "wb") as f:
            f.write(format_batch(cases))

        main_py = os.path.abspath(solver.__file__)
        proc = subprocess.run(
            [sys.executable, main_py],
            cwd=tmpdir,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
        )
        out_file = os.path.join(tmpdir, "output", "sample42.out")
        assert os.path.exists(out_file), "Output file was not created"
        with open(out_file, "r", encoding="ascii") as f:
            got_lines = f.read().strip().splitlines()
        assert got_lines == expected_lines, f"E2E mismatch: got {got_lines}, expected {expected_lines}"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    print("  [PASS] End-to-end file I/O test (./input/*.in -> ./output/*.out)")
    print("ALL CORRECTNESS TESTS PASSED!\n")


def generate_benchmark_shapes(seed=42):
    rng = random.Random(seed)
    shapes = []

    # 1. Edge cases
    edge = [
        ([], [], 0),
        ([], [], 10**18),
        ([1], [100], 0),
        ([10**12], [10**9], 10**12 - 1),
        ([10**12], [10**9], 10**12),
        ([1, 2, 3], [0, 0, 0], 10),
    ]
    for _ in range(44):
        n = rng.randint(0, 5)
        ws = [rng.randint(1, 10**12) for _ in range(n)]
        vs = [rng.randint(0, 10**9) for _ in range(n)]
        W = rng.choice([0, 1, 10**18, sum(ws) // 2 if ws else 0])
        edge.append((ws, vs, W))
    shapes.append(("1_edge_cases_50", edge))

    # 2. 1500 small cases
    small_1500 = []
    for _ in range(1500):
        n = rng.randint(1, 15)
        ws = [rng.randint(1, 100) for _ in range(n)]
        vs = [rng.randint(0, 1000) for _ in range(n)]
        W = rng.randint(0, sum(ws) + 20)
        small_1500.append((ws, vs, W))
    shapes.append(("2_small_1500", small_1500))

    # 3. 3 x 15,000 items all fitting
    all_fit_3x15k = []
    for _ in range(3):
        n = 15000
        ws = [rng.randint(1, 10**9) for _ in range(n)]
        vs = [rng.randint(1, 10**9) for _ in range(n)]
        W = sum(ws) + rng.randint(0, 10**9)
        all_fit_3x15k.append((ws, vs, W))
    shapes.append(("3_all_fit_3x15000", all_fit_3x15k))

    # 4. N=20,000 W=4000 with only 250 usable
    sparse_usable = []
    W = 4000
    ws = [rng.randint(1, W) for _ in range(250)] + [rng.randint(W + 1, 10**12) for _ in range(19750)]
    vs = [rng.randint(1, 10**6) for _ in range(20000)]
    perm = list(range(20000))
    rng.shuffle(perm)
    ws = [ws[i] for i in perm]
    vs = [vs[i] for i in perm]
    sparse_usable.append((ws, vs, W))
    shapes.append(("4_n20000_w4000_250usable", sparse_usable))

    # 4b. Same shape but strongly correlated usable items (hardest case for reduction)
    ws = [rng.randint(1, 400) for _ in range(250)] + [rng.randint(W + 1, 10**12) for _ in range(19750)]
    vs = [w + 500 + rng.randint(-10, 10) if w <= W else rng.randint(1, 10**6) for w in ws]
    rng.shuffle(perm)
    ws = [ws[i] for i in perm]
    vs = [vs[i] for i in perm]
    shapes.append(("4b_n20000_w4000_250corr", [(ws, vs, W)]))

    # 5. 40 mixed cases
    mixed_40 = []
    for _ in range(10):  # capacity DP N=40..80 W=200..500
        n = rng.randint(40, 80)
        W = rng.randint(200, 500)
        ws = [rng.randint(1, W // 2) for _ in range(n)]
        vs = [rng.randint(1, 10**5) for _ in range(n)]
        mixed_40.append((ws, vs, W))
    for _ in range(10):  # value DP values 0..10 huge weights
        n = rng.randint(40, 80)
        ws = [rng.randint(10**9, 10**12) for _ in range(n)]
        vs = [rng.randint(0, 10) for _ in range(n)]
        W = int(sum(ws) * rng.uniform(0.3, 0.6))
        mixed_40.append((ws, vs, W))
    for _ in range(10):  # MITM N=12..26
        n = rng.randint(12, 26)
        ws = [rng.randint(10**9, 10**12) for _ in range(n)]
        vs = [rng.randint(10**7, 10**9) for _ in range(n)]
        W = int(sum(ws) * rng.uniform(0.4, 0.6))
        mixed_40.append((ws, vs, W))
    for _ in range(10):  # all-fit N=50..300
        n = rng.randint(50, 300)
        ws = [rng.randint(1, 10**9) for _ in range(n)]
        vs = [rng.randint(1, 10**9) for _ in range(n)]
        W = sum(ws) + 100
        mixed_40.append((ws, vs, W))
    shapes.append(("5_mixed_40", mixed_40))

    # 6a. MITM N=26, 28, 30 uncorrelated
    mitm_uncorr = []
    for n in (26, 28, 30):
        ws = [rng.randint(10**10, 10**12) for _ in range(n)]
        vs = [rng.randint(10**7, 10**9) for _ in range(n)]
        W = int(sum(ws) * rng.uniform(0.4, 0.6))
        mitm_uncorr.append((ws, vs, W))
    shapes.append(("6a_mitm_26_28_30_uncorr", mitm_uncorr))

    # 6b. MITM N=26, 28, 30 hard strongly correlated (B&B killer!)
    mitm_hard = []
    for n in (26, 28, 30):
        ws = [rng.randint(10**10, 10**12) for _ in range(n)]
        vs = [w // 1000 + rng.randint(-1000, 1000) for w in ws]
        W = int(sum(ws) * rng.uniform(0.4, 0.6))
        mitm_hard.append((ws, vs, W))
    shapes.append(("6b_mitm_26_28_30_hardcorr", mitm_hard))

    # 7a. N=150 W=8000 value ~ weight + 800
    n = 150
    W = 8000
    ws = [rng.randint(50, 800) for _ in range(n)]
    vs = [w + 800 + rng.randint(-20, 20) for w in ws]
    shapes.append(("7a_n150_w8000_w_plus_800", [(ws, vs, W)]))

    # 7b. Adversarial subset-sum N=150 W=8000 value == weight (0 variable fixing!)
    ws = [rng.randint(50, 800) for _ in range(n)]
    vs = list(ws)
    shapes.append(("7b_n150_w8000_subsetsum", [(ws, vs, W)]))

    # 7c. Adversarial tightly correlated N=150 W=8000 (v = 10*w + 1..5)
    ws = [rng.randint(50, 800) for _ in range(n)]
    vs = [10 * w + rng.randint(1, 5) for w in ws]
    shapes.append(("7c_n150_w8000_tightcorr", [(ws, vs, W)]))

    # 7d. Hard strongly correlated N=150 W=8000 exact v = w + 800 (B&B killer)
    rng_hard = random.Random(123)
    ws = [rng_hard.randint(50, 800) for _ in range(n)]
    vs = [w + 800 for w in ws]
    shapes.append(("7d_n150_w8000_exact_w800", [(ws, vs, W)]))

    # 7e. Adversarial subset-sum N=150 W=7999 even weights (0 variable fixing)
    ws = [rng_hard.randint(25, 400) * 2 for _ in range(n)]
    vs = list(ws)
    shapes.append(("7e_n150_w7999_even_subset", [(ws, vs, 7999)]))

    # 8. N=20,000 W=60
    n = 20000
    W = 60
    ws = [rng.randint(1, 100) for _ in range(n)]
    vs = [rng.randint(1, 10**6) for _ in range(n)]
    shapes.append(("8_n20000_w60", [(ws, vs, W)]))

    # 9. 20 cases N=80..120 W=500..800 values up to 1e6
    cases_20 = []
    for _ in range(20):
        n = rng.randint(80, 120)
        W = rng.randint(500, 800)
        ws = [rng.randint(1, W // 2) for _ in range(n)]
        vs = [rng.randint(1, 10**6) for _ in range(n)]
        cases_20.append((ws, vs, W))
    shapes.append(("9_20cases_n80_120_w500_800", cases_20))

    # 10. 2 cases N=500 values 1..4 huge weights W=30% total
    val_1_4 = []
    for _ in range(2):
        n = 500
        ws = [rng.randint(10**9, 10**12) for _ in range(n)]
        vs = [rng.randint(1, 4) for _ in range(n)]
        W = int(sum(ws) * 0.3)
        val_1_4.append((ws, vs, W))
    shapes.append(("10_2cases_n500_v1_4", val_1_4))

    return shapes


def run_benchmarks():
    shapes = generate_benchmark_shapes()
    print(f"{'Shape':<30} {'Cases':>6} {'Items':>7} {'CPU Time (ms)':>15}")
    print("-" * 63)
    total_ms = 0.0
    for name, cases in shapes:
        raw = format_batch(cases)
        total_items = sum(len(ws) for ws, _, _ in cases)
        # Warmup once, then median of 3 runs using CPU time (process_time)
        solver.solve_bytes(raw)
        ts = []
        for _ in range(3):
            t0 = time.process_time()
            out = solver.solve_bytes(raw)
            ts.append((time.process_time() - t0) * 1000.0)
        dt_ms = sorted(ts)[1]
        total_ms += dt_ms
        assert len(out.splitlines()) == len(cases)
        print(f"{name:<30} {len(cases):>6} {total_items:>7} {dt_ms:>12.2f} ms")
    print("-" * 63)
    print(f"{'TOTAL (all shapes)':<30} {'':>6} {'':>7} {total_ms:>12.2f} ms")


if __name__ == "__main__":
    if "--bench" in sys.argv:
        run_benchmarks()
    else:
        run_correctness_tests()
        run_benchmarks()
