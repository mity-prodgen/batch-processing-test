"""Compute tier: questions that need long exact computation, answers by brute force in code.

    python experiments/thinking/compute_dataset.py            # writes data/compute.jsonl (100 items, seed 13)
    python experiments/thinking/compute_dataset.py --show 10  # print 10 random items with their keys

Added after the sync samples put every config at 20/20 on both `hard` and `harder`:
textbook trap questions don't separate these models, long exact computation might.
There is no tempting wrong answer here, so `intuitive` is null and no trap rate is
reported for this task.

    digit_sum_count     integers up to N whose digits sum to S
    divisible_count     integers up to N divisible by a or b but not by c
    running_total       a number put through 16-20 arithmetic steps
    days_between        days between two dates years apart (leap years matter)
    last_digits         last three digits of a^k
    collatz_steps       steps for n to reach 1 under the 3n+1 rule
    grid_paths          right/up lattice paths avoiding a blocked point
    coin_ways           ways to make an amount from given coin values
    power_digit_sum     sum of the digits of a^k
    recurrence_term     term of a recurrence with a position-dependent term

Ten families, 10 items each, same record format as hard.jsonl (id prefix "c-").
Every answer is a non-negative integer.
"""
import argparse
import datetime as dt
import json
import random
from functools import lru_cache
from pathlib import Path

import hard_dataset

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "data" / "compute.jsonl"
PER_FAMILY = 10
SEED = 13


# ----------------------------------------------------------------------------- families
# rng -> (question, answer, intuitive=None, unit, signature) | None

def digit_sum_count(rng):
    n = rng.choice(range(2_000, 20_001, 500))
    s = rng.randint(8, 25)
    ans = sum(1 for i in range(1, n + 1) if sum(map(int, str(i))) == s)
    if ans == 0:
        return None
    q = (f"How many integers from 1 to {n:,} inclusive have digits that add up to exactly {s}?")
    return q, ans, None, "integers", ("dsum", n, s)


def divisible_count(rng):
    a, b = sorted(rng.sample([3, 4, 6, 7, 9, 11, 13, 14, 15, 21], 2))
    c = rng.choice([5, 8, 10, 12, 17, 25])
    if c in (a, b):
        return None
    n = rng.choice(range(1_000, 10_001, 37))
    ans = sum(1 for i in range(1, n + 1) if (i % a == 0 or i % b == 0) and i % c)
    q = (f"How many integers from 1 to {n:,} inclusive are divisible by {a} or by {b} (or both) "
         f"but are not divisible by {c}?")
    return q, ans, None, "integers", ("div", a, b, c, n)


def running_total(rng):
    start = rng.randint(3, 40)
    state = random.Random(rng.random())   # the walk, drawn from its own stream
    x, words = start, []
    for _ in range(state.randint(16, 20)):
        choices = ["add", "sub", "mul", "mul", "div"] + (["sq"] if x < 40 else [])
        op = state.choice(choices if x < 5_000 else ["sub", "div", "div", "add"])
        if op == "add":
            k = state.randint(7, 99); x += k; words.append(f"add {k}")
        elif op == "sub" and x > 10:
            k = state.randint(3, min(99, x - 1)); x -= k; words.append(f"subtract {k}")
        elif op == "mul":
            k = state.randint(2, 9); x *= k; words.append(f"multiply by {k}")
        elif op == "div" and any(x % d == 0 for d in range(2, 10)):
            k = state.choice([d for d in range(2, 10) if x % d == 0]); x //= k
            words.append(f"divide by {k}")
        elif op == "sq":
            x *= x; words.append("square it")
        else:
            k = state.randint(7, 99); x += k; words.append(f"add {k}")
    if x > 5_000_000:
        return None
    q = (f"Start with {start}. Then, in order: " + ", then ".join(words) +
         ". What number do you end with?")
    return q, x, None, "", ("walk", start, tuple(words))


def days_between(rng):
    def rand_date(y0, y1):
        start = dt.date(y0, 1, 1)
        return start + dt.timedelta(days=rng.randint(0, (dt.date(y1, 12, 31) - start).days))
    d1 = rand_date(1990, 2030)
    d2 = d1 + dt.timedelta(days=rng.randint(400, 6_000))
    ans = (d2 - d1).days
    fmt = lambda d: f"{d.strftime('%B')} {d.day}, {d.year}"
    q = (f"How many days are there from {fmt(d1)} to {fmt(d2)}? Count {fmt(d2)} but not "
         f"{fmt(d1)} (so from a date to the next day is 1 day).")
    return q, ans, None, "days", ("days", d1, d2)


def last_digits(rng):
    a = rng.choice([x for x in range(3, 30) if x % 10 and x % 2 and x % 5])
    k = rng.randint(50, 999)
    ans = pow(a, k, 1000)
    q = (f"What are the last three digits of {a} raised to the power {k}? Answer with the number "
         "they form (for example, if the number ended in ...042, answer 42).")
    return q, ans, None, "", ("lastdig", a, k)


def collatz_steps(rng):
    n = rng.randint(27, 999)
    x, steps = n, 0
    while x != 1:
        x = x // 2 if x % 2 == 0 else 3 * x + 1
        steps += 1
    if steps < 30:
        return None
    q = (f"Start with {n}. Repeatedly apply this rule: if the number is even, halve it; if it is "
         "odd, multiply it by 3 and add 1. How many times must you apply the rule to reach 1?")
    return q, steps, None, "steps", ("collatz", n)


def grid_paths(rng):
    w, h = rng.randint(5, 9), rng.randint(5, 9)
    bx, by = rng.randint(1, w - 1), rng.randint(1, h - 1)

    @lru_cache(None)
    def ways(x, y):
        if (x, y) == (bx, by):
            return 0
        if x == 0 and y == 0:
            return 1
        return (ways(x - 1, y) if x else 0) + (ways(x, y - 1) if y else 0)

    ans = ways(w, h)
    q = (f"On a grid, you walk from point (0, 0) to point ({w}, {h}), moving one unit at a time "
         f"either right (x + 1) or up (y + 1). The point ({bx}, {by}) is blocked and cannot be "
         "visited. How many different routes are there?")
    return q, ans, None, "routes", ("grid", w, h, bx, by)


def coin_ways(rng):
    coins = rng.choice([(1, 5, 10, 25), (1, 2, 5, 10), (1, 3, 7, 12), (2, 5, 10, 20),
                        (1, 5, 10, 20, 50), (1, 4, 9, 16)])
    amount = rng.randint(40, 160)
    ways = [1] + [0] * amount
    for c in coins:
        for v in range(c, amount + 1):
            ways[v] += ways[v - c]
    ans = ways[amount]
    if ans < 20:
        return None
    listing = ", ".join(str(c) for c in coins[:-1]) + f" and {coins[-1]}"
    q = (f"Coins come in values of {listing} cents, with unlimited coins of each value. In how "
         f"many different ways can you make exactly {amount} cents? The order of the coins does "
         "not matter.")
    return q, ans, None, "ways", ("coins", coins, amount)


def power_digit_sum(rng):
    a = rng.choice([2, 3, 7, 11, 13])
    k = rng.randint(25, 70) if a == 2 else rng.randint(15, 40)
    ans = sum(map(int, str(a ** k)))
    q = f"What is the sum of the digits of {a} raised to the power {k}, written out in full?"
    return q, ans, None, "", ("pds", a, k)


def recurrence_term(rng):
    a1, a2 = rng.randint(1, 9), rng.randint(1, 9)
    p, r = rng.choice([1, 2]), rng.choice([1, 2, 3])
    sign = rng.choice([1, -1])
    n = rng.randint(12, 18)
    seq = [None, a1, a2]
    for i in range(3, n + 1):
        seq.append(p * seq[i - 1] + seq[i - 2] + sign * r * i)
    ans = seq[n]
    if ans < 0 or ans > 10_000_000:
        return None
    coef = "" if p == 1 else f"{p} × "
    extra = f"+ {r}n" if sign > 0 else f"− {r}n"
    if r == 1:
        extra = extra.replace("1n", "n")
    q = (f"A sequence has a(1) = {a1} and a(2) = {a2}. For every n ≥ 3, "
         f"a(n) = {coef}a(n − 1) + a(n − 2) {extra}. What is a({n})?")
    return q, ans, None, "", ("rec", a1, a2, p, r, sign, n)


FAMILIES = {
    "digit_sum_count": digit_sum_count,
    "divisible_count": divisible_count,
    "running_total": running_total,
    "days_between": days_between,
    "last_digits": last_digits,
    "collatz_steps": collatz_steps,
    "grid_paths": grid_paths,
    "coin_ways": coin_ways,
    "power_digit_sum": power_digit_sum,
    "recurrence_term": recurrence_term,
}


def load_or_create(path: Path = DEFAULT_OUT, seed: int = SEED) -> list[dict]:
    if path.exists():
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    items = hard_dataset.generate(PER_FAMILY, seed, families=FAMILIES, prefix="c")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(i) + "\n" for i in items))
    return items


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--show", type=int, default=0, help="print N random items (seeded) and exit")
    args = ap.parse_args()
    if args.show:
        items = load_or_create(args.out, args.seed)
        for it in random.Random(1).sample(items, args.show):
            print(f"[{it['id']}] {it['family']}\n  Q: {it['question']}\n"
                  f"  correct: {it['answer']} {it['unit']}\n")
    else:
        args.out.unlink(missing_ok=True)
        items = load_or_create(args.out, args.seed)
        print(f"wrote {len(items)} items to {args.out}")
