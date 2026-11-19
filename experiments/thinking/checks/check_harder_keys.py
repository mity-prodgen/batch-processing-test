"""Independent check of data/harder.jsonl: re-read the numbers from each question's text and
solve it a different way from harder_dataset.py (enumeration / bisection / stepping the
clock where practical). No API calls.

    python experiments/thinking/checks/check_harder_keys.py [path/to/harder.jsonl]
"""
import itertools, json, math, re, sys
from pathlib import Path
DEFAULT = Path(__file__).resolve().parents[1] / "data" / "harder.jsonl"
items = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else DEFAULT)]
nums = lambda q: [float(x) for x in re.findall(r"\d+(?:\.\d+)?", q)]

def solve(it):
    q, f = it["question"], it["family"]
    n = nums(q)
    if f == "base_rate":
        p, s, fp = n[0], n[1], n[2]
        pop = 10_000_000
        sick = pop * p / 100
        return 100 * (sick * s / 100) / (sick * s / 100 + (pop - sick) * fp / 100)
    if f == "chained_percent":
        moves = re.findall(r"(rises|falls) by (\d+)%", q)
        v = 1000.0
        for verb, x in moves:
            v *= 1 + (1 if verb == "rises" else -1) * int(x) / 100
        return (v / 1000 - 1) * 100
    if f == "fill_drain":
        a, b, c = n[0], n[1], n[2]
        r = 1 / a + 1 / b - 1 / c               # net tanks per hour
        return 1 / r if r > 0 else None
    if f == "delayed_trains":
        d, u, delay, v = n[0], n[1], n[2], n[3]
        # find T where u*T + v*(T - delay/60) = d by bisection
        lo, hi = delay / 60, 100
        for _ in range(200):
            mid = (lo + hi) / 2
            if u * mid + v * (mid - delay / 60) < d: lo = mid
            else: hi = mid
        return lo
    if f == "three_sets":
        N, a, b, c, ab, ac, bc, abc = n[:8]
        return N - (a + b + c - ab - ac - bc + abc)
    if f == "clock_angle":
        m = re.search(r"(\d+):(\d\d)", q)
        h, mi = (int(m.group(1)), int(m.group(2))) if m else (int(n[1]), int(n[0]))
        minutes = (h % 12) * 60 + mi            # minutes since 12:00
        hour_deg, min_deg = 0.5 * minutes, 6 * (minutes % 60)
        d = abs(hour_deg - min_deg) % 360
        return min(d, 360 - d)
    if f == "river_current":
        d, t1, t2 = n[0], n[1], n[3]
        down, up = d / t1, d / t2
        return (down - up) / 2 if "speed of the current" in q else d / ((down + up) / 2)
    if f == "sock_drawer":
        listing = re.search(r"holds (.*?) socks", q).group(1)   # "4 red, 8 blue and 12 green"
        counts = [int(part.split()[0]) for part in listing.replace(" and", ",").split(",")]
        if "of every colour" in q:
            cond = lambda draw: all(x > 0 for x in draw)
        else:
            k = int(re.search(r"having (\d+) socks", q).group(1))
            cond = lambda draw: max(draw) >= k
        worst = max(sum(d) for d in itertools.product(*(range(c + 1) for c in counts)) if not cond(d))
        return worst + 1
    if f == "handshakes":
        if "couples" in q:
            c = int(n[0]); people = range(2 * c)
            return sum(1 for x, y in itertools.combinations(people, 2) if x // 2 != y // 2)
        k = int(n[0])
        return sum(1 for x, y in itertools.combinations(range(k), 2) if (y - x) % k not in (1, k - 1))
    if f == "required_speed":
        half, d, v1, target = n[0], n[1], n[2], n[5] if len(n) > 5 else n[-1]
        total_time = d / target
        return half / (total_time - half / v1)

bad = []
for it in items:
    got = solve(it)
    if got is None or not math.isclose(got, it["answer"], rel_tol=1e-9, abs_tol=1e-9):
        bad.append((it["id"], it["family"], it["answer"], got))
print(f"{len(items)} items, {len(bad)} mismatches")
for b in bad: print(" ", b)
