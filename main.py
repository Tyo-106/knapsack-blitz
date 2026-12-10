from bisect import bisect_left, bisect_right
from heapq import nlargest
from itertools import accumulate, repeat
from math import gcd
from operator import add, and_, sub
import os


def _solve_v1234(items, W):
    g1 = []
    g2 = []
    g3 = []
    g4 = []
    for w, v in items:
        if v == 1:
            g1.append(w)
        elif v == 2:
            g2.append(w)
        elif v == 3:
            g3.append(w)
        else:
            g4.append(w)
    g1.sort()
    g2.sort()
    g3.sort()
    g4.sort()

    def split_convex(state):
        if state is None:
            return None, None
        base, diffs = state
        n = len(diffs)
        even_diffs = [diffs[i] + diffs[i + 1] for i in range(0, n - 1, 2)]
        even_state = (base, even_diffs)
        if n == 0:
            return even_state, None
        odd_diffs = [diffs[i] + diffs[i + 1] for i in range(1, n - 1, 2)]
        odd_state = (base + diffs[0], odd_diffs)
        return even_state, odd_state

    def merge_convex(state, g):
        if state is None:
            return None
        if not g:
            return state
        base, diffs = state
        merged = diffs + g
        merged.sort()
        return (base, merged)

    r0_2, r1_2 = split_convex((0, g1))
    a12_0 = merge_convex(r0_2, g2)
    a12_1 = merge_convex(r1_2, g2)

    r0_4, r2_4 = split_convex(a12_0)
    r1_4, r3_4 = split_convex(a12_1)

    res = (
        merge_convex(r0_4, g4),
        merge_convex(r1_4, g4),
        merge_convex(r2_4, g4),
        merge_convex(r3_4, g4),
    )

    max_v124 = len(g1) + 2 * len(g2) + 4 * len(g4)
    inf = W + 1
    dp = [inf] * (max_v124 + 1)
    top_v = 0
    for mod, state in enumerate(res):
        if state is None:
            continue
        acc, diffs = state
        if acc <= W:
            idx = mod
            dp[idx] = acc
            if idx > top_v:
                top_v = idx
            for d in diffs:
                acc += d
                if acc > W:
                    break
                idx += 4
                dp[idx] = acc
            if idx > top_v:
                top_v = idx

    best_w = inf
    for i in range(top_v, -1, -1):
        wi = dp[i]
        if wi > best_w:
            dp[i] = best_w
        else:
            best_w = wi

    ptr = top_v
    ans = ptr
    w3 = 0
    v3 = 0
    for w in g3:
        w3 += w
        if w3 > W:
            break
        v3 += 3
        rem = W - w3
        while dp[ptr] > rem:
            ptr -= 1
        cand = v3 + ptr
        if cand > ans:
            ans = cand
    return ans


def _solve_mitm(items, W, sum_v):
    n = len(items)
    if n == 0:
        return 0
    if n == 1:
        return items[0][1]

    shift = sum_v.bit_length() + 1
    mask = (1 << shift) - 1
    w_limit = (W << shift) | mask

    items.sort(reverse=True)
    left_items = items[0::2]
    right_items = items[1::2]

    def gen_sorted(sub_items):
        st = [0]
        br = bisect_right
        for w, v in sub_items:
            d = (w << shift) | v
            lim = ((W - w) << shift) | mask
            if st[-1] <= lim:
                st.extend([x + d for x in st])
            else:
                idx = br(st, lim)
                if idx == 0:
                    continue
                st.extend([x + d for x in st[:idx]])
            st.sort()
        return st

    left = gen_sorted(left_items)
    right = gen_sorted(right_items)

    lv = list(accumulate(map(and_, left, repeat(mask)), max))
    left.append(w_limit + 1)

    ans = lv[-1]
    li = 0
    cur = left[0]
    for rx in reversed(right):
        lim = w_limit - rx
        while cur <= lim:
            li += 1
            cur = left[li]
        cand = lv[li - 1] + (rx & mask)
        if cand > ans:
            ans = cand
    return ans


def _solve_cap_dp(items, W):
    if not items or W <= 0:
        return 0
    g = gcd(*(w for w, _ in items))
    if g > 1:
        W //= g
        items = [(w // g, v) for w, v in items]
    else:
        items = list(items)

    items.sort()
    n = len(items)
    rem_after = [0] * n
    s = 0
    for i in range(n - 1, -1, -1):
        rem_after[i] = s
        s += items[i][0]

    cap = W if s >= W else s
    dp = [0]
    cur_w = 0
    for i in range(n):
        w, v = items[i]
        new_hi = cur_w + w
        if new_hi > cap:
            new_hi = cap
        if new_hi > cur_w:
            dp.extend([dp[-1]] * (new_hi - cur_w))
            cur_w = new_hi
        lo = cap - rem_after[i]
        if w > lo:
            lo = w
        if lo <= cur_w:
            dp[lo : cur_w + 1] = [
                a if a > (nb := b + v) else nb
                for a, b in zip(dp[lo : cur_w + 1], dp[lo - w : cur_w + 1 - w])
            ]
    return dp[-1]


def _solve_val_dp(items, W, sum_v):
    items.sort(key=lambda x: x[1])
    inf = W + 1
    dp = [0]
    cur_v = 0
    for w, v in items:
        new_v = cur_v + v
        dp.extend([inf] * v)
        dp[v : new_v + 1] = [
            a if a < (nw := b + w) else nw
            for a, b in zip(dp[v : new_v + 1], dp[: cur_v + 1])
        ]
        cur_v = new_v
        while cur_v > 0 and dp[cur_v] > W:
            cur_v -= 1
        if len(dp) > cur_v + 1:
            del dp[cur_v + 1 :]
    return cur_v


def _solve_expanding_core(items, W, lb, max_states=2500):
    # items must be sorted exact non-increasing by v/w: list of (w, v)
    n = len(items)
    w_bar = 0
    v_bar = 0
    b = 0
    while b < n and w_bar + items[b][0] <= W:
        w_bar += items[b][0]
        v_bar += items[b][1]
        b += 1
    if b == n:
        return True, v_bar if v_bar > lb else lb

    sum_v = 0
    for _, v in items:
        sum_v += v
    shift = sum_v.bit_length() + 1
    mask = (1 << shift) - 1
    w_limit = (W << shift) | mask

    best = v_bar if v_bar > lb else lb
    states = [(w_bar << shift) | v_bar]
    a = b
    t = b - 1
    br = bisect_right

    def prune(st, a_idx, t_idx, cur_best):
        if not st:
            return [], cur_best
        split = br(st, w_limit)
        out = []
        append = out.append
        max_v = -1

        if split > 0:
            # Quickly tighten cur_best from top feasible states
            start_chk = split - 8 if split > 8 else 0
            for i in range(start_chk, split):
                xv = st[i] & mask
                if xv > cur_best:
                    cur_best = xv
            if t_idx + 1 < n:
                wt1, vt1 = items[t_idx + 1]
                for i in range(split):
                    x = st[i]
                    xv = x & mask
                    if xv <= max_v:
                        continue
                    max_v = xv
                    if xv > cur_best:
                        cur_best = xv
                    if xv + ((W - (x >> shift)) * vt1) // wt1 > cur_best:
                        append(x)
            else:
                for i in range(split):
                    xv = st[i] & mask
                    if xv > cur_best:
                        cur_best = xv
                    if xv > max_v:
                        max_v = xv

        if a_idx > 0 and split < len(st):
            wa1, va1 = items[a_idx - 1]
            for i in range(split, len(st)):
                x = st[i]
                xv = x & mask
                if xv <= max_v:
                    continue
                max_v = xv
                if xv + ((W - (x >> shift)) * va1) // wa1 > cur_best:
                    append(x)

        return out, cur_best

    states, best = prune(states, a, t, best)
    while states and (t + 1 < n or a > 0):
        if t + 1 < n:
            t += 1
            wt, vt = items[t]
            d = (wt << shift) | vt
            states.extend(list(map(add, states, repeat(d))))
            states.sort()
            states, best = prune(states, a, t, best)
            if not states:
                break
        if a > 0:
            a -= 1
            wa, va = items[a]
            d = (wa << shift) | va
            states.extend(list(map(sub, states, repeat(d))))
            states.sort()
            states, best = prune(states, a, t, best)
            if not states:
                break
        if len(states) > max_states:
            return False, best
    return True, best


def _bnb_small_rec(ws, vs, W, best, budget=600):
    n = len(ws)
    nodes = 0
    aborted = False

    def dfs(idx, rem_w, cur_v):
        nonlocal best, nodes, aborted
        nodes += 1
        if nodes > budget:
            aborted = True
            return
        rw = rem_w
        cv = cur_v
        i = idx
        while i < n and ws[i] <= rw:
            rw -= ws[i]
            cv += vs[i]
            i += 1
        if cv > best:
            best = cv
        if i == n or rw == 0:
            return
        if cv + (rw * vs[i]) // ws[i] <= best:
            return
        w0 = ws[idx]
        if w0 <= rem_w:
            dfs(idx + 1, rem_w - w0, cur_v + vs[idx])
            if aborted:
                return
        dfs(idx + 1, rem_w, cur_v)

    dfs(0, W, 0)
    return (not aborted), best


def _bnb_bounded(ws, vs, W, best, budget=600):
    n = len(ws)
    if n <= 18:
        return _bnb_small_rec(ws, vs, W, best, budget)
    pw = [0] * (n + 1)
    pv = [0] * (n + 1)
    sw = 0
    sv = 0
    for i in range(n):
        sw += ws[i]
        sv += vs[i]
        pw[i + 1] = sw
        pv[i + 1] = sv

    stack = [(0, W, 0)]
    nodes = 0
    br = bisect_right
    while stack:
        nodes += 1
        if nodes > budget:
            return False, best
        idx, rem_w, cur_v = stack.pop()
        if idx == n:
            if cur_v > best:
                best = cur_v
            continue
        k = br(pw, pw[idx] + rem_w, idx) - 1
        val2 = cur_v + (pv[k] - pv[idx])
        if val2 > best:
            best = val2
        if k == n:
            continue
        rem2 = rem_w - (pw[k] - pw[idx])
        if rem2 == 0:
            continue
        if val2 + (rem2 * vs[k]) // ws[k] <= best:
            continue
        stack.append((idx + 1, rem_w, cur_v))
        if ws[idx] <= rem_w:
            stack.append((idx + 1, rem_w - ws[idx], cur_v + vs[idx]))
    return True, best


def _solve_constant_ratio_bitset(items, W):
    w0, v0 = items[0]
    g = gcd(*(w for w, _ in items))
    W_s = W // g
    bits = 1
    full_mask = (1 << (W_s + 1)) - 1
    if g > 1:
        for w, _ in items:
            bits |= (bits << (w // g)) & full_mask
            if (bits >> W_s) & 1:
                return ((W_s * g) * v0) // w0
    else:
        for w, _ in items:
            bits |= (bits << w) & full_mask
            if (bits >> W_s) & 1:
                return (W_s * v0) // w0
    best_w = (bits.bit_length() - 1) * g
    return (best_w * v0) // w0


def _card_bound_and_fix(rem_items, W_rem, lb_rem):
    # 1-swap LB improvement + exact 2-multiplier (capacity + cardinality) Lagrangian bound & fixing
    # rem_items is list of (w, v) sorted exact non-increasing by v/w
    n = len(rem_items)
    w_bar = 0
    v_bar = 0
    b = 0
    while b < n and w_bar + rem_items[b][0] <= W_rem:
        w_bar += rem_items[b][0]
        v_bar += rem_items[b][1]
        b += 1
    if v_bar > lb_rem:
        lb_rem = v_bar
    if b == n:
        return True, lb_rem, 0, 0, []

    c = W_rem - w_bar
    if c > 0 and b > 0:
        in_by_w = sorted(rem_items[:b])
        suf_min_v = [0] * b
        mv = 10**30
        for i in range(b - 1, -1, -1):
            vi = in_by_w[i][1]
            if vi < mv:
                mv = vi
            suf_min_v[i] = mv
        in_ws = [x[0] for x in in_by_w]
        bl = bisect_left
        for j in range(b, n):
            wj, vj = rem_items[j]
            need = wj - c
            if need <= 0:
                cand = v_bar + vj
                if cand > lb_rem:
                    lb_rem = cand
            else:
                idx = bl(in_ws, need)
                if idx < b:
                    cand = v_bar + vj - suf_min_v[idx]
                    if cand > lb_rem:
                        lb_rem = cand

    by_w = sorted(rem_items)
    K = 0
    acc = 0
    for w, _ in by_w:
        if acc + w <= W_rem:
            acc += w
            K += 1
        else:
            break
    if K == 0:
        return True, lb_rem, 0, 0, []

    w_lo, v_lo = by_w[n >> 2]
    w_hi, v_hi = by_w[(3 * n) >> 2]
    if w_hi == w_lo:
        w_lo, v_lo = by_w[0]
        w_hi, v_hi = by_w[-1]
    Q = w_hi - w_lo
    P = v_hi - v_lo
    if Q <= 0 or P < 0:
        return False, lb_rem, 0, 0, rem_items

    ds = [Q * v - P * w for w, v in rem_items]
    ds_sorted = sorted(ds, reverse=True)
    M = ds_sorted[K - 1]
    if M < 0:
        M = 0
    pos_sum = 0
    for d in ds_sorted:
        r = d - M
        if r > 0:
            pos_sum += r
        else:
            break
    U = P * W_rem + M * K + pos_sum
    if U // Q <= lb_rem:
        return True, lb_rem, 0, 0, []

    # Variable fixing with 2-multiplier bound
    fw = 0
    fv = 0
    new_rem = []
    for (w, v), d in zip(rem_items, ds):
        r = d - M
        if r > 0:
            if (U - r) // Q <= lb_rem:
                fw += w
                fv += v
            else:
                new_rem.append((w, v))
        elif r < 0:
            if (U + r) // Q > lb_rem:
                new_rem.append((w, v))
        else:
            new_rem.append((w, v))

    return False, lb_rem, fw, fv, new_rem


def _reduce_and_solve(items, W, sum_w, sum_v, rated=None):
    n = len(items)
    if n == 0 or W == 0:
        return 0
    if n == 1:
        return items[0][1]
    if sum_w <= W:
        return sum_v

    # O(n log n) exact convex merge when all values <= 4
    if sum_v <= 4 * n:
        max_v = 0
        for _, v in items:
            if v > max_v:
                max_v = v
        if max_v <= 4:
            return _solve_v1234(items, W)

    # Sort by value/weight descending without Python lambda, fix float64 ties exactly
    if rated is None:
        rated = [(v / w, w, v) for w, v in items]
    rated.sort(reverse=True)
    for i in range(n - 1):
        if rated[i][0] == rated[i + 1][0] and rated[i][2] * rated[i + 1][1] < rated[i + 1][2] * rated[i][1]:
            j = i + 1
            cur = rated[j]
            cr, cw, cv = cur
            while j > 0 and rated[j - 1][0] == cr and rated[j - 1][2] * cw < cv * rated[j - 1][1]:
                rated[j] = rated[j - 1]
                j -= 1
            rated[j] = cur

    # Fast bitset DP if all items have identical v/w ratio (e.g., subset sum v == w)
    if rated[0][2] * rated[-1][1] == rated[-1][2] * rated[0][1]:
        if W <= 200_000:
            return _solve_constant_ratio_bitset([(w, v) for _, w, v in rated], W)

    # Find break item b
    w_bar = 0
    v_bar = 0
    b = 0
    while b < n and w_bar + rated[b][1] <= W:
        w_bar += rated[b][1]
        v_bar += rated[b][2]
        b += 1

    if b == n:
        return v_bar

    c = W - w_bar
    _, wb, vb = rated[b]
    ub = v_bar + (c * vb) // wb

    # Greedy lower bound 1
    lb = v_bar
    rem = c
    for j in range(b + 1, n):
        _, wj, vj = rated[j]
        if wj <= rem:
            rem -= wj
            lb += vj
            if rem == 0:
                break

    if lb == ub:
        return lb

    # Greedy lower bound 2: force item b in
    if b > 0 and wb <= W:
        rem2 = c - wb
        v2 = v_bar + vb
        k = b - 1
        while rem2 < 0 and k >= 0:
            rem2 += rated[k][1]
            v2 -= rated[k][2]
            k -= 1
        if rem2 >= 0:
            for j in range(b + 1, n):
                _, wj, vj = rated[j]
                if wj <= rem2:
                    rem2 -= wj
                    v2 += vj
                    if rem2 == 0:
                        break
            if v2 > lb:
                lb = v2
                if lb == ub:
                    return lb

    # Lagrangian variable fixing
    fixed_w = 0
    fixed_v = 0
    rem_items = []
    rem_sw = 0
    rem_sv = 0

    for i in range(b):
        _, wi, vi = rated[i]
        if v_bar - vi + ((c + wi) * vb) // wb <= lb:
            fixed_w += wi
            fixed_v += vi
        else:
            rem_items.append((wi, vi))
            rem_sw += wi
            rem_sv += vi

    rem_items.append((wb, vb))
    rem_sw += wb
    rem_sv += vb

    for j in range(b + 1, n):
        _, wj, vj = rated[j]
        if v_bar + vj + ((c - wj) * vb) // wb > lb:
            rem_items.append((wj, vj))
            rem_sw += wj
            rem_sv += vj

    W_rem = W - fixed_w
    if W_rem < 0:
        return lb

    if fixed_w > 0:
        filtered = []
        rem_sw = 0
        rem_sv = 0
        for wi, vi in rem_items:
            if wi <= W_rem:
                filtered.append((wi, vi))
                rem_sw += wi
                rem_sv += vi
        rem_items = filtered

    nr = len(rem_items)
    if nr == 0 or W_rem == 0:
        return lb if lb > fixed_v else fixed_v
    if rem_sw <= W_rem:
        cand = fixed_v + rem_sv
        return cand if cand > lb else lb
    if nr == 1:
        cand = fixed_v + rem_items[0][1]
        return cand if cand > lb else lb
    if nr == 2:
        a_v = rem_items[0][1]
        b_v = rem_items[1][1]
        cand = fixed_v + (a_v if a_v > b_v else b_v)
        return cand if cand > lb else lb

    lb_rem = lb - fixed_v
    if lb_rem < 0:
        lb_rem = 0

    # For larger remaining instances: GCD weight scaling + 1-swap + cardinality Lagrangian bound
    if nr > 16:
        g = gcd(*(w for w, _ in rem_items))
        if g > 1:
            W_rem //= g
            rem_items = [(w // g, v) for w, v in rem_items]
            rem_sw //= g
        done_c, lb_rem, fw2, fv2, new_rem = _card_bound_and_fix(rem_items, W_rem, lb_rem)
        if fixed_v + lb_rem > lb:
            lb = fixed_v + lb_rem
        if done_c:
            return lb
        if fw2 > 0 or len(new_rem) < nr:
            fixed_w += fw2
            fixed_v += fv2
            W_rem -= fw2
            if W_rem < 0:
                return lb
            rem_items = [(w, v) for w, v in new_rem if w <= W_rem] if fw2 > 0 else new_rem
            nr = len(rem_items)
            rem_sw = 0
            rem_sv = 0
            for w, v in rem_items:
                rem_sw += w
                rem_sv += v
            if nr == 0 or W_rem == 0:
                return lb if lb > fixed_v else fixed_v
            if rem_sw <= W_rem:
                cand = fixed_v + rem_sv
                return cand if cand > lb else lb
            if nr == 1:
                cand = fixed_v + rem_items[0][1]
                return cand if cand > lb else lb
            lb_rem = lb - fixed_v
            if lb_rem < 0:
                lb_rem = 0

    # Budgeted Branch-and-Bound
    ws_r = [x[0] for x in rem_items]
    vs_r = [x[1] for x in rem_items]
    solved, best_rem = _bnb_bounded(ws_r, vs_r, W_rem, lb_rem, budget=600)
    if solved:
        cand = fixed_v + best_rem
        return cand if cand > lb else lb

    if best_rem > lb_rem:
        lb_rem = best_rem
    if fixed_v + lb_rem > lb:
        lb = fixed_v + lb_rem

    # Expanding Core DP on large hard DP instances
    if nr > 30 or (nr * W_rem <= 2_000_000 and nr > 20):
        solved_ec, best_ec = _solve_expanding_core(rem_items, W_rem, lb_rem, max_states=2500)
        if solved_ec:
            cand = fixed_v + best_ec
            return cand if cand > lb else lb
        if fixed_v + best_ec > lb:
            lb = fixed_v + best_ec

    # Dispatch to exact fallback solver with cheapest cost
    mitm_cost = 1 << ((nr + 1) >> 1) if nr <= 32 else 10**18
    cap_cost = nr * W_rem
    val_cost = nr * rem_sv

    if nr <= 30 and mitm_cost * 4 <= cap_cost and mitm_cost * 4 <= val_cost:
        ans_rem = _solve_mitm(rem_items, W_rem, rem_sv)
    elif val_cost < cap_cost:
        ans_rem = _solve_val_dp(rem_items, W_rem, rem_sv)
    else:
        ans_rem = _solve_cap_dp(rem_items, W_rem)

    cand = fixed_v + ans_rem
    return cand if cand > lb else lb


def solve_case(ws, vs, W):
    n = len(ws)
    if n == 0 or W == 0:
        return 0
    if sum(ws) <= W:
        return sum(vs)

    # Direct bucket pruning when n > W and W is small (e.g. N=20000, W=60)
    if n > W and W <= 2000:
        buckets = [[] for _ in range(W + 1)]
        for w, v in zip(ws, vs):
            if w <= W and v:
                buckets[w].append(v)
        pruned = []
        sum_w = 0
        sum_v = 0
        for w in range(1, W + 1):
            vals = buckets[w]
            if not vals:
                continue
            cap = W // w
            if len(vals) > cap:
                vals = nlargest(cap, vals)
            for v in vals:
                pruned.append((w, v))
                sum_w += w
                sum_v += v
        if not pruned:
            return 0
        if sum_w <= W:
            return sum_v
        return _reduce_and_solve(pruned, W, sum_w, sum_v)

    items = [(w, v) for w, v in zip(ws, vs) if w <= W and v]
    m = len(items)
    if m == 0:
        return 0
    if m == 1:
        return items[0][1]

    if m > W:
        buckets = {}
        for w, v in items:
            b = buckets.get(w)
            if b is None:
                buckets[w] = [v]
            else:
                b.append(v)
        pruned = []
        sum_w = 0
        sum_v = 0
        for w, vals in buckets.items():
            cap = W // w
            if len(vals) > cap:
                vals = nlargest(cap, vals)
            for v in vals:
                pruned.append((w, v))
                sum_w += w
                sum_v += v
        if sum_w <= W:
            return sum_v
        return _reduce_and_solve(pruned, W, sum_w, sum_v)

    sum_w = 0
    sum_v = 0
    for w, v in items:
        sum_w += w
        sum_v += v
    if sum_w <= W:
        return sum_v
    if m == 2:
        a = items[0][1]
        b = items[1][1]
        return a if a > b else b

    return _reduce_and_solve(items, W, sum_w, sum_v)


def solve_bytes(raw: bytes) -> bytes:
    data = list(map(int, raw.split()))
    if not data:
        return b""
    t = data[0]
    pos = 1
    out = [None] * t
    for ci in range(t):
        n = data[pos]
        w = data[pos + 1]
        pos += 2
        end = pos + (n << 1)
        if n == 0 or w == 0:
            out[ci] = "0"
        elif n == 1:
            out[ci] = str(data[pos + 1] if data[pos] <= w else 0)
        elif n == 2:
            w0 = data[pos]
            v0 = data[pos + 1]
            w1 = data[pos + 2]
            v1 = data[pos + 3]
            if w0 + w1 <= w:
                out[ci] = str(v0 + v1)
            else:
                a = v0 if w0 <= w else 0
                b = v1 if w1 <= w else 0
                out[ci] = str(a if a > b else b)
        else:
            ws = data[pos:end:2]
            vs = data[pos + 1 : end : 2]
            out[ci] = str(solve_case(ws, vs, w))
        pos = end
    return ("\n".join(out) + "\n").encode("ascii")


def main():
    in_dir = "/input"
    out_dir = "/output"
    try:
        entries = list(os.scandir(in_dir))
    except FileNotFoundError:
        in_dir = "input"
        out_dir = "output"
        entries = list(os.scandir(in_dir))
        os.makedirs(out_dir, exist_ok=True)

    for entry in entries:
        if entry.name.endswith(".in"):
            with open(entry.path, "rb") as f:
                raw = f.read()
            res = solve_bytes(raw)
            out_path = os.path.join(out_dir, entry.name[:-3] + ".out")
            with open(out_path, "wb") as f:
                f.write(res)
            break


if __name__ == "__main__":
    main()
