"""Generated, fully graded algorithm catalog for the eight-hour final exam."""

from __future__ import annotations

import heapq
from bisect import bisect_left
from collections import Counter, deque
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

from .models import Exercise


Solver = Callable[[list[str]], str]
CaseFactory = Callable[[int], list[list[str]]]


@dataclass(frozen=True)
class FinalTemplate:
    slug: str
    title: str
    category: str
    usage: str
    description: str
    solver: Solver
    cases: CaseFactory


def _csv_ints(text: str) -> list[int]:
    return [] if not text else [int(value) for value in text.split(",")]


def _scale(level: int) -> int:
    return {3: 18, 4: 32, 5: 52, 6: 80}[level]


def _balanced_span(args: list[str]) -> str:
    text = args[0]
    stack = [-1]
    best = 0
    for index, char in enumerate(text):
        if char == "(":
            stack.append(index)
        else:
            stack.pop()
            if not stack:
                stack.append(index)
            else:
                best = max(best, index - stack[-1])
    return str(best)


def _minimum_window(args: list[str]) -> str:
    text, needle = args
    if not needle:
        return "0"
    needed = Counter(needle)
    have: Counter[str] = Counter()
    missing = len(needle)
    left = 0
    best = len(text) + 1
    for right, char in enumerate(text):
        have[char] += 1
        if have[char] <= needed[char]:
            missing -= 1
        while missing == 0:
            best = min(best, right - left + 1)
            outgoing = text[left]
            have[outgoing] -= 1
            if have[outgoing] < needed[outgoing]:
                missing += 1
            left += 1
    return str(0 if best > len(text) else best)


def _pattern_count(args: list[str]) -> str:
    text, pattern = args
    if not pattern:
        return "0"
    count = 0
    start = 0
    while True:
        found = text.find(pattern, start)
        if found < 0:
            return str(count)
        count += 1
        start = found + 1


def _shortest_period(args: list[str]) -> str:
    text = args[0]
    for size in range(1, len(text) + 1):
        if len(text) % size == 0 and text == text[:size] * (len(text) // size):
            return str(size)
    return str(len(text))


def _palindrome_cuts(args: list[str]) -> str:
    text = args[0]
    if not text:
        return "0"
    size = len(text)
    palindrome = [[False] * size for _ in range(size)]
    cuts = list(range(size))
    for end in range(size):
        for start in range(end + 1):
            if text[start] == text[end] and (
                end - start < 2 or palindrome[start + 1][end - 1]
            ):
                palindrome[start][end] = True
                cuts[end] = 0 if start == 0 else min(cuts[end], cuts[start - 1] + 1)
    return str(cuts[-1])


def _edit_distance(args: list[str]) -> str:
    first, second = args
    previous = list(range(len(second) + 1))
    for row, left in enumerate(first, start=1):
        current = [row]
        for column, right in enumerate(second, start=1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[column] + 1,
                    previous[column - 1] + (left != right),
                )
            )
        previous = current
    return str(previous[-1])


def _lcs_length(args: list[str]) -> str:
    first, second = args
    previous = [0] * (len(second) + 1)
    for left in first:
        current = [0]
        for column, right in enumerate(second, start=1):
            current.append(
                previous[column - 1] + 1
                if left == right
                else max(previous[column], current[-1])
            )
        previous = current
    return str(previous[-1])


def _interleaving(args: list[str]) -> str:
    first, second, merged = args
    if len(first) + len(second) != len(merged):
        return "0"
    possible = [False] * (len(second) + 1)
    possible[0] = True
    for left_index in range(len(first) + 1):
        for right_index in range(len(second) + 1):
            if left_index == right_index == 0:
                continue
            position = left_index + right_index - 1
            possible[right_index] = (
                left_index > 0
                and possible[right_index]
                and first[left_index - 1] == merged[position]
            ) or (
                right_index > 0
                and possible[right_index - 1]
                and second[right_index - 1] == merged[position]
            )
    return "1" if possible[-1] else "0"


def _wildcard_match(args: list[str]) -> str:
    text, pattern = args
    previous = [True] + [False] * len(text)
    for token in pattern:
        current = [previous[0] if token == "*" else False]
        for index, char in enumerate(text, start=1):
            if token == "*":
                current.append(current[-1] or previous[index])
            else:
                current.append(previous[index - 1] and token in {"?", char})
        previous = current
    return "1" if previous[-1] else "0"


def _run_length_index(args: list[str]) -> str:
    encoded, raw_index = args
    target = int(raw_index)
    position = 0
    index = 0
    while index < len(encoded):
        char = encoded[index]
        index += 1
        start = index
        while index < len(encoded) and encoded[index].isdigit():
            index += 1
        count = int(encoded[start:index])
        if position + count > target:
            return char
        position += count
    return "?"


def _bigint_mod(args: list[str]) -> str:
    digits, raw_divisor = args
    divisor = int(raw_divisor)
    value = 0
    for digit in digits:
        value = (value * 10 + ord(digit) - ord("0")) % divisor
    return str(value)


def _bigint_compare(args: list[str]) -> str:
    first, second = (value.lstrip("0") or "0" for value in args)
    if len(first) != len(second):
        return "-1" if len(first) < len(second) else "1"
    return "-1" if first < second else "1" if first > second else "0"


def _postfix_eval(args: list[str]) -> str:
    stack: list[int] = []
    for token in args[0].split(","):
        if token not in {"+", "-", "*", "/"}:
            stack.append(int(token))
            continue
        right = stack.pop()
        left = stack.pop()
        if token == "+":
            stack.append(left + right)
        elif token == "-":
            stack.append(left - right)
        elif token == "*":
            stack.append(left * right)
        else:
            stack.append(abs(left) // abs(right) * (-1 if (left < 0) != (right < 0) else 1))
    return str(stack[-1])


def _next_permutation(args: list[str]) -> str:
    values = list(args[0])
    pivot = len(values) - 2
    while pivot >= 0 and values[pivot] >= values[pivot + 1]:
        pivot -= 1
    if pivot < 0:
        return "none"
    swap = len(values) - 1
    while values[swap] <= values[pivot]:
        swap -= 1
    values[pivot], values[swap] = values[swap], values[pivot]
    values[pivot + 1 :] = reversed(values[pivot + 1 :])
    return "".join(values)


def _lis_length(args: list[str]) -> str:
    tails: list[int] = []
    for value in _csv_ints(args[0]):
        index = bisect_left(tails, value)
        if index == len(tails):
            tails.append(value)
        else:
            tails[index] = value
    return str(len(tails))


def _circular_subarray(args: list[str]) -> str:
    values = _csv_ints(args[0])
    best = current_max = values[0]
    worst = current_min = values[0]
    for value in values[1:]:
        current_max = max(value, current_max + value)
        best = max(best, current_max)
        current_min = min(value, current_min + value)
        worst = min(worst, current_min)
    return str(best if best < 0 else max(best, sum(values) - worst))


def _subset_sum(args: list[str]) -> str:
    values = _csv_ints(args[0])
    target = int(args[1])
    possible = {0}
    for value in values:
        possible |= {total + value for total in possible if total + value <= target}
    return "1" if target in possible else "0"


def _coin_change(args: list[str]) -> str:
    coins = _csv_ints(args[0])
    amount = int(args[1])
    unreachable = amount + 1
    best = [0] + [unreachable] * amount
    for total in range(1, amount + 1):
        for coin in coins:
            if coin <= total:
                best[total] = min(best[total], best[total - coin] + 1)
    return str(-1 if best[amount] == unreachable else best[amount])


def _knapsack(args: list[str]) -> str:
    weights = _csv_ints(args[0])
    values = _csv_ints(args[1])
    capacity = int(args[2])
    best = [0] * (capacity + 1)
    for weight, value in zip(weights, values):
        for current in range(capacity, weight - 1, -1):
            best[current] = max(best[current], best[current - weight] + value)
    return str(best[capacity])


def _interval_union(args: list[str]) -> str:
    intervals = sorted(
        (int(start), int(end))
        for start, end in (part.split(":") for part in args[0].split(","))
    )
    total = 0
    left, right = intervals[0]
    for start, end in intervals[1:]:
        if start > right:
            total += right - left
            left, right = start, end
        else:
            right = max(right, end)
    return str(total + right - left)


def _histogram_area(args: list[str]) -> str:
    heights = _csv_ints(args[0]) + [0]
    stack: list[int] = []
    best = 0
    for index, height in enumerate(heights):
        while stack and heights[stack[-1]] > height:
            top = stack.pop()
            width = index if not stack else index - stack[-1] - 1
            best = max(best, heights[top] * width)
        stack.append(index)
    return str(best)


def _sliding_checksum(args: list[str]) -> str:
    values = _csv_ints(args[0])
    width = int(args[1])
    queue: deque[int] = deque()
    total = 0
    for index, value in enumerate(values):
        while queue and queue[0] <= index - width:
            queue.popleft()
        while queue and values[queue[-1]] <= value:
            queue.pop()
        queue.append(index)
        if index + 1 >= width:
            total += values[queue[0]]
    return str(total)


def _grid(args: list[str]) -> list[str]:
    return args[0].split("/")


def _grid_paths(args: list[str]) -> str:
    grid = _grid(args)
    ways = [0] * len(grid[0])
    ways[0] = 1
    for row in grid:
        for column, cell in enumerate(row):
            if cell == "#":
                ways[column] = 0
            elif column:
                ways[column] = (ways[column] + ways[column - 1]) % 1_000_000_007
    return str(ways[-1])


def _island_count(args: list[str]) -> str:
    grid = [list(row) for row in _grid(args)]
    count = 0
    for row in range(len(grid)):
        for column in range(len(grid[0])):
            if grid[row][column] != "1":
                continue
            count += 1
            queue = [(row, column)]
            grid[row][column] = "0"
            while queue:
                current_row, current_column = queue.pop()
                for row_delta, column_delta in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    next_row = current_row + row_delta
                    next_column = current_column + column_delta
                    if (
                        0 <= next_row < len(grid)
                        and 0 <= next_column < len(grid[0])
                        and grid[next_row][next_column] == "1"
                    ):
                        grid[next_row][next_column] = "0"
                        queue.append((next_row, next_column))
    return str(count)


def _maze_shortest(args: list[str]) -> str:
    grid = _grid(args)
    start = end = (-1, -1)
    for row, line in enumerate(grid):
        for column, cell in enumerate(line):
            if cell == "S":
                start = (row, column)
            elif cell == "E":
                end = (row, column)
    queue = deque([(start[0], start[1], 0)])
    seen = {start}
    while queue:
        row, column, distance = queue.popleft()
        if (row, column) == end:
            return str(distance)
        for row_delta, column_delta in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            next_position = (row + row_delta, column + column_delta)
            next_row, next_column = next_position
            if (
                0 <= next_row < len(grid)
                and 0 <= next_column < len(grid[0])
                and grid[next_row][next_column] != "#"
                and next_position not in seen
            ):
                seen.add(next_position)
                queue.append((next_row, next_column, distance + 1))
    return "-1"


def _topological_order(args: list[str]) -> str:
    size = int(args[0])
    edges = [] if not args[1] else [part.split(":") for part in args[1].split(",")]
    graph = [[] for _ in range(size)]
    indegree = [0] * size
    for raw_left, raw_right in edges:
        left, right = int(raw_left), int(raw_right)
        graph[left].append(right)
        indegree[right] += 1
    ready = [node for node, degree in enumerate(indegree) if degree == 0]
    heapq.heapify(ready)
    order: list[int] = []
    while ready:
        node = heapq.heappop(ready)
        order.append(node)
        for neighbor in graph[node]:
            indegree[neighbor] -= 1
            if indegree[neighbor] == 0:
                heapq.heappush(ready, neighbor)
    return "cycle" if len(order) != size else ",".join(map(str, order))


def _dijkstra(args: list[str]) -> str:
    size = int(args[0])
    raw_edges = [] if not args[1] else args[1].split(",")
    source, target = int(args[2]), int(args[3])
    graph: list[list[tuple[int, int]]] = [[] for _ in range(size)]
    for edge in raw_edges:
        raw_left, raw_right, raw_weight = edge.split(":")
        graph[int(raw_left)].append((int(raw_right), int(raw_weight)))
    distances = [10**30] * size
    distances[source] = 0
    queue = [(0, source)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance != distances[node]:
            continue
        for neighbor, weight in graph[node]:
            candidate = distance + weight
            if candidate < distances[neighbor]:
                distances[neighbor] = candidate
                heapq.heappush(queue, (candidate, neighbor))
    return str(-1 if distances[target] == 10**30 else distances[target])


def _cases_balanced(level: int) -> list[list[str]]:
    return [["(()())())(()"], [")()())"], ["()()(()())"], ["((("], ["(" * _scale(level) + ")" * _scale(level)]]


def _cases_min_window(level: int) -> list[list[str]]:
    return [["ADOBECODEBANC", "ABC"], ["aaaaab", "aab"], ["abc", "zz"], ["cabbaac", "aba"], ["x" * _scale(level) + "abc", "cba"]]


def _cases_pattern(level: int) -> list[list[str]]:
    return [["aaaaa", "aa"], ["abcabcab", "abc"], ["short", "longpattern"], ["xyzxyzxyz", "yzx"], ["ab" * _scale(level), "abab"]]


def _cases_period(level: int) -> list[list[str]]:
    return [["abababab"], ["abcab"], ["x"], ["aaaaaaaaaaaa"], ["xyz" * _scale(level)]]


def _cases_pal_cuts(level: int) -> list[list[str]]:
    return [["aab"], ["racecarannakayak"], ["z"], ["abcdef"], ["ab" * _scale(level) + "a"]]


def _cases_two_strings(level: int) -> list[list[str]]:
    return [["kitten", "sitting"], ["algorithm", "logarithm"], ["", "abc"], ["same", "same"], ["ab" * _scale(level), "ba" * _scale(level)]]


def _cases_lcs(level: int) -> list[list[str]]:
    return [["AGGTAB", "GXTXAYB"], ["abc", "def"], ["", "anything"], ["subsequence", "sueq"], ["abc" * _scale(level), "bac" * _scale(level)]]


def _cases_interleave(level: int) -> list[list[str]]:
    return [["aab", "axy", "aaxaby"], ["abc", "def", "abdfec"], ["", "abc", "abc"], ["a", "b", "abc"], ["a" * _scale(level), "b" * _scale(level), "ab" * _scale(level)]]


def _cases_wildcard(level: int) -> list[list[str]]:
    return [["adceb", "*a*b"], ["acdcb", "a*c?b"], ["", "*"], ["literal", "literal"], ["ab" * _scale(level), "*a?*b"]]


def _cases_rle(level: int) -> list[list[str]]:
    return [["a3b2c4", "5"], ["z1000000y2", "999999"], ["q1", "0"], ["a2b2", "9"], [f"a{_scale(level)}b{_scale(level) * 3}", str(_scale(level) * 2)]]


def _cases_mod(level: int) -> list[list[str]]:
    return [["12345678901234567890", "97"], ["0", "13"], ["999999", "9"], ["42", "1000"], ["9876543210" * _scale(level), "1000003"]]


def _cases_compare(level: int) -> list[list[str]]:
    return [["000123", "123"], ["999999999999", "1000000000000"], ["42", "7"], ["000", "0"], ["9" * _scale(level), "8" * _scale(level)]]


def _cases_postfix(level: int) -> list[list[str]]:
    chain = ",".join(["1", "2", "+"] + ["3", "+"] * _scale(level))
    return [["5,1,2,+,4,*,+,3,-"], ["-7,3,/"], ["42"], ["8,3,-,2,*"], [chain]]


def _cases_permutation(level: int) -> list[list[str]]:
    size = min(9, 4 + level)
    return [["218765"], ["987654"], ["115"], ["10200"], ["".join(str(index) for index in range(size))]]


def _cases_lis(level: int) -> list[list[str]]:
    stress = ",".join(str((index * 37) % 101) for index in range(_scale(level) * 3))
    return [["10,9,2,5,3,7,101,18"], ["7,7,7,7"], ["5,4,3,2,1"], ["-4,-3,-2,-1"], [stress]]


def _cases_circular(level: int) -> list[list[str]]:
    stress = ",".join(str((index % 9) - 4) for index in range(_scale(level) * 3))
    return [["5,-3,5"], ["-3,-2,-5"], ["0"], ["8,-1,-1,8"], [stress]]


def _cases_subset(level: int) -> list[list[str]]:
    values = ",".join(str(index % 17 + 1) for index in range(_scale(level)))
    return [["3,34,4,12,5,2", "9"], ["3,34,4,12,5,2", "30"], ["", "0"], ["5,10,12", "17"], [values, str(_scale(level) * 4)]]


def _cases_coin(level: int) -> list[list[str]]:
    return [["1,3,4", "6"], ["5,7", "1"], ["2,5", "0"], ["9", "81"], ["1,7,23,41", str(_scale(level) * 37)]]


def _cases_knapsack(level: int) -> list[list[str]]:
    size = _scale(level)
    weights = ",".join(str(index % 9 + 1) for index in range(size))
    values = ",".join(str((index * 7) % 23 + 1) for index in range(size))
    return [["10,20,30", "60,100,120", "50"], ["2,3,4", "4,5,6", "1"], ["1", "99", "0"], ["5,5,5", "2,8,7", "10"], [weights, values, str(size * 2)]]


def _cases_intervals(level: int) -> list[list[str]]:
    stress = ",".join(f"{index * 2}:{index * 2 + 3}" for index in range(_scale(level)))
    return [["1:5,3:7,10:12"], ["0:1,1:2,2:3"], ["-5:5,-2:2"], ["1:100,20:30,40:50"], [stress]]


def _cases_histogram(level: int) -> list[list[str]]:
    stress = ",".join(str(index % 13 + 1) for index in range(_scale(level) * 3))
    return [["2,1,5,6,2,3"], ["2,4"], ["0,0,0"], ["5,4,3,2,1"], [stress]]


def _cases_sliding(level: int) -> list[list[str]]:
    values = ",".join(str((index * 19) % 71 - 20) for index in range(_scale(level) * 3))
    return [["1,3,-1,-3,5,3,6,7", "3"], ["9,8,7", "1"], ["-5,-2,-9", "3"], ["4,4,4,4", "2"], [values, str(level + 2)]]


def _cases_paths(level: int) -> list[list[str]]:
    size = min(12, level + 5)
    open_grid = "/".join(["." * size] * size)
    return [[".../.#./..."], [".#/##"], ["."], ["#./.."], [open_grid]]


def _cases_islands(level: int) -> list[list[str]]:
    size = level + 5
    checker = "/".join(
        "".join("1" if (row + column) % 2 == 0 else "0" for column in range(size))
        for row in range(size)
    )
    return [["11000/11000/00100/00011"], ["000/000"], ["111/111"], ["10/01"], [checker]]


def _cases_maze(level: int) -> list[list[str]]:
    size = level + 5
    open_maze = "/".join(
        ["S" + "." * (size - 1)]
        + ["." * size] * (size - 2)
        + ["." * (size - 1) + "E"]
    )
    return [["S../##./..E"], ["S#E/###/..."], ["SE"], ["S.../...E"], [open_maze]]


def _cases_topological(level: int) -> list[list[str]]:
    size = level + 5
    chain = ",".join(f"{index}:{index + 1}" for index in range(size - 1))
    return [["6", "5:2,5:0,4:0,4:1,2:3,3:1"], ["3", "0:1,1:2,2:0"], ["4", ""], ["4", "0:2,1:2"], [str(size), chain]]


def _cases_dijkstra(level: int) -> list[list[str]]:
    size = level + 6
    edges = ",".join(
        [f"{index}:{index + 1}:{(index * 7) % 9 + 1}" for index in range(size - 1)]
        + [f"{index}:{index + 2}:20" for index in range(size - 2)]
    )
    return [["5", "0:1:10,0:2:3,2:1:1,1:3:2,2:3:8,3:4:7", "0", "4"], ["3", "0:1:1", "1", "2"], ["1", "", "0", "0"], ["3", "0:1:9,0:1:2,1:2:3", "0", "2"], [str(size), edges, "0", str(size - 1)]]


TEMPLATES = (
    FinalTemplate("balanced_span", "Longest balanced span", "strings", "STRING", "Print the length of the longest contiguous, correctly balanced parentheses substring.", _balanced_span, _cases_balanced),
    FinalTemplate("minimum_window", "Minimum covering window", "strings", "TEXT NEEDLE", "Print the length of the shortest TEXT window containing every NEEDLE character with multiplicity, or 0.", _minimum_window, _cases_min_window),
    FinalTemplate("pattern_count", "Overlapping pattern count", "strings", "TEXT PATTERN", "Print the number of PATTERN occurrences in TEXT. Overlapping matches count.", _pattern_count, _cases_pattern),
    FinalTemplate("shortest_period", "Shortest exact period", "strings", "STRING", "Print the length of the shortest non-empty block whose repetitions equal STRING exactly.", _shortest_period, _cases_period),
    FinalTemplate("palindrome_cuts", "Minimum palindrome cuts", "strings", "STRING", "Print the minimum cuts needed to partition STRING into palindromes.", _palindrome_cuts, _cases_pal_cuts),
    FinalTemplate("edit_distance", "Levenshtein distance", "strings", "FIRST SECOND", "Print the minimum single-character insertions, deletions, and substitutions transforming FIRST into SECOND.", _edit_distance, _cases_two_strings),
    FinalTemplate("lcs_length", "Longest common subsequence", "strings", "FIRST SECOND", "Print the length of a longest, not necessarily contiguous, common subsequence.", _lcs_length, _cases_lcs),
    FinalTemplate("interleaving", "String interleaving", "strings", "FIRST SECOND MERGED", "Print 1 iff MERGED uses every character of FIRST and SECOND while preserving each source order; otherwise 0.", _interleaving, _cases_interleave),
    FinalTemplate("wildcard_match", "Full wildcard match", "strings", "TEXT PATTERN", "Print 1 iff PATTERN matches all of TEXT. '?' matches one character and '*' matches any sequence.", _wildcard_match, _cases_wildcard),
    FinalTemplate("run_length_index", "Compressed random access", "strings", "ENCODED INDEX", "ENCODED is letter/count pairs such as a3b12. Print the zero-based decoded character at INDEX without expanding the string, or ?.", _run_length_index, _cases_rle),
    FinalTemplate("bigint_mod", "Streaming big-integer modulo", "numbers", "DECIMAL DIVISOR", "DECIMAL may not fit any integer type. Print its remainder modulo positive DIVISOR.", _bigint_mod, _cases_mod),
    FinalTemplate("bigint_compare", "Canonical big-integer comparison", "numbers", "FIRST SECOND", "Compare unsigned decimal integers of arbitrary length after ignoring leading zeroes; print -1, 0, or 1.", _bigint_compare, _cases_compare),
    FinalTemplate("postfix_eval", "Postfix machine", "numbers", "TOKENS", "Evaluate a valid comma-separated postfix expression with signed integers and +,-,*,/. Division truncates toward zero.", _postfix_eval, _cases_postfix),
    FinalTemplate("next_permutation", "Next lexicographic permutation", "numbers", "DIGITS", "Print the next lexicographically greater permutation of DIGITS, preserving duplicates, or 'none'.", _next_permutation, _cases_permutation),
    FinalTemplate("lis_length", "Strict LIS length", "sequences", "CSV", "Print the length of the longest strictly increasing subsequence of comma-separated signed integers.", _lis_length, _cases_lis),
    FinalTemplate("circular_subarray", "Maximum circular subarray", "sequences", "CSV", "Print the maximum non-empty contiguous subarray sum when the array wraps from end to start.", _circular_subarray, _cases_circular),
    FinalTemplate("interval_union", "Interval union measure", "sequences", "INTERVALS", "For comma-separated half-open START:END intervals, print the total length covered by their union.", _interval_union, _cases_intervals),
    FinalTemplate("histogram_area", "Largest histogram rectangle", "sequences", "CSV", "Print the largest rectangle area beneath the non-negative histogram heights.", _histogram_area, _cases_histogram),
    FinalTemplate("sliding_checksum", "Sliding maximum checksum", "sequences", "CSV WIDTH", "For every contiguous window of WIDTH values, find its maximum and print the sum of all maxima.", _sliding_checksum, _cases_sliding),
    FinalTemplate("subset_sum", "Exact subset sum", "optimization", "CSV TARGET", "Print 1 iff a subset of the non-negative values sums exactly to TARGET; otherwise 0. Each item is usable once.", _subset_sum, _cases_subset),
    FinalTemplate("coin_change", "Minimum coin change", "optimization", "COINS AMOUNT", "Print the minimum coins needed to make AMOUNT with unlimited positive denominations, or -1.", _coin_change, _cases_coin),
    FinalTemplate("knapsack", "Zero-one knapsack", "optimization", "WEIGHTS VALUES CAPACITY", "Print the maximum value fitting CAPACITY. Corresponding comma-separated weights and values are usable once.", _knapsack, _cases_knapsack),
    FinalTemplate("grid_paths", "Obstacle grid paths", "grids", "GRID", "Rows are separated by '/'; '.' is open and '#' blocked. Print right/down paths from top-left to bottom-right modulo 1000000007.", _grid_paths, _cases_paths),
    FinalTemplate("island_count", "Four-way island count", "grids", "GRID", "Rows are separated by '/'. Print the number of 4-directionally connected components of '1' cells.", _island_count, _cases_islands),
    FinalTemplate("maze_shortest", "Shortest maze route", "grids", "GRID", "Rows are separated by '/'. Print the shortest 4-way distance from S to E through non-# cells, or -1.", _maze_shortest, _cases_maze),
    FinalTemplate("topological_order", "Lexicographic topological order", "graphs", "N EDGES", "Vertices are 0..N-1 and directed edges are U:V pairs. Print the lexicographically smallest comma-separated topological order, or 'cycle'.", _topological_order, _cases_topological),
    FinalTemplate("dijkstra", "Directed shortest path", "graphs", "N EDGES SOURCE TARGET", "Edges are U:V:W with non-negative weights. Print the shortest directed distance from SOURCE to TARGET, or -1.", _dijkstra, _cases_dijkstra),
)


TEMPLATE_BY_SLUG = {template.slug: template for template in TEMPLATES}

FUNCTION_PROFILES = (
    ("write",),
    ("write", "malloc", "free"),
    ("write", "atoi"),
    ("write", "printf"),
    ("write", "atoi", "printf"),
    ("write", "atoi", "printf", "malloc", "free"),
    ("write", "exit"),
)


def final_allowed_functions(slug: str, level: int) -> list[str]:
    """Assign a stable profile drawn only from the original catalog palette."""
    template_index = next(
        index for index, template in enumerate(TEMPLATES) if template.slug == slug
    )
    profile_index = (template_index + (level - 3) * 2) % len(FUNCTION_PROFILES)
    return list(FUNCTION_PROFILES[profile_index])


def _exercise_id(slug: str, level: int) -> str:
    return f"final_{slug}_l{level}"


def final_exercises() -> list[Exercise]:
    exercises: list[Exercise] = []
    for level in range(3, 7):
        for template in TEMPLATES:
            exercise_id = _exercise_id(template.slug, level)
            allowed_functions = final_allowed_functions(template.slug, level)
            exercises.append(
                Exercise(
                    id=exercise_id,
                    level=level,
                    assignment_name=exercise_id,
                    expected_files=[f"{exercise_id}.c"],
                    allowed_functions=allowed_functions,
                    type="program",
                    subject_file=f"{exercise_id}.txt",
                    timeout_seconds=2.0,
                    memory_limit_mb=64,
                    requires_malloc="malloc" in allowed_functions,
                    test_module=exercise_id,
                    gradable=True,
                    exam_format="final",
                    family=template.slug,
                    category=template.category,
                )
            )
    return exercises


def _template_and_level(exercise_id: str) -> tuple[FinalTemplate, int]:
    if not exercise_id.startswith("final_") or "_l" not in exercise_id:
        raise KeyError(exercise_id)
    raw_slug, raw_level = exercise_id.removeprefix("final_").rsplit("_l", 1)
    template = TEMPLATE_BY_SLUG.get(raw_slug)
    level = int(raw_level)
    if template is None or level not in {3, 4, 5, 6}:
        raise KeyError(exercise_id)
    return template, level


def is_final_exercise(exercise_id: str) -> bool:
    try:
        _template_and_level(exercise_id)
    except (KeyError, ValueError):
        return False
    return True


@lru_cache(maxsize=None)
def final_program_tests(exercise_id: str) -> tuple[tuple[list[str], bytes], ...]:
    template, level = _template_and_level(exercise_id)
    tests: list[tuple[list[str], bytes]] = [([], b"\n")]
    for arguments in template.cases(level):
        tests.append((arguments, (template.solver(arguments) + "\n").encode()))
    return tuple(tests)


def final_test_labels(exercise_id: str) -> list[str]:
    _template_and_level(exercise_id)
    return [
        "invalid argument count",
        "core case",
        "edge case",
        "boundary case",
        "adversarial case",
        "pressure case",
    ]


def final_subject(exercise_id: str) -> str:
    template, level = _template_and_level(exercise_id)
    example_args = template.cases(level)[0]
    example_output = template.solver(example_args)
    limits = {3: "moderate", 4: "large", 5: "very large", 6: "adversarial"}
    points = {3: 4, 4: 5, 5: 5, 6: 6}[level]
    allowed_functions = final_allowed_functions(template.slug, level)
    allocation_rule = (
        "Malloc and free are allowed for this variant. Release any memory you "
        "allocate before exiting."
        if "malloc" in allowed_functions
        else "Malloc is not allowed for this variant."
    )
    return f"""Assignment: {exercise_id}
Final difficulty: Level {level}
Category: {template.category}
Points: {points}
Expected file: {exercise_id}.c
Allowed functions: {', '.join(allowed_functions)}

{template.title}

{template.description}

Invocation
----------
./{exercise_id} {template.usage}

Print the exact answer followed by a newline. If the argument count is wrong,
print only a newline. Inputs are syntactically valid unless stated otherwise.

Pressure constraints
--------------------
This Level {level} variant includes {limits[level]} hidden cases. Solutions that
recompute every range, enumerate all subsets blindly, expand compressed input,
or rely on exponential recursion may exceed the time limit. You may define any
number of helper functions, but only the listed external functions are allowed.
{allocation_rule}

Example
-------
Arguments: {' '.join(example_args)}
Output: {example_output}
"""
