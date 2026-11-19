"""Templated "intuitive trap" questions (cognitive-reflection style), answers computed in code.

    python experiments/thinking/hard_dataset.py            # writes data/hard.jsonl (200 items, seed 7)
    python experiments/thinking/hard_dataset.py --show 10  # print 10 random items with their keys

Ten families, 20 items each. Every item stores:
    id, family, question, answer (correct, computed), intuitive (the tempting wrong
    answer, computed), unit
Numbers and wording are varied, and the famous textbook versions (bat and ball at
$1.10, 48-day lily pads, 5 machines / 5 minutes, ...) are excluded so the model
can't answer from memory. Every answer is an integer or has at most two decimals.
"""
import argparse
import json
import random
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "data" / "hard.jsonl"
PER_FAMILY = 20


def num(x: Fraction | int | float) -> int | float:
    """Exact Fraction -> int if whole, else float rounded to 2 dp (asserting it is exact)."""
    f = Fraction(x)
    if f.denominator == 1:
        return int(f)
    assert (f * 100).denominator == 1, f"answer {f} is not exact to 2 decimals"
    return round(float(f), 2)


def money(cents: int) -> str:
    return f"${cents // 100}.{cents % 100:02d}"


# ----------------------------------------------------------------------------- families
# Each generator takes an rng and returns (question, answer, intuitive, unit, signature)
# or None to reject the draw. signature identifies the underlying numbers so the same
# puzzle never appears twice with different wording.

def bat_ball(rng):
    a, b = rng.choice([("a notebook", "a pen"), ("a racket", "a shuttlecock"),
                       ("a sandwich", "a cookie"), ("a phone case", "a screen protector"),
                       ("a teapot", "a lid"), ("a kite", "its string"),
                       ("a lamp", "a light bulb"), ("a hammer", "a nail pack")])
    small = rng.randint(3, 95)                   # cents
    diff = rng.choice([100, 200, 300, 150, 250, 500, 120, 180])
    total = 2 * small + diff
    if (total, diff) == (110, 100):
        return None                              # the famous version
    template = rng.choice([
        "{A} and {b} cost {T} in total. {A_cap} costs {D} more than {b}. How much does {b} cost, in dollars?",
        "Together, {a} and {b} cost {T}. {A_cap} is {D} more expensive than {b}. What is the price of {b} in dollars?",
        "You pay {T} for {a} and {b}. {A_cap} costs exactly {D} more than {b}. How many dollars does {b} cost?",
    ])
    q = template.format(A=a.capitalize(), A_cap=a.capitalize(), a=a, b=b,
                        T=money(total), D=money(diff))
    return q, num(Fraction(small, 100)), num(Fraction(total - diff, 100)), "dollars", \
        ("bat_ball", total, diff)


def lily_pad(rng):
    thing, place = rng.choice([("A patch of algae", "pond"), ("A patch of duckweed", "lake"),
                               ("A colony of mold", "petri dish"), ("A patch of moss", "rock"),
                               ("A layer of frost", "window"), ("A carpet of clover", "field")])
    factor, word = rng.choice([(2, "doubles"), (2, "doubles"), (3, "triples")])
    steps = rng.choice([1, 1, 2]) if factor == 2 else 1
    denom = factor ** steps
    frac_word = {2: "half", 4: "a quarter", 3: "a third"}[denom]
    days = rng.randint(6, 40) * denom
    if (factor, steps, days) == (2, 1, 48):
        return None
    template = rng.choice([
        "{T} {w} in size every day. It takes {N} days to cover the entire {p}. How many days does it take to cover {f} of the {p}?",
        "{T} on a {p} {w} in area each day. After {N} days the whole {p} is covered. On which day was exactly {f} of the {p} covered?",
    ])
    q = template.format(T=thing, w=word, N=days, p=place, f=frac_word)
    return q, days - steps, num(Fraction(days, denom)), "days", ("lily", factor, steps, days)


def machines(rng):
    maker, thing = rng.choice([("machines", "widgets"), ("printers", "posters"),
                               ("bakers", "cakes"), ("looms", "rugs"),
                               ("3D printers", "figurines"), ("robots", "boxes")])
    t = rng.randint(3, 40)
    a = t if rng.random() < 0.6 else rng.randint(3, 40)
    b = rng.choice([x for x in range(20, 500, 10) if x != t])
    if (a, t, b) == (5, 5, 100):
        return None
    template = rng.choice([
        "If {a} {M} take {t} minutes to make {a} {W}, how many minutes would it take {b} {M} to make {b} {W}?",
        "It takes {a} {M} {t} minutes to produce {a} {W}. Working at the same rate, how long, in minutes, would {b} {M} need to produce {b} {W}?",
    ])
    q = template.format(a=a, t=t, b=b, M=maker, W=thing)
    return q, t, b, "minutes", ("machines", a, t, b)


def successive_percent(rng):
    item = rng.choice(["a jacket", "a laptop", "a kettle", "a bicycle",
                       "a concert ticket", "a sofa", "a camera"])
    p = rng.choice(range(10, 65, 5))
    q = rng.choice(range(10, 65, 5))
    answer = ((100 + p) * (100 - q) - 100 * 100) / Fraction(100)
    template = rng.choice([
        "The price of {i} is raised by {p}%, and then the new price is cut by {q}%. By what percent is the final price higher than the original? (Give a negative number if it is lower.)",
        "A store increases the price of {i} by {p}%. A week later it reduces that new price by {q}%. What is the overall percent change from the original price? (Negative means a decrease.)",
    ])
    question = template.format(i=item, p=p, q=q)
    return question, num(answer), p - q, "percent", ("pct", p, q)


def average_speed(rng):
    trip = rng.choice(["drives to her grandmother's house", "cycles to the lake",
                       "drives to the airport", "rides a scooter to work",
                       "jogs to the park"])
    unit = rng.choice(["km/h", "mph"])
    v1, v2 = rng.sample(range(6, 121, 2), 2)
    if (2 * v1 * v2) % (v1 + v2) or (v1 + v2) % 2:
        return None
    answer = 2 * v1 * v2 // (v1 + v2)
    template = rng.choice([
        "Sam {t} at an average speed of {v1} {u} and returns along the same route at {v2} {u}. What is Sam's average speed for the whole round trip, in {u}?",
        "On the way out, Sam {t} at {v1} {u}. Coming back by the same road, Sam averages {v2} {u}. What is the average speed over the entire round trip, in {u}?",
    ])
    q = template.format(t=trip, v1=v1, v2=v2, u=unit)
    return q, answer, (v1 + v2) // 2, unit, ("speed", min(v1, v2), max(v1, v2))


def snail_well(rng):
    animal = rng.choice(["A snail", "A frog", "A beetle", "A lizard", "A caterpillar"])
    where = rng.choice(["well", "pit", "drainpipe", "jar"])
    d = rng.randint(1, 6)
    u = d + rng.randint(1, 4)
    net = u - d
    height = net * rng.randint(4, 25)
    if height <= u or (height, u, d) == (30, 3, 2) or (height, u, d) == (20, 3, 2):
        return None
    days = -(-(height - u) // net) + 1          # ceil((H-u)/net) + 1
    template = rng.choice([
        "{A} is at the bottom of a {w} that is {H} feet deep. Each day it climbs up {u} feet, and each night it slides back down {d} feet. On which day does it first reach the top?",
        "{A} starts at the bottom of a {H}-foot {w}. During every day it climbs {u} feet; during every night it slips back {d} feet. How many days does it take to get out?",
    ])
    q = template.format(A=animal, w=where, H=height, u=u, d=d)
    return q, days, height // net, "days", ("snail", height, u, d)


def fencepost(rng):
    if rng.random() < 0.5:
        length = rng.randint(4, 40) * (s := rng.choice([2, 3, 4, 5, 6, 8, 10]))
        what = rng.choice(["fence", "row of streetlights", "line of flagpoles", "hedge of saplings"])
        q = rng.choice([
            "A straight {w} is {L} meters long, with a post every {s} meters, including one at each end. How many posts are there?",
            "Posts are placed every {s} meters along a straight {w} that is {L} meters long. There is a post at both ends. How many posts are needed?",
        ]).format(w=what, L=length, s=s)
        return q, length // s + 1, length // s, "posts", ("fence", length, s)
    n = rng.randint(4, 30)
    m = rng.choice([15, 20, 30, 45, 60, 90, 120])
    q = rng.choice([
        "A doctor gives you {n} pills and tells you to take one every {m} minutes, starting with the first one right now. How many minutes will it be until you take the last pill?",
        "You have {n} tablets and must take one every {m} minutes. You take the first immediately. After how many minutes do you take the final tablet?",
    ]).format(n=n, m=m)
    return q, (n - 1) * m, n * m, "minutes", ("pills", n, m)


def potato_drying(rng):
    food = rng.choice(["potatoes", "cucumbers", "watermelon slices", "grapes", "tomatoes"])
    dry1 = rng.choice([1, 2, 3, 4, 5])           # percent solids before
    dry2 = dry1 * rng.choice([2, 3, 4, 5])        # percent solids after
    if dry2 >= 50:
        return None
    weight = rng.choice(range(20, 501, 10))
    new = Fraction(weight * dry1, dry2)
    if (weight, dry1, dry2) == (100, 1, 2) or (new * 100).denominator != 1:
        return None
    p, q = 100 - dry1, 100 - dry2
    intuitive = Fraction(weight * (100 - (p - q)), 100)
    if (intuitive * 100).denominator != 1:
        return None
    template = rng.choice([
        "You have {W} kg of {f} that are {p}% water by weight. After drying in the sun they are {q}% water. How many kilograms do they weigh now?",
        "A crate holds {W} kg of {f}, and {p}% of that weight is water. Some water evaporates until the {f} are {q}% water. What is their new weight in kilograms?",
    ])
    question = template.format(W=weight, f=food, p=p, q=q)
    return question, num(new), num(intuitive), "kg", ("potato", weight, dry1, dry2)


def age_gap(rng):
    rel = rng.choice(["sister", "brother", "cousin"])
    k, word = rng.choice([(2, "half my age"), (3, "a third of my age"), (4, "a quarter of my age")])
    a = k * rng.randint(2, 5)
    now = k * rng.randint(max(a // k + 2, 8), 30)
    if (a, k, now) == (6, 2, 70):
        return None
    template = rng.choice([
        "When I was {a}, my {r} was {w}. Now I am {n}. How old is my {r}?",
        "At age {a}, I was exactly {k} times as old as my {r}. Today I am {n} years old. How old is my {r} today?",
    ])
    q = template.format(a=a, r=rel, w=word, n=now, k=k)
    return q, now - a + a // k, now // k, "years", ("age", a, k, now)


def log_cutting(rng):
    what = rng.choice(["a log", "a steel bar", "a board", "a length of pipe", "a ribbon"])
    n = rng.randint(3, 6)                         # pieces in the known case
    per_cut = rng.randint(2, 9)
    t = (n - 1) * per_cut
    m = rng.randint(n + 1, 12)
    if (m * t) % n:
        return None                               # keep the intuitive answer an integer
    template = rng.choice([
        "It takes {t} minutes to saw {w} into {n} pieces. At the same rate, how many minutes does it take to saw an identical one into {m} pieces?",
        "Cutting {w} into {n} pieces takes {t} minutes. How long, in minutes, would it take to cut the same kind of item into {m} pieces, cutting at the same speed?",
    ])
    q = template.format(t=t, w=what, n=n, m=m)
    return q, (m - 1) * per_cut, m * t // n, "minutes", ("cut", n, t, m)


FAMILIES = {
    "bat_ball": bat_ball,
    "lily_pad": lily_pad,
    "machines_widgets": machines,
    "successive_percent": successive_percent,
    "average_speed": average_speed,
    "snail_well": snail_well,
    "fencepost": fencepost,
    "potato_drying": potato_drying,
    "age_gap": age_gap,
    "log_cutting": log_cutting,
}


def generate(per_family: int = PER_FAMILY, seed: int = 7, families: dict | None = None,
             prefix: str = "h") -> list[dict]:
    rng = random.Random(seed)
    items, seen = [], set()
    for family, gen in (families or FAMILIES).items():
        made, tries = 0, 0
        while made < per_family:
            tries += 1
            assert tries < 100_000, f"{family}: could not generate {per_family} unique items"
            out = gen(rng)
            if out is None:
                continue
            question, answer, intuitive, unit, sig = out
            if sig in seen or answer == intuitive:
                continue
            seen.add(sig)
            made += 1
            items.append({"id": f"{prefix}-{len(items) + 1:03d}", "family": family,
                          "question": question, "answer": answer,
                          "intuitive": intuitive, "unit": unit})
    return items


def load_or_create(path: Path = DEFAULT_OUT, seed: int = 7) -> list[dict]:
    if path.exists():
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    items = generate(seed=seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(i) + "\n" for i in items))
    return items


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=7)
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
