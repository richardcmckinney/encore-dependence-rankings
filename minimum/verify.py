# SPDX-License-Identifier: MIT
"""Verify both exact minimum counts and the three-activity health example."""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import ceil
from pathlib import Path

from min_model import build, local_cuts

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parent / "data" / "encore_dependency_raw.csv"
SHA256 = "1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9"
GRADES = ("N/A", "VL", "L", "M", "H", "VH")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source(path):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == SHA256, "Expected the original September 2025 CSV bytes")
    header, *rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    require(len(rows) == 271 and all(len(r) == 31 for r in rows), "Unexpected matrix dimensions")
    require(header[29].strip() == "Education, scientific and research services", "Unexpected column")
    require([r[0] for r in rows[246:249]] == ["Q_86_861", "Q_86_862", "Q_86_869"], "Unexpected health rows")
    return [tuple(-1 if v == "ND" else GRADES.index(v) for v in r[6:]) for r in rows]


def complete(matrix, nd, wide):
    """Apply only the supplied hypothetical ND choices, in CSV order."""
    require(isinstance(nd, str) and len(nd) == 363, "Expected 363 ND grades")
    out = [list(row) for row in matrix]
    used = 0
    for row in out:
        for k, value in enumerate(row):
            if value == -1:
                domain = "012345" if wide or k < 21 else "05"
                require(used < len(nd) and nd[used] in domain, "Illegal ND grade")
                row[k] = int(nd[used])
                used += 1
    require(used == len(nd), "Missing or surplus ND assignments")
    return out


def lower_bound(costs, constraints, multipliers):
    """Sum integer ceilings of exact dual lower bounds on disjoint blocks."""
    parents = list(range(len(costs)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    residual = list(map(Fraction, costs))
    constants = []
    for row, numerator, denominator in multipliers:
        require(all(type(n) is int for n in (row, numerator, denominator)), "Non-integer proof entry")
        require(0 <= row < len(constraints) and numerator >= 0 and denominator > 0, "Invalid multiplier")
        if numerator == 0:
            continue
        weight = Fraction(numerator, denominator)
        terms, rhs = constraints[row]
        require(bool(terms), "Unexpected constant inequality")
        first = terms[0][0]
        for j, coeff in terms:
            parents[root(j)] = root(first)
            residual[j] += weight * coeff
        constants.append((first, -weight * rhs))
    blocks = Counter()
    for j, value in constants:
        blocks[root(j)] += value
    for j, value in enumerate(residual):
        blocks[root(j)] += min(0, value)
    return sum(ceil(b) for b in blocks.values())


def compare(left, right):
    higher = any(x > y for x, y in zip(left, right))
    lower = any(x < y for x, y in zip(left, right))
    if higher and lower:
        return "trade-off"
    return "first" if higher else "second" if lower else "tie"


def health_example(matrix, witness):
    """Verify all six counterfactuals and a one-cell exchange at the primary floor."""
    require(matrix[247][23] == -1 and witness[247][23] == 0, "Unexpected health input")
    require(sum(r.count(-1) for r in matrix[246:249]) == 1, "Expected exactly one health ND")
    hospital, practice, other = witness[246:249]
    changed = []
    for grade in range(6):
        new = practice.copy()
        new[23] = grade
        require(compare(hospital, new) == ("first" if grade == 0 else "trade-off"), "Hospital comparison")
        require(compare(new, other) == ("first" if grade == 5 else "trade-off"), "Other health comparison")
        if grade == 5:
            for i, row in enumerate(witness):
                if i != 247 and compare(practice, row) != compare(new, row):
                    changed.append(i + 1)
    require(changed == [247, 249], "Unexpected change in another relation")
    return {"row": 248, "service": 24, "change": "N/A to VH", "lost": [247, 248],
            "gained": [248, 249], "net_strict": 0}


def verify(matrix, rule):
    proof = json.loads((HERE / (rule + ".json")).read_text(encoding="utf-8"))
    require(proof["rule"] == rule, "Unexpected rule tag")
    wide = rule == "wide"
    witness = complete(matrix, proof["nd"], wide)
    outcomes = Counter(compare(a, b) for a, b in combinations(witness, 2))
    strict = outcomes["first"] + outcomes["second"]
    index, costs, inequalities, fixed = build(matrix, wide)
    cuts = local_cuts(index, costs, wide)
    require(cuts == proof["row_cuts"], "Local enumeration mismatch")
    for cols, value in cuts:
        inequalities.append(([(j, -costs[j]) for j in cols], -value))
    bound = fixed + lower_bound(costs, inequalities, proof["multipliers"])
    require(bound == strict == proof["bound"], "Witness and lower bound differ")
    report = {"minimum": strict, "fixed": fixed, "additional": strict - fixed,
              "witness_ties": outcomes["tie"], "witness_tradeoffs": outcomes["trade-off"],
              "profiles": len(set(matrix)), "local_inequalities": len(cuts)}
    if not wide:
        report["health_example"] = health_example(matrix, witness)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT, help="Original ENCORE dependency CSV")
    args = parser.parse_args()
    data = source(args.input)
    print(json.dumps({rule: verify(data, rule) for rule in ("primary", "wide")}, indent=2))
