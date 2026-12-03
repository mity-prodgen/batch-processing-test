"""Prove the v2 coding tests are sound and discriminating.

    python experiments/fable-probe/v2/checks/check_coding_refs.py

For each of the 15 tasks: the reference solution passes its tests; for the 5 fix tasks, the
buggy function shown in the prompt fails them; for the spec tasks, a plausible wrong solution
(listed below) fails them. Also checks grade_code end to end on a reply with a code block, one
without, and one that loops forever. Exit code 1 on any failure.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import coding2  # noqa: E402

# A plausible wrong answer per spec task: the tests must reject each one.
WRONG = {
    "k-merge": """
def merge_intervals(intervals):
    out = []
    for s, e in sorted(intervals):
        if out and s < out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
""",
    "k-duration": """
import re
def parse_duration(s):
    total = 0
    for n, u in re.findall(r"(\\d+)([dhms])", s):
        total += int(n) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u]
    if not s:
        raise ValueError
    return total
""",
    "k-lru": """
class LRUCache:
    def __init__(self, capacity):
        self.cap, self.d = capacity, {}
    def get(self, key):
        return self.d.get(key, -1)
    def put(self, key, value):
        if key not in self.d and len(self.d) >= self.cap:
            del self.d[next(iter(self.d))]
        self.d[key] = value
""",
    "k-roman": """
def roman_to_int(s):
    v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    if not s:
        raise ValueError
    total = 0
    for i, ch in enumerate(s):
        if ch not in v:
            raise ValueError
        total += -v[ch] if i + 1 < len(s) and v[s[i + 1]] > v[ch] else v[ch]
    return total
""",
    "k-justify": """
def justify(words, width):
    lines, cur = [], []
    for w in words:
        if cur and len(" ".join(cur + [w])) > width:
            lines.append(" ".join(cur).ljust(width)); cur = []
        cur.append(w)
    lines.append(" ".join(cur).ljust(width))
    return lines
""",
    "k-topo": """
def topo_order(n, edges):
    indeg = [0] * n
    for a, b in edges:
        indeg[b] += 1
    order, ready = [], sorted(v for v in range(n) if indeg[v] == 0)
    while ready:
        v = ready.pop(0); order.append(v)
        for a, b in edges:
            if a == v:
                indeg[b] -= 1
                if indeg[b] == 0:
                    ready.append(b)
    if len(order) != n:
        raise ValueError
    return order
""",
    "k-calc": """
def evaluate(expr):
    import re
    toks = re.findall(r"\\d+|[-+*/()]", expr)
    s = "".join(toks).replace("/", "//")
    import ast
    return int(eval(compile(ast.parse(s, mode="eval"), "x", "eval")))
""",
    "k-semver": """
def semver_compare(a, b):
    ka = [x for x in a.split("+")[0].replace("-", ".").split(".")]
    kb = [x for x in b.split("+")[0].replace("-", ".").split(".")]
    return (ka > kb) - (ka < kb)
""",
    "k-median": """
def sliding_median(nums, k):
    out = []
    for i in range(len(nums) - k + 1):
        w = sorted(nums[i:i + k])
        out.append(float(w[k // 2]))
    return out
""",
    "k-dijkstra": """
import heapq
def shortest_path(graph, start, goal):
    dist, prev, heap = {start: 0}, {}, [(0, start)]
    while heap:
        d, u = heapq.heappop(heap)
        if u == goal:
            path = [u]
            while path[-1] != start:
                path.append(prev[path[-1]])
            return d, path[::-1]
        for v, w in graph.get(u, []):
            if d + w < dist.get(v, float("inf")):
                dist[v], prev[v] = d + w, u
                heapq.heappush(heap, (d + w, v))
    return None, []
""",
}

failures = []
for t in coding2.TASKS:
    ok, detail = coding2.run_tests(t["ref"], t["tests"])
    if not ok:
        failures.append(f"{t['id']}: reference FAILS its tests ({detail})")
    wrong = t["buggy"] or WRONG.get(t["id"])
    if wrong is None:
        failures.append(f"{t['id']}: no wrong version to check against")
        continue
    bad_ok, _ = coding2.run_tests(wrong, t["tests"])
    if bad_ok:
        failures.append(f"{t['id']}: the {'buggy' if t['buggy'] else 'wrong'} version PASSES the tests")
    if t["buggy"] and t["buggy"] not in t["user"]:
        failures.append(f"{t['id']}: buggy code not shown in the prompt")

t0 = coding2.TASKS[0]
g_ok = coding2.grade_code(t0["id"], "Here you go:\n```python\n" + t0["ref"] + "\n```\nDone.")
g_none = coding2.grade_code(t0["id"], "def merge_intervals(x): return x")
g_loop = coding2.run_tests("while True: pass", "assert True", timeout=3)
# solution block followed by a usage-example block (seen in real replies): the solution is graded
fl = coding2.BY_ID["k-flatten"]
g_example = coding2.grade_code("k-flatten", f"Fix:\n```python\n{fl['ref']}\n```\nExample:\n```python\n"
                                            "flatten({'a': 1})\n# {'a': 1}\n```")
if not g_example["correct"]:
    failures.append(f"grade_code: solution followed by an example block not graded correct ({g_example})")
if set(coding2.ENTRY) != {t["id"] for t in coding2.TASKS}:
    failures.append("ENTRY does not name every task's function")
for t in coding2.TASKS:
    if coding2.extract_code(f"```python\n{t['ref']}\n```", coding2.ENTRY[t["id"]]) != t["ref"] + "\n":
        failures.append(f"{t['id']}: entry {coding2.ENTRY[t['id']]} not found in its reference")
if not g_ok["correct"]:
    failures.append("grade_code: reference in a code block not graded correct")
if g_none["correct"] or g_none["detail"] != "no python code block":
    failures.append("grade_code: reply without a code block not graded wrong")
if g_loop != (False, "timeout"):
    failures.append(f"run_tests: infinite loop not stopped ({g_loop})")

ids = [t["id"] for t in coding2.TASKS]
if len(ids) != 15 or len(set(ids)) != 15:
    failures.append(f"expected 15 unique tasks, got {len(set(ids))}")
print(f"{len(coding2.TASKS)} coding tasks: {sum(t['family'] == 'spec' for t in coding2.TASKS)} spec, "
      f"{sum(t['family'] == 'fix' for t in coding2.TASKS)} fix")
for f in failures:
    print("FAIL", f)
print("CODING CHECK:", "PASS (every reference passes, every wrong version fails, grader OK)"
      if not failures else f"FAIL ({len(failures)})")
sys.exit(1 if failures else 0)
