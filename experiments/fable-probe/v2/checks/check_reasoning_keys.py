"""Recompute every v2 reasoning key by a second, independent method.

    python experiments/fable-probe/v2/checks/check_reasoning_keys.py

The generator (reasoning2.py) mostly simulates or uses dynamic programming; this file uses
closed forms, inclusion-exclusion, brute-force enumeration or a different algorithm, working only
from each item's recorded parameters. It also checks that a corrupted key is caught.
Exit code 1 on any mismatch.
"""
import itertools
import math
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import reasoning2  # noqa: E402


def dice_ways(p):
    k, s = p["k"], p["s"]
    if k <= 6:  # brute force
        return sum(1 for faces in itertools.product(range(1, 7), repeat=k) if sum(faces) == s)
    # inclusion-exclusion: sum_j (-1)^j C(k, j) C(s - 6j - 1, k - 1)
    return sum((-1) ** j * math.comb(k, j) * math.comb(s - 6 * j - 1, k - 1)
               for j in range(k + 1) if s - 6 * j - 1 >= k - 1)


def josephus(p):
    n, k = p["n"], p["k"]
    j = 0                       # recurrence J(1)=0, J(m)=(J(m-1)+k) mod m, 0-based
    for m in range(2, n + 1):
        j = (j + k) % m
    return j + 1


def grid_two_blocks(p):
    w, h = p["w"], p["h"]
    (ax, ay), (bx, by) = p["blocks"]
    paths = lambda x0, y0, x1, y1: (math.comb((x1 - x0) + (y1 - y0), x1 - x0)
                                    if x1 >= x0 and y1 >= y0 else 0)
    total = paths(0, 0, w, h)
    via_a = paths(0, 0, ax, ay) * paths(ax, ay, w, h)
    via_b = paths(0, 0, bx, by) * paths(bx, by, w, h)
    both = (paths(0, 0, ax, ay) * paths(ax, ay, bx, by) * paths(bx, by, w, h)
            + paths(0, 0, bx, by) * paths(bx, by, ax, ay) * paths(ax, ay, w, h))
    return total - via_a - via_b + both


def coprime_count(p):
    n, m = p["n"], p["m"]
    primes = [q for q in range(2, m + 1) if m % q == 0 and all(q % r for r in range(2, q))]
    total = 0
    for r in range(len(primes) + 1):
        for combo in itertools.combinations(primes, r):
            total += (-1) ** r * (n // math.prod(combo))
    return total


def friday_13(p):
    def zeller(y, m, d):        # 0 = Saturday, 6 = Friday
        if m < 3:
            m, y = m + 12, y - 1
        k, j = y % 100, y // 100
        return (d + 13 * (m + 1) // 5 + k + k // 4 + j // 4 + 5 * j) % 7
    return sum(zeller(y, m, 13) == 6 for y in range(p["y0"], p["y1"] + 1) for m in range(1, 13))


def base_digit_sum(p):
    def digits(n, b):
        return [] if n == 0 else digits(n // b, b) + [n % b]
    return sum(digits(p["n"], p["b"]))


def divisor_sum(p):
    n, total, q = p["n"], 1, 2      # sigma via factorisation
    while q * q <= n:
        if n % q == 0:
            e = 0
            while n % q == 0:
                n //= q
                e += 1
            total *= (q ** (e + 1) - 1) // (q - 1)
        q += 1
    if n > 1:
        total *= n + 1
    return total


def distinct_parts(p):
    @lru_cache(None)
    def count(n, max_part):     # partitions of n into distinct parts all <= max_part
        if n == 0:
            return 1
        return sum(count(n - part, part - 1) for part in range(min(n, max_part), 0, -1))
    return count(p["n"], p["n"])


def stairs(p):
    n = p["n"]
    count = 0

    def walk(left, last3):      # brute-force enumeration of every sequence
        nonlocal count
        if left == 0:
            count += 1
            return
        for step in (1, 2, 3):
            if step <= left and not (step == 3 and last3):
                walk(left - step, step == 3)
    walk(n, False)
    return count


def power_tower(p):
    # gcd(a, 10) = 1 and the Carmichael function of 1000 is 100, so a^e = a^(e mod 100) mod 1000
    a, e = p["a"], p["b"] ** p["c"]
    assert math.gcd(a, 10) == 1
    return pow(a, e % 100 + 100, 1000)


CHECKERS = {name: globals()[name] for name in reasoning2.FAMILIES}


def check(items) -> list[str]:
    return [f"{it['id']}: key {it['key']} vs check {CHECKERS[it['family']](it['params'])}"
            for it in items if CHECKERS[it["family"]](it["params"]) != it["key"]]


if __name__ == "__main__":
    items = reasoning2.items()
    bad = check(items)
    print(f"{len(items)} reasoning keys checked by a second method: "
          + ("all match" if not bad else f"{len(bad)} MISMATCH"))
    for line in bad:
        print("  " + line)
    corrupted = [dict(items[0], key=items[0]["key"] + 1)]
    caught = bool(check(corrupted))
    print("corrupted key caught:", "yes" if caught else "NO")
    ids = [it["id"] for it in items]
    print(f"{len(set(ids))} unique ids; {len({it['user'] for it in items})} unique questions")
    sys.exit(0 if not bad and caught and len(set(ids)) == len(ids) == 30 else 1)
