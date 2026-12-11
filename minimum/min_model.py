# SPDX-License-Identifier: MIT
"""Build the minimum-coverage binary model and regenerate local inequalities."""

from collections import Counter, defaultdict
from itertools import combinations, product
from math import prod


def build(matrix, wide):
    """Return named variables, objective coefficients, Ax <= b and fixed cost.

    Rows of the input are tuples. A negative grade denotes an unknown. Profiles
    are indexed in order of first occurrence. Binary variables are zero-based,
    as are rows in the final sorted, deduplicated list of inequalities.
    """
    frequency = Counter(matrix)
    profiles = list(frequency)
    index, costs, inequalities = {}, [], set()

    def variable(key):
        if key not in index:
            index[key] = len(costs)
            costs.append(0)
        return index[key]

    def constrain(terms, constant=0):
        # Add sum(terms) + constant <= 0 unless the binary box already implies it.
        merged = Counter()
        for j, value in terms:
            merged[j] += value
        row = tuple(sorted((j, value) for j, value in merged.items() if value))
        if sum(max(0, value) for _, value in row) > -constant:
            inequalities.add((row, -constant))

    def bit(i, k, level):
        if profiles[i][k] >= 0 or not 1 <= level <= 5:
            raise ValueError("Invalid grade threshold")
        return variable(("grade", i, k, level if wide or k < 21 else 1))

    for i, profile in enumerate(profiles):
        for k, grade in enumerate(profile):
            if grade < 0:
                for t in range(1, 5):
                    constrain([(bit(i, k, t + 1), 1), (bit(i, k, t), -1)])

    def triggers(i, j, k):
        # Each expression is an integer constant plus a list of linear terms.
        # A positive expression is equivalent to a strict advantage at one pivot.
        x, y = profiles[i][k], profiles[j][k]
        if x < 0 <= y:
            return [] if y == 5 else [(0, ((bit(i, k, y + 1), 1),))]
        if y < 0 <= x:
            return [] if x == 0 else [(1, ((bit(j, k, x), -1),))]
        return [(0, ((bit(i, k, t), 1), (bit(j, k, t), -1))) for t in range(1, 6)]

    def adverse(i, j, k):
        # A one-sided indicator is sufficient. It can equal one only if j > i.
        if profiles[i][k] >= 0 or profiles[j][k] >= 0:
            signs = triggers(j, i, k)
            return signs[0] if signs else (0, ())
        flag = variable(("adverse", j, i, k))
        top = 5 if wide or k < 21 else 1
        for pivot in range(top + 1):
            # flag <= 1 + I[j >= pivot + 1] - I[i >= pivot].
            # I[i >= 0] = 1 and I[j >= top + 1] = 0.
            terms = [(flag, 1)]
            if pivot < top:
                terms.append((bit(j, k, pivot + 1), -1))
            if pivot:
                terms.append((bit(i, k, pivot), 1))
            constrain(terms, -1 if pivot else 0)
        return 0, ((flag, 1),)

    fixed = 0
    for a, b in combinations(range(len(profiles)), 2):
        multiplicity = frequency[profiles[a]] * frequency[profiles[b]]
        for i, j in ((a, b), (b, a)):
            coords = list(zip(profiles[i], profiles[j]))
            if any(0 <= x < y for x, y in coords):
                continue
            positive = any(x > y >= 0 for x, y in coords)
            opposing, constant, signs = Counter(), 0, set()
            for k, (x, y) in enumerate(coords):
                if min(x, y) >= 0:
                    continue
                d, terms = adverse(i, j, k)
                constant += d
                for col, v in terms:
                    opposing[col] += v
                if not positive:
                    signs.update(triggers(i, j, k))
            witnesses = ((1, ()),) if positive else tuple(sorted(signs))
            if not witnesses:
                continue
            if positive and not opposing and not constant:
                fixed += multiplicity
                continue
            spec = (constant, tuple(sorted(opposing.items())), witnesses)
            cost = variable(("cost", spec))
            costs[cost] += multiplicity
            # Every positive witness forces the cost to one absent opposition.
            penalty = [(col, -v) for col, v in opposing.items()]
            for d, terms in witnesses:
                constrain([(cost, -1)] + penalty + list(terms), d - constant)
    return index, costs, sorted(inequalities), fixed


def local_cuts(index, costs, wide):
    """Enumerate exact local minimum costs for small single-profile groups."""
    names = {i: key for key, i in index.items()}
    groups = defaultdict(list)
    inputs = {}
    for j, weight in enumerate(costs):
        if weight == 0:
            continue
        _, (_, adverse, signs) = names[j]
        bits = {i for i, _ in adverse} | {i for _, terms in signs for i, _ in terms}
        if all(names[i][0] == "grade" for i in bits):
            rows = {names[i][1] for i in bits}
            if len(rows) == 1:
                groups[rows.pop()].append(j)
                inputs[j] = bits

    def contribution(j, x):
        _, (constant, adverse, signs) = names[j]
        if constant + sum(x[i] * v for i, v in adverse):
            return 0
        if any(d + sum(x[i] * v for i, v in terms) > 0 for d, terms in signs):
            return costs[j]
        return 0

    cuts = []
    for cols in groups.values():
        positions = defaultdict(dict)
        for i in set().union(*(inputs[j] for j in cols)):
            _, _, k, threshold = names[i]
            positions[k][threshold] = i
        domains = []
        for k, mapping in sorted(positions.items()):
            grades = range(6) if wide or k < 21 else (0, 5)
            domains.append(sorted({
                tuple((i, int(g >= t)) for t, i in sorted(mapping.items()))
                for g in grades
            }))
        # Skipping costly groups only omits optional strengthening inequalities.
        if prod(map(len, domains)) > 15000:
            continue
        lower = sum(costs[j] for j in cols)
        for assignment in product(*domains):
            x = dict(item for seq in assignment for item in seq)
            lower = min(lower, sum(contribution(j, x) for j in cols))
            if lower == 0:
                break
        if lower > 0:
            cuts.append([cols, lower])
    return cuts
