"""Harder tier: multi-step trap questions, answers computed in code.

    python experiments/thinking/harder_dataset.py            # writes data/harder.jsonl (100 items, seed 11)
    python experiments/thinking/harder_dataset.py --show 10  # print 10 random items with their keys

Added after the sync sample showed the 200-item hard set at ceiling (every config but
haiku-off scored 20/20). Each question needs two or more steps, and most have a
plausible shortcut that gives a specific wrong answer, stored as `intuitive`:

    base_rate          P(disease | positive test); shortcut: the test's detection rate
    chained_percent    three successive % changes; shortcut: add the percentages
    fill_drain         two taps and a drain; shortcut: ignore the drain
    delayed_trains     second train leaves later; shortcut: ignore the delay
    three_sets         three overlapping groups; shortcut: forget to add back the triple overlap
    clock_angle        angle between the hands; shortcut: hour hand doesn't move
    river_current      upstream/downstream; shortcut: forget to halve, or average the times
    sock_drawer        worst-case draws; shortcut: the textbook formula where it doesn't apply
    handshakes         everyone except partner/neighbours; shortcut: double-subtract the exclusions
    required_speed     speed for second half to hit an average; shortcut: 2*target - first speed

Ten families, 10 items each, same record format as hard.jsonl (id prefix "x-").
Every answer is exact (integer or at most two decimals); draws that aren't are rejected.
"""
import argparse
import json
import random
from fractions import Fraction as F
from pathlib import Path

import hard_dataset
from hard_dataset import num

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "data" / "harder.jsonl"
PER_FAMILY = 10
SEED = 11


def exact(x) -> int | float | None:
    """num(x) if x is exact to two decimals, else None (the draw is rejected)."""
    f = F(x)
    return num(f) if (f * 100).denominator == 1 else None


def pct_str(p: F) -> str:
    return f"{float(p):g}%"


# ----------------------------------------------------------------------------- families
# Same contract as hard_dataset: rng -> (question, answer, intuitive, unit, signature) | None

def base_rate(rng):
    prev = F(rng.choice([5, 10, 20, 25, 40, 50, 80, 100]), 10)      # 0.5% .. 10%
    sens = rng.choice(range(60, 100, 5))                             # % of sick detected
    fpr = rng.choice([1, 2, 3, 4, 5, 6, 8, 10, 12, 15])              # % of healthy flagged
    tp, fp = prev * sens, (100 - prev) * fpr
    ans = exact(100 * tp / (tp + fp))
    if ans is None:
        return None
    what = rng.choice(["a rare disease", "a genetic condition", "a virus infection",
                       "a vitamin deficiency"])
    template = rng.choice([
        "{p} of people in a population have {w}. A screening test detects {s}% of people who "
        "have it, but also gives a positive result for {f}% of people who don't. A randomly "
        "chosen person tests positive. What is the probability, as an exact percentage, that "
        "they actually have it?",
        "Exactly {p} of a city's residents have {w}. A test correctly flags {s}% of those who "
        "have it, and wrongly flags {f}% of those who don't. Everyone is tested. Of the people "
        "who test positive, what percentage actually have it? Give the exact percentage.",
    ])
    q = template.format(p=pct_str(prev), w=what, s=sens, f=fpr)
    return q, ans, sens, "percent", ("base_rate", prev, sens, fpr)


def chained_percent(rng):
    a, b, c = (rng.choice(range(10, 65, 5)) for _ in range(3))
    first_up = rng.random() < 0.5
    signs = (1, -1, 1) if first_up else (-1, 1, -1)
    factor = F(1)
    for sign, x in zip(signs, (a, b, c)):
        factor *= 1 + F(sign * x, 100)
    ans = exact((factor - 1) * 100)
    if ans is None or ans == 0:
        return None
    trap = signs[0] * a + signs[1] * b + signs[2] * c
    verb = {1: "rises", -1: "falls"}
    thing = rng.choice(["a share", "a house", "a used car", "a painting", "a rare coin"])
    q = (f"The value of {thing} {verb[signs[0]]} by {a}% in the first year, {verb[signs[1]]} by "
         f"{b}% in the second year and {verb[signs[2]]} by {c}% in the third year. By what "
         "percentage has its value changed over the three years? Use a negative number for a "
         "decrease.")
    return q, ans, trap, "percent", ("chained", signs, a, b, c)


def fill_drain(rng):
    a, b = sorted(rng.sample(range(2, 13), 2))
    c = rng.randint(2, 24)
    rate = F(1, a) + F(1, b) - F(1, c)
    if rate <= 0:
        return None
    ans = exact(1 / rate)
    trap = exact(1 / (F(1, a) + F(1, b)))
    if ans is None or trap is None:
        return None
    thing = rng.choice(["tank", "pool", "cistern", "water trough"])
    q = (f"One tap fills an empty {thing} in {a} hours and a second tap fills it in {b} hours. A "
         f"drain at the bottom empties a full {thing} in {c} hours. If the {thing} starts empty "
         "and both taps and the drain are all open, how many hours does it take to fill?")
    return q, ans, trap, "hours", ("fill_drain", a, b, c)


def delayed_trains(rng):
    u, v = rng.sample(range(40, 130, 10), 2)
    delay_min = rng.choice([15, 30, 45, 60, 75, 90, 120])
    dist = rng.choice(range(150, 610, 10))
    t = F(delay_min, 60)
    if u * t >= dist:
        return None
    ans = exact(t + (dist - u * t) / (u + v))
    trap = exact(F(dist, u + v))
    if ans is None or trap is None:
        return None
    a_town, b_town = rng.choice([("Ashford", "Brookton"), ("Elmsworth", "Fairhaven"),
                                 ("Kingsley", "Larkfield"), ("Northam", "Southby")])
    q = (f"{a_town} and {b_town} are {dist} km apart on the same straight railway line. A train "
         f"leaves {a_town} for {b_town} at a constant {u} km/h. {delay_min} minutes later, a "
         f"second train leaves {b_town} for {a_town} at a constant {v} km/h. How many hours "
         "after the first train departs do the two trains meet?")
    return q, ans, trap, "hours", ("trains", u, v, delay_min, dist)


def three_sets(rng):
    # draw the eight Venn regions, then describe them by set sizes and overlaps
    only = [rng.randint(3, 25) for _ in range(3)]
    pairs = [rng.randint(1, 9) for _ in range(3)]         # AB-only, AC-only, BC-only
    triple = rng.randint(2, 8)
    none = rng.randint(1, 20)
    a = only[0] + pairs[0] + pairs[1] + triple
    b = only[1] + pairs[0] + pairs[2] + triple
    c = only[2] + pairs[1] + pairs[2] + triple
    ab, ac, bc = (p + triple for p in pairs)
    n = sum(only) + sum(pairs) + triple + none
    trap = n - (a + b + c - ab - ac - bc)                  # forgot to add back the triple
    langs = rng.choice([("French", "Spanish", "German"), ("chess", "tennis", "badminton"),
                        ("cats", "dogs", "birds"), ("tea", "coffee", "juice")])
    if langs[0] == "French":
        verb, group = "speak", "employees"
    elif langs[0] == "chess":
        verb, group = "play", "students"
    elif langs[0] == "cats":
        verb, group = "own", "households surveyed"
    else:
        verb, group = "drink", "guests"
    A, B, C = langs
    q = (f"Of {n} {group}, {a} {verb} {A}, {b} {verb} {B} and {c} {verb} {C}. {ab} {verb} both "
         f"{A} and {B}, {ac} {verb} both {A} and {C}, {bc} {verb} both {B} and {C}, and "
         f"{triple} {verb} all three. How many {verb} none of the three?")
    return q, none, trap, "people", ("sets", tuple(only), tuple(pairs), triple, none)


def clock_angle(rng):
    h = rng.randint(1, 12)
    m = rng.choice([x for x in range(1, 60) if x % 5])        # off the 5-minute marks
    if (h, m) == (3, 15):
        return None
    def smaller(d):
        d = abs(d) % 360
        return min(d, 360 - d)
    ans = num(smaller(F(30 * h) + F(m, 2) - 6 * m))
    trap = num(smaller(30 * h - 6 * m))
    template = rng.choice([
        "What is the smaller angle, in degrees, between the hour hand and the minute hand of an "
        "analogue clock at {h}:{m:02d}?",
        "An analogue clock shows {m} minutes past {h}. How many degrees is the smaller angle "
        "between its hour and minute hands?",
    ])
    return template.format(h=h, m=m), ans, trap, "degrees", ("clock", h, m)


def river_current(rng):
    still = rng.choice(range(6, 31))
    cur = rng.choice(range(1, still))
    d = rng.choice(range(12, 121, 6))
    t1, t2 = F(d, still + cur), F(d, still - cur)
    if exact(t1) is None or exact(t2) is None:
        return None
    if rng.random() < 0.5:
        q = (f"A boat travels {d} km downstream in {num(t1)} hours and makes the {d} km return "
             f"trip upstream in {num(t2)} hours. Its engine runs at the same power both ways. "
             "What is the speed of the current, in km/h?")
        ans, trap, unit, kind = cur, num(F(d) / t1 - F(d) / t2), "km/h", "current"
        trap = abs(trap)
    else:
        ans = exact(F(d, still))
        trap = exact((t1 + t2) / 2)
        if ans is None or trap is None:
            return None
        q = (f"A boat travels {d} km downstream in {num(t1)} hours and makes the {d} km return "
             f"trip upstream in {num(t2)} hours. Its engine runs at the same power both ways. "
             f"How many hours would the {d} km take on a lake with no current?")
        unit, kind = "hours", "still"
    return q, ans, trap, unit, ("river", kind, still, cur, d)


def sock_drawer(rng):
    colours = rng.choice([("red", "blue", "green"), ("black", "white", "grey"),
                          ("red", "blue", "green", "yellow"), ("black", "white", "grey", "brown")])
    counts = [rng.randint(1, 15) for _ in colours]
    listing = ", ".join(f"{n} {c}" for n, c in zip(counts[:-1], colours[:-1])) + \
        f" and {counts[-1]} {colours[-1]}"
    if rng.random() < 0.5:
        k = rng.randint(3, 6)
        if max(counts) < k or min(counts) >= k - 1:   # need a colour too small for the formula
            return None
        ans = sum(min(n, k - 1) for n in counts) + 1
        trap = (k - 1) * len(colours) + 1
        q = (f"A drawer holds {listing} socks, all mixed up, and the room is dark. What is the "
             f"smallest number of socks you must take out to be certain of having {k} socks of "
             "the same colour?")
        kind = ("same", k)
    else:
        ans = sum(counts) - min(counts) + 1
        trap = len(colours)
        q = (f"A drawer holds {listing} socks, all mixed up, and the room is dark. What is the "
             "smallest number of socks you must take out to be certain of having at least one "
             "sock of every colour?")
        kind = ("each",)
    return q, ans, trap, "socks", ("socks", tuple(counts), kind)


def handshakes(rng):
    if rng.random() < 0.5:
        couples = rng.randint(4, 25)
        people = 2 * couples
        total = people * (people - 1) // 2
        ans, trap = total - couples, total - people
        q = (f"{couples} married couples attend a dinner. Every person shakes hands exactly once "
             "with every other person except their own spouse. How many handshakes take place?")
        sig = ("couples", couples)
    else:
        n = rng.randint(7, 40)
        total = n * (n - 1) // 2
        ans, trap = total - n, total - 2 * n
        q = (f"{n} people stand in a circle. Each person shakes hands exactly once with every "
             "other person except the two people standing directly next to them. How many "
             "handshakes take place?")
        sig = ("circle", n)
    return q, ans, trap, "handshakes", ("handshakes",) + sig


def required_speed(rng):
    target = rng.choice(range(40, 105, 5))
    v1 = rng.choice(range(target // 2 + 5, target, 5))
    if 2 * F(1, target) - F(1, v1) <= 0:
        return None
    ans = exact(1 / (F(2, target) - F(1, v1)))
    if ans is None:
        return None
    d = rng.choice(range(60, 410, 20))
    q = (f"You drive the first {d // 2} km of a {d} km trip at a steady {v1} km/h. At what "
         f"steady speed, in km/h, must you drive the remaining {d // 2} km so that your average "
         f"speed for the whole trip is exactly {target} km/h?")
    return q, ans, 2 * target - v1, "km/h", ("speed", target, v1)


FAMILIES = {
    "base_rate": base_rate,
    "chained_percent": chained_percent,
    "fill_drain": fill_drain,
    "delayed_trains": delayed_trains,
    "three_sets": three_sets,
    "clock_angle": clock_angle,
    "river_current": river_current,
    "sock_drawer": sock_drawer,
    "handshakes": handshakes,
    "required_speed": required_speed,
}


def load_or_create(path: Path = DEFAULT_OUT, seed: int = SEED) -> list[dict]:
    if path.exists():
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    items = hard_dataset.generate(PER_FAMILY, seed, families=FAMILIES, prefix="x")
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
                  f"  correct: {it['answer']} {it['unit']}   intuitive (wrong): "
                  f"{it['intuitive']} {it['unit']}\n")
    else:
        args.out.unlink(missing_ok=True)
        items = load_or_create(args.out, args.seed)
        print(f"wrote {len(items)} items to {args.out}")
