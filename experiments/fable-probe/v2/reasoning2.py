"""v2 reasoning problems: 10 families x 3, integer answers computed in code (seed 52).

    python experiments/fable-probe/v2/reasoning2.py          # print every item with its key

Each family needs careful multi-step counting or arithmetic, where a model that thinks more
should be right more often. checks/check_reasoning_keys.py recomputes every key a second way.

    dice_ways        outcomes of k dice with a given total
    josephus         survivor of a counting-out circle
    grid_two_blocks  lattice paths avoiding two blocked points
    coprime_count    integers up to N sharing no factor with M
    friday_13        months with a Friday the 13th over a span of years
    base_digit_sum   digit sum of N written in base b
    divisor_sum      sum of all divisors of N
    distinct_parts   partitions of n into distinct parts
    stairs           step sequences with 1/2/3 steps, no two 3-steps in a row
    power_tower      last three digits of a^(b^c)
"""
import datetime as dt
import math
import random
from functools import lru_cache

SEED = 52
PER_FAMILY = 3
SYSTEM = None  # no system prompt: the question stands on its own
ANSWER_LINE = ("\n\nWork it out, then give the final answer on its own last line as "
               "ANSWER: <integer>")


def dice_ways(rng):
    k = rng.randint(5, 8)
    s = rng.randint(3 * k + 1, 4 * k + 2)
    ways = [1] + [0] * (6 * k)
    for _ in range(k):
        new = [0] * (6 * k + 1)
        for t, w in enumerate(ways):
            if w:
                for f in range(1, 7):
                    if t + f <= 6 * k:
                        new[t + f] += w
        ways = new
    q = (f"{k} ordinary six-sided dice are rolled. The dice are distinguishable, so each of the "
         f"6^{k} = {6 ** k:,} outcomes is a different ordered list of faces. In how many of these "
         f"outcomes do the faces add up to exactly {s}?")
    return q, ways[s], {"k": k, "s": s}


def josephus(rng):
    n, k = rng.randint(30, 90), rng.randint(3, 9)
    people, idx = list(range(1, n + 1)), 0
    while len(people) > 1:
        idx = (idx + k - 1) % len(people)
        people.pop(idx)
    q = (f"{n} people stand in a circle, numbered 1 to {n} clockwise. Starting with person 1, "
         f"count clockwise 1, 2, ..., {k}; the person counted {k} leaves the circle, and counting "
         f"starts again at 1 with the next person still in the circle. This repeats until one "
         f"person is left. What is that person's number?")
    return q, people[0], {"n": n, "k": k}


def grid_two_blocks(rng):
    w, h = rng.randint(7, 11), rng.randint(7, 11)
    pts = set()
    while len(pts) < 2:
        p = (rng.randint(1, w - 1), rng.randint(1, h - 1))
        pts.add(p)
    (ax, ay), (bx, by) = sorted(pts)

    @lru_cache(None)
    def ways(x, y):
        if (x, y) in pts:
            return 0
        if x == 0 and y == 0:
            return 1
        return (ways(x - 1, y) if x else 0) + (ways(x, y - 1) if y else 0)

    q = (f"On a grid you walk from (0, 0) to ({w}, {h}), each move going one unit right "
         f"(x + 1) or one unit up (y + 1). The points ({ax}, {ay}) and ({bx}, {by}) are blocked "
         f"and cannot be visited. How many different routes are there?")
    return q, ways(w, h), {"w": w, "h": h, "blocks": [[ax, ay], [bx, by]]}


def coprime_count(rng):
    primes = sorted(rng.sample([2, 3, 5, 7, 11, 13, 17, 19], 3))
    m = math.prod(primes) * rng.choice([1, primes[0], primes[1]])
    n = rng.randint(3_000, 30_000)
    ans = sum(1 for i in range(1, n + 1) if math.gcd(i, m) == 1)
    q = (f"How many integers from 1 to {n:,} inclusive have no common factor greater than 1 "
         f"with {m}?")
    return q, ans, {"n": n, "m": m}


def friday_13(rng):
    y0 = rng.randint(1950, 2030)
    y1 = y0 + rng.randint(15, 40)
    ans = sum(dt.date(y, mth, 13).weekday() == 4 for y in range(y0, y1 + 1) for mth in range(1, 13))
    q = (f"How many months from January {y0} through December {y1} (both included) have a "
         f"Friday the 13th? Use the ordinary Gregorian calendar.")
    return q, ans, {"y0": y0, "y1": y1}


def base_digit_sum(rng):
    n, b = rng.randint(10 ** 6, 10 ** 8), rng.randint(3, 9)
    x, s = n, 0
    while x:
        s += x % b
        x //= b
    q = (f"Write {n:,} in base {b}. What is the sum of its digits (each digit taken as an "
         f"ordinary number)?")
    return q, s, {"n": n, "b": b}


def divisor_sum(rng):
    while True:
        n = 1
        for p in (2, 3, 5, 7, 11, 13):
            n *= p ** rng.randint(0, 3 if p < 7 else 1)
        if 20_000 <= n <= 2_000_000:
            break
    s = 0
    for d in range(1, math.isqrt(n) + 1):
        if n % d == 0:
            s += d + (n // d if d * d != n else 0)
    q = f"What is the sum of all positive divisors of {n:,}, including 1 and {n:,} itself?"
    return q, s, {"n": n}


def distinct_parts(rng):
    n = rng.randint(28, 55)
    ways = [1] + [0] * n
    for part in range(1, n + 1):
        for t in range(n, part - 1, -1):
            ways[t] += ways[t - part]
    q = (f"In how many ways can {n} be written as a sum of distinct positive integers, ignoring "
         f"order? A single number counts as a sum. (For example, 6 can be written 4 ways: 6, "
         f"5+1, 4+2 and 3+2+1.)")
    return q, ways[n], {"n": n}


def stairs(rng):
    n = rng.randint(14, 24)

    @lru_cache(None)
    def f(left, last3):
        if left == 0:
            return 1
        total = 0
        for step in (1, 2, 3):
            if step <= left and not (step == 3 and last3):
                total += f(left - step, step == 3)
        return total

    q = (f"A staircase has {n} steps. Each move climbs 1, 2 or 3 steps, but two 3-step moves may "
         f"never come directly one after the other. How many different sequences of moves end "
         f"exactly on the top step?")
    return q, f(n, False), {"n": n}


def power_tower(rng):
    a = rng.choice([3, 7, 9, 11, 13, 17, 19, 21, 23, 27])
    b, c = rng.randint(2, 9), rng.randint(2, 4)
    ans = pow(a, b ** c, 1000)
    q = (f"What are the last three digits of {a}^({b}^{c}), where {b}^{c} is worked out first? "
         f"Answer with the number those three digits form (for example, if it ends in ...042, "
         f"the answer is 42).")
    return q, ans, {"a": a, "b": b, "c": c}


FAMILIES = {
    "dice_ways": dice_ways, "josephus": josephus, "grid_two_blocks": grid_two_blocks,
    "coprime_count": coprime_count, "friday_13": friday_13, "base_digit_sum": base_digit_sum,
    "divisor_sum": divisor_sum, "distinct_parts": distinct_parts, "stairs": stairs,
    "power_tower": power_tower,
}
SHORT = {"dice_ways": "dice", "josephus": "jos", "grid_two_blocks": "grid",
         "coprime_count": "coprime", "friday_13": "fri13", "base_digit_sum": "base",
         "divisor_sum": "divsum", "distinct_parts": "parts", "stairs": "stairs",
         "power_tower": "tower"}


def items() -> list[dict]:
    """30 items: {"id", "kind", "family", "system", "user", "key", "params"}; stable order."""
    rng = random.Random(SEED)
    out = []
    for fam, gen in FAMILIES.items():
        seen = set()
        j = 0
        while j < PER_FAMILY:
            q, key, params = gen(rng)
            if q in seen:
                continue
            seen.add(q)
            j += 1
            out.append({"id": f"r-{SHORT[fam]}-{j}", "kind": "reasoning", "family": fam,
                        "system": SYSTEM, "user": q + ANSWER_LINE, "key": key, "params": params})
    return out


if __name__ == "__main__":
    for it in items():
        print(f"[{it['id']}] key={it['key']}\n  {it['user'].splitlines()[0]}\n")
