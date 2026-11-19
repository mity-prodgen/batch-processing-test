"""Independent check of data/compute.jsonl: parse each question's text and solve it a
different way from compute_dataset.py (digit DP, inclusion-exclusion, Julian day numbers,
binomials, ...). No API calls.

    python experiments/thinking/checks/check_compute_keys.py [path/to/compute.jsonl]
"""
import json, math, re, sys
from functools import lru_cache
from pathlib import Path
DEFAULT = Path(__file__).resolve().parents[1] / "data" / "compute.jsonl"
items = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else DEFAULT)]
ints = lambda q: [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", q)]
MONTHS = "January February March April May June July August September October November December".split()

def jdn(y, m, d):  # Julian day number (Fliegel & Van Flandern), no datetime
    a = (14 - m) // 12; y2 = y + 4800 - a; m2 = m + 12 * a - 3
    return d + (153 * m2 + 2) // 5 + 365 * y2 + y2 // 4 - y2 // 100 + y2 // 400 - 32045

def digsum(i):
    s = 0
    while i: s += i % 10; i //= 10
    return s

def solve(it):
    q, f = it["question"], it["family"]
    n = ints(q)
    if f == "digit_sum_count":
        N, S = n[1], n[2]
        @lru_cache(None)
        def count(prefix_len, digits, rem, tight):     # digit DP over str(N)
            if prefix_len == len(digits): return 1 if rem == 0 else 0
            lim = int(digits[prefix_len]) if tight else 9
            return sum(count(prefix_len + 1, digits, rem - d, tight and d == lim)
                       for d in range(0, lim + 1) if rem - d >= 0)
        return count(0, str(N), S, True)                 # 0 has digit sum 0, never counted
    if f == "divisible_count":
        N, a, b, c = n[1], n[2], n[3], n[4]
        L = lambda *xs: math.lcm(*xs)
        cnt = lambda d: N // d
        return (cnt(a) + cnt(b) - cnt(L(a, b))) - (cnt(L(a, c)) + cnt(L(b, c)) - cnt(L(a, b, c)))
    if f == "running_total":
        x = int(re.match(r"Start with (\d+)", q).group(1))
        for step in re.search(r"in order: (.*)\. What", q).group(1).split(", then "):
            k = int(step.split()[-1]) if step[-1].isdigit() else None
            if step.startswith("add"): x += k
            elif step.startswith("subtract"): x -= k
            elif step.startswith("multiply"): x *= k
            elif step.startswith("divide"):
                assert x % k == 0; x //= k
            elif step == "square it": x = x * x
            else: raise ValueError(step)
        return x
    if f == "days_between":
        ds = re.findall(r"(" + "|".join(MONTHS) + r") (\d+), (\d{4})", q)[:2]
        (m1, d1, y1), (m2, d2, y2) = ds
        return jdn(int(y2), MONTHS.index(m2) + 1, int(d2)) - jdn(int(y1), MONTHS.index(m1) + 1, int(d1))
    if f == "last_digits":
        a, k = n[0], n[1]          # n[2], n[3] are the 042 / 42 in the example
        r = 1
        for _ in range(k): r = r * a % 1000
        return r
    if f == "collatz_steps":
        x, s = n[0], 0
        while x > 1:
            x = 3 * x + 1 if x & 1 else x >> 1; s += 1
        return s
    if f == "grid_paths":
        w, h, bx, by = n[2], n[3], n[6], n[7]   # n[4], n[5] are the 1s in x + 1 / y + 1
        return math.comb(w + h, w) - math.comb(bx + by, bx) * math.comb(w - bx + h - by, w - bx)
    if f == "coin_ways":
        coins = [int(x) for x in re.findall(r"\d+", q.split("cents")[0])]
        amount = int(re.search(r"exactly (\d+) cents", q).group(1))
        @lru_cache(None)
        def ways(i, rem):                                # largest coin first, recursive
            if rem == 0: return 1
            if i < 0: return 0
            return sum(ways(i - 1, rem - j * coins[i]) for j in range(rem // coins[i] + 1))
        return ways(len(coins) - 1, amount)
    if f == "power_digit_sum":
        a, k = n[0], n[1]
        return digsum(a ** k)
    if f == "recurrence_term":
        a1, a2 = int(re.search(r"a\(1\) = (\d+)", q).group(1)), int(re.search(r"a\(2\) = (\d+)", q).group(1))
        target = int(re.search(r"What is a\((\d+)\)", q).group(1))
        rule = re.search(r"a\(n\) = (.*?)\. What", q).group(1)
        p = 2 if rule.startswith("2 × ") else 1
        m = re.search(r"([+−]) (\d*)n$", rule)
        r = int(m.group(2) or 1) * (1 if m.group(1) == "+" else -1)
        a = {1: a1, 2: a2}
        for i in range(3, target + 1): a[i] = p * a[i - 1] + a[i - 2] + r * i
        return a[target]

bad = [(it["id"], it["family"], it["answer"], solve(it)) for it in items if solve(it) != it["answer"]]
print(f"{len(items)} items, {len(bad)} mismatches"); [print(" ", b) for b in bad]
