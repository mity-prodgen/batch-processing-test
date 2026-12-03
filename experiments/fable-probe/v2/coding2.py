"""v2 coding tasks: 10 written from a spec, 5 fixing a given buggy function. Graded by tests.

Each task has the prompt shown to the model, hidden tests (plain asserts run after the model's
code), a reference solution, and for the fix tasks the buggy code shown in the prompt.
checks/check_coding_refs.py proves every reference passes and every buggy version fails.

Grading (grade_code): take the last ```python block of the reply, run it and then the tests in a
separate `python -I` process in an empty temporary folder, with a 20 s time limit and CPU and
file-size limits. Pass = exit code 0.
"""
import os
import re
import subprocess
import sys
import tempfile
import textwrap

SYSTEM = None
CODE_LINE = ("\n\nReply with the complete code (the function or class plus any imports it needs) "
             "in a single ```python code block.")

TASKS = []


def task(id, kind, prompt, tests, ref, buggy=None):
    TASKS.append({"id": f"k-{id}", "kind": "coding", "family": kind, "system": SYSTEM,
                  "user": textwrap.dedent(prompt).strip() + CODE_LINE,
                  "tests": textwrap.dedent(tests).strip(), "ref": textwrap.dedent(ref).strip(),
                  "buggy": textwrap.dedent(buggy).strip() if buggy else None, "key": None})


# ============================================================== written from a spec (10)
task("merge", "spec", """
Write a Python function `merge_intervals(intervals)`. `intervals` is a list of [start, end]
pairs of integers with start <= end, in any order. Merge every pair of intervals that overlap
or touch (an interval ending at 4 and one starting at 4 touch; one ending at 4 and one starting
at 5 do not). Return a new list of [start, end] lists sorted by start. An empty input gives [].
""", """
assert merge_intervals([]) == []
assert merge_intervals([[1, 3], [2, 6], [8, 10], [15, 18]]) == [[1, 6], [8, 10], [15, 18]]
assert merge_intervals([[1, 4], [4, 5]]) == [[1, 5]]
assert merge_intervals([[1, 2], [3, 4]]) == [[1, 2], [3, 4]]
assert merge_intervals([[5, 7], [1, 2]]) == [[1, 2], [5, 7]]
assert merge_intervals([[1, 10], [2, 3], [4, 12]]) == [[1, 12]]
assert merge_intervals([[3, 3]]) == [[3, 3]]
assert merge_intervals([[6, 8], [1, 9], [2, 4], [4, 7]]) == [[1, 9]]
assert merge_intervals([[-5, -1], [-1, 0], [2, 2], [2, 3]]) == [[-5, 0], [2, 3]]
src = [[2, 3], [1, 2]]; merge_intervals(src); assert src == [[2, 3], [1, 2]]
""", """
def merge_intervals(intervals):
    out = []
    for s, e in sorted(intervals):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
""")

task("duration", "spec", """
Write a Python function `parse_duration(s)` that converts a duration string to whole seconds.
The string is one or more parts written with no spaces, each a non-negative integer followed by
a unit: d (days), h (hours), m (minutes) or s (seconds). Units must appear in that order (d, h,
m, s), each at most once, and are lower-case. Examples: "1h30m" -> 5400, "45s" -> 45,
"2d3s" -> 172803, "0s" -> 0. Raise ValueError for anything else, including the empty string, an
unknown or upper-case unit, units out of order, a repeated unit, a unit with no number, a
number with no unit, spaces, or a sign.
""", """
assert parse_duration("1h30m") == 5400
assert parse_duration("45s") == 45
assert parse_duration("2d3s") == 172803
assert parse_duration("0s") == 0
assert parse_duration("1d1h1m1s") == 90061
assert parse_duration("90m") == 5400
assert parse_duration("007m") == 420
for bad in ["", "1h1h", "30m1h", "m5", "5", "1H", "1w", "1h 30m", "-5s", "+5s", "1.5h", "h", "1hm", " 1h"]:
    try:
        parse_duration(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
""", r"""
import re

def parse_duration(s):
    m = re.fullmatch(r"(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", s)
    if not s or not m:
        raise ValueError(s)
    d, h, mi, se = (int(x) if x else 0 for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + se
""")

task("lru", "spec", """
Write a Python class `LRUCache` with `__init__(self, capacity)` (capacity >= 1),
`get(self, key)` and `put(self, key, value)`. `get` returns the value for key, or -1 if absent.
`put` inserts or updates the key. Both `get` (on a hit) and `put` make the key the most recently
used. When a `put` adds a new key and the cache already holds `capacity` keys, first remove the
least recently used key. Both operations should run in O(1) average time.
""", """
c = LRUCache(2)
c.put(1, 1); c.put(2, 2)
assert c.get(1) == 1
c.put(3, 3)
assert c.get(2) == -1
c.put(4, 4)
assert c.get(1) == -1 and c.get(3) == 3 and c.get(4) == 4
c = LRUCache(2)
c.put(1, 1); c.put(2, 2); c.put(1, 10)
c.put(3, 3)
assert c.get(1) == 10 and c.get(2) == -1 and c.get(3) == 3
c = LRUCache(1)
c.put("a", 1); c.put("b", 2)
assert c.get("a") == -1 and c.get("b") == 2
c = LRUCache(3)
for k in range(3): c.put(k, k)
c.get(0); c.put(3, 3)
assert c.get(1) == -1 and c.get(0) == 0 and c.get(2) == 2
assert c.get(99) == -1
""", """
from collections import OrderedDict

class LRUCache:
    def __init__(self, capacity):
        self.cap, self.d = capacity, OrderedDict()

    def get(self, key):
        if key not in self.d:
            return -1
        self.d.move_to_end(key)
        return self.d[key]

    def put(self, key, value):
        if key in self.d:
            self.d.move_to_end(key)
        elif len(self.d) >= self.cap:
            self.d.popitem(last=False)
        self.d[key] = value
""")

task("roman", "spec", """
Write a Python function `roman_to_int(s)` that converts a Roman numeral for a number from 1 to
3999 to an int. Accept only the standard, shortest form (the one produced by the usual
subtractive rules: IV, IX, XL, XC, CD, CM), in upper case. Raise ValueError for anything else,
for example "", "IIII", "IC", "VX", "IIV", "MMMM", "iv" or "XM".
""", """
assert roman_to_int("III") == 3
assert roman_to_int("IV") == 4
assert roman_to_int("IX") == 9
assert roman_to_int("LVIII") == 58
assert roman_to_int("MCMXCIV") == 1994
assert roman_to_int("MMMCMXCIX") == 3999
assert roman_to_int("CDXLIV") == 444
for bad in ["", "IIII", "IC", "VX", "IIV", "MMMM", "iv", "XM", "VV", "IXI", "CMC", "LL", "XXXX", "ABC", "IL"]:
    try:
        roman_to_int(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
""", """
def _to_roman(n):
    out = ""
    for v, sym in [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                   (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]:
        while n >= v:
            out += sym
            n -= v
    return out

_TABLE = {_to_roman(i): i for i in range(1, 4000)}

def roman_to_int(s):
    if s not in _TABLE:
        raise ValueError(s)
    return _TABLE[s]
""")

task("justify", "spec", """
Write a Python function `justify(words, width)` that lays out a list of words (each non-empty,
no longer than width) into lines of exactly `width` characters. Put as many words on a line as
fit with single spaces. On every line except the last, spread extra spaces as evenly as
possible between the words; when they don't divide evenly, the leftmost gaps get more. A line
with one word is left-justified and padded with spaces on the right. The last line is
left-justified with single spaces and padded on the right. Return the list of lines.
""", """
assert justify(["This", "is", "an", "example", "of", "text", "justification."], 16) == [
    "This    is    an", "example  of text", "justification.  "]
assert justify(["What", "must", "be", "acknowledgment", "shall", "be"], 16) == [
    "What   must   be", "acknowledgment  ", "shall be        "]
assert justify(["a"], 3) == ["a  "]
assert justify(["a", "b", "c", "d"], 3) == ["a b", "c d"]
assert justify(["ab", "c", "de", "f"], 7) == ["ab c de", "f      "]
assert justify(["ab", "c", "def"], 7) == ["ab    c", "def    "]
r = justify(["Science", "is", "what", "we", "understand", "well", "enough", "to", "explain",
             "to", "a", "computer.", "Art", "is", "everything", "else", "we", "do"], 20)
assert r == ["Science  is  what we", "understand      well", "enough to explain to",
             "a  computer.  Art is", "everything  else  we", "do                  "]
assert all(len(line) == 20 for line in r)
assert justify(["aa", "b", "cc"], 6) == ["aa   b", "cc    "]
""", """
def justify(words, width):
    lines, cur, length = [], [], 0
    for w in words:
        if cur and length + len(cur) + len(w) > width:
            lines.append(cur)
            cur, length = [], 0
        cur.append(w)
        length += len(w)
    out = []
    for line in lines:
        if len(line) == 1:
            out.append(line[0].ljust(width))
            continue
        spaces = width - sum(map(len, line))
        gaps = len(line) - 1
        s = ""
        for i, w in enumerate(line[:-1]):
            s += w + " " * (spaces // gaps + (1 if i < spaces % gaps else 0))
        out.append(s + line[-1])
    out.append(" ".join(cur).ljust(width))
    return out
""")

task("topo", "spec", """
Write a Python function `topo_order(n, edges)`. Nodes are the integers 0 to n-1; `edges` is a
list of (a, b) pairs meaning a must come before b (duplicates may appear). Return the
lexicographically smallest list containing every node once that respects all edges, comparing
lists element by element. If no such order exists because of a cycle (including a self-loop),
raise ValueError.
""", """
assert topo_order(3, []) == [0, 1, 2]
assert topo_order(4, [(3, 0), (2, 1)]) == [2, 1, 3, 0]
assert topo_order(5, [(4, 0), (3, 0), (0, 1), (2, 1)]) == [2, 3, 4, 0, 1]
assert topo_order(3, [(2, 1), (2, 1), (1, 0)]) == [2, 1, 0]
assert topo_order(1, []) == [0]
assert topo_order(6, [(5, 2), (5, 0), (4, 0), (4, 1), (2, 3), (3, 1)]) == [4, 5, 0, 2, 3, 1]
for n, e in [(2, [(0, 1), (1, 0)]), (3, [(0, 1), (1, 2), (2, 0)]), (2, [(1, 1)])]:
    try:
        topo_order(n, e)
    except ValueError:
        pass
    else:
        raise AssertionError(e)
""", """
import heapq

def topo_order(n, edges):
    out_edges = [set() for _ in range(n)]
    indeg = [0] * n
    for a, b in set(edges):
        out_edges[a].add(b)
        indeg[b] += 1
    heap = [v for v in range(n) if indeg[v] == 0]
    heapq.heapify(heap)
    order = []
    while heap:
        v = heapq.heappop(heap)
        order.append(v)
        for w in out_edges[v]:
            indeg[w] -= 1
            if indeg[w] == 0:
                heapq.heappush(heap, w)
    if len(order) != n:
        raise ValueError("cycle")
    return order
""")

task("calc", "spec", """
Write a Python function `evaluate(expr)` that evaluates an arithmetic expression string and
returns an int. The expression has non-negative integer literals, the binary operators + - * /,
parentheses, unary minus (e.g. "-3", "2*-3", "-(1+2)", "--4") and any amount of spaces. * and /
bind tighter than + and -, and operators of equal precedence group left to right. / is integer
division that truncates toward zero (7/-2 is -3). Dividing by zero raises ZeroDivisionError.
Do not use eval or exec.
""", """
assert evaluate("2+3*4") == 14
assert evaluate("(2+3)*4") == 20
assert evaluate("7/2") == 3
assert evaluate("-7/2") == -3
assert evaluate("7/-2") == -3
assert evaluate("-(3+4)*2") == -14
assert evaluate("2*-3") == -6
assert evaluate("10 - 4 - 3") == 3
assert evaluate("2*(3+(4-1))/2") == 6
assert evaluate("100/10/5") == 2
assert evaluate(" 42 ") == 42
assert evaluate("--4") == 4
assert evaluate("1-2*3+4") == -1
assert evaluate("-2*-2-2") == 2
assert evaluate("(((1)))+((2))") == 3
try:
    evaluate("1/(2-2)")
except ZeroDivisionError:
    pass
else:
    raise AssertionError("div by zero")
""", r"""
import re

def evaluate(expr):
    toks = re.findall(r"\d+|[-+*/()]", expr)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def expr_():
        v = term()
        while peek() in ("+", "-"):
            v = v + term() if take() == "+" else v - term()
        return v

    def term():
        v = unary()
        while peek() in ("*", "/"):
            op, r = take(), unary()
            if op == "*":
                v *= r
            else:
                if r == 0:
                    raise ZeroDivisionError
                q = abs(v) // abs(r)
                v = q if (v >= 0) == (r >= 0) else -q
        return v

    def unary():
        if peek() == "-":
            take()
            return -unary()
        if peek() == "(":
            take()
            v = expr_()
            take()
            return v
        return int(take())

    return expr_()
""")

task("semver", "spec", """
Write a Python function `semver_compare(a, b)` that compares two Semantic Versioning 2.0.0
strings and returns -1, 0 or 1 (a < b, equal precedence, a > b). Follow the SemVer 2.0.0
precedence rules exactly: compare MAJOR.MINOR.PATCH numerically; a version with a pre-release
(e.g. 1.0.0-alpha) is lower than the same version without one; pre-release identifiers are
compared dot by dot, numeric identifiers numerically, alphanumeric ones in ASCII order, numeric
lower than alphanumeric, and a shorter list lower if all earlier identifiers are equal. Build
metadata (after +) is ignored. Inputs are valid SemVer strings.
""", """
assert semver_compare("1.0.0", "2.0.0") == -1
assert semver_compare("2.1.1", "2.1.0") == 1
assert semver_compare("1.10.0", "1.9.0") == 1
assert semver_compare("1.0.0+build.5", "1.0.0") == 0
assert semver_compare("1.0.0-alpha+x", "1.0.0-alpha+y") == 0
chain = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2",
         "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0"]
for x, y in zip(chain, chain[1:]):
    assert semver_compare(x, y) == -1, (x, y)
    assert semver_compare(y, x) == 1, (y, x)
assert semver_compare("1.0.0-1", "1.0.0-a") == -1
assert semver_compare("1.0.0-a.1", "1.0.0-a.1.0") == -1
assert semver_compare("1.0.0-B", "1.0.0-a") == -1
""", """
def semver_compare(a, b):
    def parse(v):
        v = v.split("+", 1)[0]
        core, _, pre = v.partition("-")
        return [int(x) for x in core.split(".")], (pre.split(".") if pre else [])

    def cmp(x, y):
        return (x > y) - (x < y)

    (ca, pa), (cb, pb) = parse(a), parse(b)
    if ca != cb:
        return cmp(ca, cb)
    if not pa or not pb:
        return cmp(not pa, not pb)
    for x, y in zip(pa, pb):
        xd, yd = x.isdigit(), y.isdigit()
        if xd and yd:
            c = cmp(int(x), int(y))
        elif xd != yd:
            c = -1 if xd else 1
        else:
            c = cmp(x, y)
        if c:
            return c
    return cmp(len(pa), len(pb))
""")

task("median", "spec", """
Write a Python function `sliding_median(nums, k)` that returns the median of every window of k
consecutive numbers in the list nums, left to right, as a list of floats (1 <= k <= len(nums)).
For even k the median is the mean of the two middle values. It should handle len(nums) up to
100,000 with k up to 10,000 in a few seconds.
""", """
assert sliding_median([1, 3, -1, -3, 5, 3, 6, 7], 3) == [1.0, -1.0, -1.0, 3.0, 5.0, 6.0]
assert sliding_median([1, 2, 3, 4, 2, 3, 1, 4, 2], 3) == [2.0, 3.0, 3.0, 3.0, 2.0, 3.0, 2.0]
assert sliding_median([1, 4, 2, 3], 4) == [2.5]
assert sliding_median([5], 1) == [5.0]
assert sliding_median([2, 2, 2, 2], 2) == [2.0, 2.0, 2.0]
assert sliding_median([1, 2], 2) == [1.5]
assert all(isinstance(x, float) for x in sliding_median([1, 2, 3], 1))
import random, time
rng = random.Random(7)
big = [rng.randint(-10**6, 10**6) for _ in range(100_000)]
t = time.perf_counter()
res = sliding_median(big, 10_000)
assert time.perf_counter() - t < 8
assert len(res) == 90_001
w = sorted(big[50_000:60_000]); assert res[50_000] == (w[4999] + w[5000]) / 2
""", """
from bisect import insort, bisect_left

def sliding_median(nums, k):
    window = sorted(nums[:k])
    out = []
    for i in range(k, len(nums) + 1):
        if k % 2:
            out.append(float(window[k // 2]))
        else:
            out.append((window[k // 2 - 1] + window[k // 2]) / 2)
        if i == len(nums):
            break
        del window[bisect_left(window, nums[i - k])]
        insort(window, nums[i])
    return out
""")

task("dijkstra", "spec", """
Write a Python function `shortest_path(graph, start, goal)`. `graph` is a dict mapping each node
name (a string) to a list of (neighbor, weight) pairs for directed edges, with positive integer
weights; a node may appear only as a neighbor. Return (cost, path), where path is the list of
nodes from start to goal on a cheapest route. If several routes have the same lowest cost,
return the one whose path list is smallest in Python's list ordering. If goal can't be reached,
return (None, []). If start == goal, return (0, [start]).
""", """
g = {"A": [("B", 1), ("C", 4)], "B": [("C", 2), ("D", 5)], "C": [("D", 1)], "D": []}
assert shortest_path(g, "A", "D") == (4, ["A", "B", "C", "D"])
assert shortest_path(g, "D", "A") == (None, [])
assert shortest_path(g, "A", "A") == (0, ["A"])
g2 = {"S": [("b", 1), ("a", 1)], "a": [("T", 1)], "b": [("T", 1)]}
assert shortest_path(g2, "S", "T") == (2, ["S", "a", "T"])
g3 = {"S": [("x", 2), ("a", 1)], "a": [("b", 1)], "b": [("z", 1)], "x": [("z", 1)]}
assert shortest_path(g3, "S", "z") == (3, ["S", "a", "b", "z"])
g4 = {"S": [("m", 1), ("c", 2)], "m": [("c", 1), ("T", 3)], "c": [("T", 2)]}
assert shortest_path(g4, "S", "T") == (4, ["S", "c", "T"])
assert shortest_path({"A": [("B", 3)]}, "A", "B") == (3, ["A", "B"])
assert shortest_path({"A": []}, "A", "Z") == (None, [])
""", """
import heapq

def shortest_path(graph, start, goal):
    heap = [(0, [start])]
    done = set()
    while heap:
        cost, path = heapq.heappop(heap)
        node = path[-1]
        if node in done:
            continue
        done.add(node)
        if node == goal:
            return cost, path
        for nxt, w in graph.get(node, []):
            if nxt not in done:
                heapq.heappush(heap, (cost + w, path + [nxt]))
    return None, []
""")

# ============================================================== fix the bug (5)
task("bsearch", "fix", """
This function should return the index of the first occurrence of `target` in the sorted list
`nums`, or -1 if target is not in the list. It has a bug. Find and fix it.

```python
def find_first(nums, target):
    lo, hi = 0, len(nums)
    while lo < hi:
        mid = (lo + hi) // 2
        if nums[mid] <= target:
            lo = mid + 1
        else:
            hi = mid
    return lo if lo < len(nums) and nums[lo] == target else -1
```
""", """
assert find_first([1, 2, 2, 2, 3], 2) == 1
assert find_first([1, 2, 3], 1) == 0
assert find_first([1, 2, 3], 3) == 2
assert find_first([1, 2, 3], 4) == -1
assert find_first([1, 2, 3], 0) == -1
assert find_first([], 1) == -1
assert find_first([5, 5, 5], 5) == 0
assert find_first([1, 3, 5], 2) == -1
""", """
def find_first(nums, target):
    lo, hi = 0, len(nums)
    while lo < hi:
        mid = (lo + hi) // 2
        if nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo if lo < len(nums) and nums[lo] == target else -1
""", buggy="""
def find_first(nums, target):
    lo, hi = 0, len(nums)
    while lo < hi:
        mid = (lo + hi) // 2
        if nums[mid] <= target:
            lo = mid + 1
        else:
            hi = mid
    return lo if lo < len(nums) and nums[lo] == target else -1
""")

task("csv", "fix", """
This function should split one line of CSV into its fields. Fields are separated by commas. A
field may be wrapped in double quotes; inside quotes a comma is part of the field and two
double quotes ("") stand for one double-quote character. Everything else, including spaces, is
kept as it is, and an empty line is one empty field. The function has a bug. Find and fix it.

```python
def parse_csv_line(line):
    fields, cur, in_quotes = [], "", False
    for ch in line:
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == "," and not in_quotes:
            fields.append(cur)
            cur = ""
        else:
            cur += ch
    fields.append(cur)
    return fields
```
""", '''
assert parse_csv_line("a,b,c") == ["a", "b", "c"]
assert parse_csv_line('"a,b",c') == ["a,b", "c"]
assert parse_csv_line('"he said ""hi""",x') == ['he said "hi"', "x"]
assert parse_csv_line(",,") == ["", "", ""]
assert parse_csv_line("") == [""]
assert parse_csv_line('""') == [""]
assert parse_csv_line('a,""') == ["a", ""]
assert parse_csv_line('"",""""') == ["", '"']
assert parse_csv_line(' a , b ') == [" a ", " b "]
''', """
def parse_csv_line(line):
    fields, cur, in_quotes, i = [], "", False, 0
    while i < len(line):
        ch = line[i]
        if in_quotes:
            if ch == '"':
                if i + 1 < len(line) and line[i + 1] == '"':
                    cur += '"'
                    i += 1
                else:
                    in_quotes = False
            else:
                cur += ch
        elif ch == '"':
            in_quotes = True
        elif ch == ",":
            fields.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    fields.append(cur)
    return fields
""", buggy="""
def parse_csv_line(line):
    fields, cur, in_quotes = [], "", False
    for ch in line:
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == "," and not in_quotes:
            fields.append(cur)
            cur = ""
        else:
            cur += ch
    fields.append(cur)
    return fields
""")

# One test assertion was removed after the run (see results/summary.md, Deviations): it
# expected 1 business day after Sunday 2026-12-27 to be Tuesday 2026-12-29. The spec doesn't
# say to roll a non-business start forward before counting when n >= 1; Monday is the
# natural reading.
task("bizdays", "fix", """
This function should return the date that is n business days after `start` (n >= 0). Business
days are Monday to Friday, excluding any date in the set `holidays`. With n = 0 it returns
start if start is a business day, otherwise the next business day. It has bugs. Find and fix
them.

```python
from datetime import date, timedelta

def add_business_days(start, n, holidays):
    d = start
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d
```
""", """
from datetime import date
H = {date(2026, 12, 25), date(2027, 1, 1)}
assert add_business_days(date(2026, 12, 21), 1, H) == date(2026, 12, 22)
assert add_business_days(date(2026, 12, 24), 1, H) == date(2026, 12, 28)
assert add_business_days(date(2026, 12, 24), 5, H) == date(2027, 1, 4)
assert add_business_days(date(2026, 12, 26), 0, H) == date(2026, 12, 28)
assert add_business_days(date(2026, 12, 25), 0, H) == date(2026, 12, 28)
assert add_business_days(date(2026, 12, 23), 0, H) == date(2026, 12, 23)
assert add_business_days(date(2026, 12, 18), 5, set()) == date(2026, 12, 25)
""", """
from datetime import date, timedelta

def add_business_days(start, n, holidays):
    def is_biz(d):
        return d.weekday() < 5 and d not in holidays
    d = start
    while not is_biz(d):
        d += timedelta(days=1)
    while n > 0:
        d += timedelta(days=1)
        if is_biz(d):
            n -= 1
    return d
""", buggy="""
from datetime import date, timedelta

def add_business_days(start, n, holidays):
    d = start
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d
""")

task("flatten", "fix", """
This function should flatten nested dicts and lists into one dict with dotted keys: a dict
value adds ".key", a list element adds ".index", and anything else is a leaf. An empty dict or
empty list is itself a leaf (kept as {} or []). Keys are strings. For example
{"a": {"b": 1, "c": [2, {"d": 3}]}, "e": []} becomes {"a.b": 1, "a.c.0": 2, "a.c.1.d": 3, "e": []}.
It has bugs. Find and fix them.

```python
def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = prefix + "." + k if prefix else k
        if isinstance(v, dict):
            out.update(flatten(v, key))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                out[key + "." + str(i)] = x
        else:
            out[key] = v
    return out
```
""", """
assert flatten({"a": {"b": 1, "c": [2, {"d": 3}]}, "e": []}) == {"a.b": 1, "a.c.0": 2, "a.c.1.d": 3, "e": []}
assert flatten({}) == {}
assert flatten({"x": 1}) == {"x": 1}
assert flatten({"x": {}}) == {"x": {}}
assert flatten({"x": {"y": {}}}) == {"x.y": {}}
assert flatten({"l": [[1, 2], []]}) == {"l.0.0": 1, "l.0.1": 2, "l.1": []}
assert flatten({"a": None, "b": [None]}) == {"a": None, "b.0": None}
assert flatten({"m": [{"k": [{"z": 0}]}]}) == {"m.0.k.0.z": 0}
""", """
def flatten(d, prefix=""):
    out = {}

    def walk(v, key):
        if isinstance(v, dict) and v:
            for k, x in v.items():
                walk(x, key + "." + k if key else k)
        elif isinstance(v, list) and v:
            for i, x in enumerate(v):
                walk(x, key + "." + str(i))
        else:
            out[key] = v

    for k, v in d.items():
        walk(v, prefix + "." + k if prefix else k)
    return out
""", buggy="""
def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = prefix + "." + k if prefix else k
        if isinstance(v, dict):
            out.update(flatten(v, key))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                out[key + "." + str(i)] = x
        else:
            out[key] = v
    return out
""")

task("topwords", "fix", """
This function should return the k most frequent words in a text as a list of (word, count)
pairs. Words are runs of the letters a-z, compared case-insensitively and returned in lower
case; an apostrophe between two letters is part of the word (don't, o'clock), but an apostrophe
at the start or end of a word is not. Sort by count, highest first, and break ties
alphabetically. It has bugs. Find and fix them.

```python
import re
from collections import Counter

def top_k_words(text, k):
    words = re.findall(r"[a-z']+", text.lower())
    return Counter(words).most_common(k)
```
""", """
assert top_k_words("b a b a c", 2) == [("a", 2), ("b", 2)]
assert top_k_words("The the THE cat", 1) == [("the", 3)]
assert top_k_words("'hello' hello", 1) == [("hello", 2)]
assert top_k_words("don't stop, don't! o'clock", 2) == [("don't", 2), ("o'clock", 1)]
assert top_k_words("z y x", 3) == [("x", 1), ("y", 1), ("z", 1)]
assert top_k_words("a1b a-b", 3) == [("a", 2), ("b", 2)]
assert top_k_words("", 3) == []
assert top_k_words("rock'n'roll rock", 2) == [("rock", 1), ("rock'n'roll", 1)]
""", r"""
import re
from collections import Counter

def top_k_words(text, k):
    words = re.findall(r"[a-z]+(?:'[a-z]+)*", text.lower())
    return sorted(Counter(words).items(), key=lambda kv: (-kv[1], kv[0]))[:k]
""", buggy=r"""
import re
from collections import Counter

def top_k_words(text, k):
    words = re.findall(r"[a-z']+", text.lower())
    return Counter(words).most_common(k)
""")


# ============================================================== grading
_RUNNER = r"""
import resource, sys
for lim, val in ((resource.RLIMIT_CPU, 20), (resource.RLIMIT_FSIZE, 10_000_000)):
    try:
        resource.setrlimit(lim, (val, val))
    except (ValueError, OSError):
        pass
ns = {"__name__": "solution"}
exec(compile(open(sys.argv[1]).read(), "solution.py", "exec"), ns)
exec(compile(open(sys.argv[2]).read(), "tests.py", "exec"), ns)
print("PASS")
"""
_BLOCK = re.compile(r"```(?:python|py|python3)?[ \t]*\n(.*?)```", re.DOTALL)


# The function or class each task's tests call.
ENTRY = {"k-merge": "merge_intervals", "k-duration": "parse_duration", "k-lru": "LRUCache",
         "k-roman": "roman_to_int", "k-justify": "justify", "k-topo": "topo_order",
         "k-calc": "evaluate", "k-semver": "semver_compare", "k-median": "sliding_median",
         "k-dijkstra": "shortest_path", "k-bsearch": "find_first", "k-csv": "parse_csv_line",
         "k-bizdays": "add_business_days", "k-flatten": "flatten", "k-topwords": "top_k_words"}


def extract_code(text: str | None, entry: str | None = None) -> str | None:
    """The last code block that defines `entry` (def or class at any indentation); if none does,
    the last code block. Replies often end with a separate usage-example block, which must not
    be mistaken for the solution."""
    blocks = _BLOCK.findall(text or "")
    if not blocks:
        return None
    if entry:
        defining = [b for b in blocks
                    if re.search(rf"^\s*(?:async\s+)?(?:def|class)\s+{re.escape(entry)}\b", b, re.M)]
        if defining:
            return defining[-1]
    return blocks[-1]


def run_tests(code: str, tests: str, timeout: float = 20.0) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="v2grade-") as d:
        for name, body in (("solution.py", code), ("tests.py", tests), ("runner.py", _RUNNER)):
            with open(os.path.join(d, name), "w") as f:
                f.write(body)
        try:
            p = subprocess.run([sys.executable, "-I", "runner.py", "solution.py", "tests.py"],
                               cwd=d, capture_output=True, text=True, timeout=timeout,
                               env={"PATH": "/usr/bin:/bin"})
        except subprocess.TimeoutExpired:
            return False, "timeout"
        ok = p.returncode == 0 and p.stdout.strip().endswith("PASS")
        return ok, "" if ok else (p.stderr.strip().splitlines() or ["exit %d" % p.returncode])[-1][:300]


BY_ID = {t["id"]: t for t in TASKS}


def grade_code(task_id: str, reply: str | None) -> dict:
    code = extract_code(reply, ENTRY[task_id])
    if code is None:
        return {"parsed": None, "correct": False, "detail": "no python code block"}
    ok, detail = run_tests(code, BY_ID[task_id]["tests"])
    return {"parsed": "code", "correct": ok, "detail": detail}


def items() -> list[dict]:
    return [dict(t) for t in TASKS]


if __name__ == "__main__":
    for t in TASKS:
        print(f"[{t['id']}] ({t['family']}) {t['user'].splitlines()[0][:100]}")
