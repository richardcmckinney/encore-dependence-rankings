"""Cross-check the optimum with finite-domain pruning and direct cluster enumeration.

This second check uses the new one-row-per-pair evidence, deletes incompatible
grades rather than propagating interval bounds, and enumerates combinations of
surviving profiles or forfeited anchor comparisons within each cluster.
"""
import argparse
import csv
from itertools import combinations, product
import json
from pathlib import Path

from encore_input import ORDINAL_RATINGS, load_matrix


def comparison(a, b):
    """Signed strict dominance. A tie or a mixed profile returns zero."""
    return int(all(x >= y for x, y in zip(a, b)) and a != b) - int(
        all(x <= y for x, y in zip(a, b)) and a != b)


def prune(conditions, matrix):
    """Given oriented pairs, remove any grade lacking a compatible partner."""
    domains = {r: [s.copy() for s in matrix[r]] for pair in conditions for r in pair}
    for i, j in conditions:
        if not any(min(a) > max(b) for a, b in zip(matrix[i], matrix[j])):
            raise ValueError("Orientation lacks a fixed witness.")
    while True:
        changed = False
        for i, j in conditions:
            for left, right in zip(domains[i], domains[j]):
                erase_a = {x for x in left if not any(x >= y for y in right)}
                erase_b = {y for y in right if not any(x >= y for x in left)}
                if erase_a or erase_b:
                    changed = True
                left -= erase_a
                right -= erase_b
                if not left or not right:
                    return None
        if not changed:
            return domains


def check(source, certificate, evidence):
    rows, names, _, _ = load_matrix(source)
    levels = ("N/A", *ORDINAL_RATINGS)
    culture = {"Recreation related services", "Visual amenity services",
               "Education, scientific and research services", "Spiritual, artistic and symbolic services"}

    def options(row, name):
        value = row[name].strip()
        if value == "ND":
            return {0, 5} if name.strip() in culture else set(range(6))
        return {levels.index(value)}

    matrix = [[options(row, name) for name in names] for row in rows]
    proof = json.loads(certificate.read_text(encoding="utf-8"))
    with evidence.open(encoding="utf-8", newline="") as f:
        directions = {(int(r["row_A"])-1, int(r["row_B"])-1):
                      int(r["whole_feasible_A"]) + int(r["whole_feasible_B"])
                      for r in csv.DictReader(f)}
    candidates = {key for key, count in directions.items() if count}
    both = {key for key, count in directions.items() if count == 2}
    # Both directions must also be attainable from the original row domains.
    def attainable(a, b):
        gaps = [max(x) - min(y) for x, y in zip(a, b)]
        return min(gaps) >= 0 and max(gaps) > 0

    for i, j in combinations(range(len(matrix)), 2):
        count = attainable(matrix[i], matrix[j]) + attainable(matrix[j], matrix[i])
        if directions[i, j] != count:
            raise ValueError("Incorrect count of feasible directions.")
    values = iter(proof["assignment"])
    witness = [[next(values) if len(x) > 1 else next(iter(x)) for x in row] for row in matrix]
    if next(values, None) is not None or any(
            v not in matrix[i][g] for i, row in enumerate(witness) for g, v in enumerate(row)):
        raise ValueError("Invalid completed matrix.")
    strict = {(i, j) for i, j in combinations(range(len(rows)), 2) if comparison(witness[i], witness[j])}
    if not strict <= candidates:
        raise ValueError("Completed matrix violates the pair classifications.")
    reserved = set()

    def reserve(group):
        for i, j in group:
            key = tuple(sorted((i, j)))
            if key in reserved or key not in candidates:
                raise ValueError("Double counting or ineligible comparison.")
            reserved.add(key)

    for group in proof["conflicts"]:
        reserve(group)
        if prune(group, matrix) is not None:
            raise ValueError("Missing contradiction.")
    for group in proof["forced_ties"]:
        reserve(group)
        domains = prune(group[1:], matrix)
        i, j = group[0]
        if domains is not None:
            zipped = zip(domains.get(i, matrix[i]), domains.get(j, matrix[j]))
            if not all(a == b and len(a) == 1 for a, b in zipped):
                raise ValueError("Comparison need not tie.")
    losses = len(proof["conflicts"]) + len(proof["forced_ties"])
    for group in proof["clusters"]:
        reserve(combinations([i for i, _ in group], 2))
        choices = []
        for row, anchors in group:
            reserve(anchors)
            domains = prune(anchors, matrix)
            # None charges at least one lost reserved comparison. Other choices
            # are a superset of profiles if all this row's anchor orders hold.
            choices.append([None] + list(product(*domains[row])))
        costs = []
        for choice in product(*choices):
            retained = [v for v in choice if v is not None]
            costs.append(choice.count(None) + sum(comparison(a, b) == 0
                         for a, b in combinations(retained, 2)))
        print("Independent check of", len(costs), "cluster configurations. Minimum losses", min(costs))
        losses += min(costs)
    if len(strict) != len(candidates)-losses:
        raise ValueError("The completion and the independent bound do not coincide.")
    print("Independent maximum", len(strict), "using", len(reserved), "disjoint pair records.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for parameter in ("input", "certificate", "evidence"):
        parser.add_argument("--" + parameter, type=Path, required=True)
    args = parser.parse_args()
    check(args.input, args.certificate, args.evidence)
