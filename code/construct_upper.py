"""Reconstruct the combinatorial proof from the pinned release and a witness.

python3 code/construct_upper.py --input data/encore_dependency_raw.csv \
    --certificate data/completion_certificate.json --output reconstructed.json

Reads only the assignment field of the certificate. This is a transparent
construction for this release, including the specific row groups used to
finish the packing. Independent verification does not require this script.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path


def cover(requirements, graph=None):
    """Pick comparisons that fix as many remaining bounds as possible."""
    chosen = []
    while requirements:
        counts = Counter(e for options in requirements for e in options)
        if not counts:
            return None
        selected = min(counts, key=lambda e: (-counts[e], len(graph[e]) if graph else 0, e))
        chosen.append(selected)
        requirements = [options for options in requirements if selected not in options]
    return chosen


def construct(raw, assignment):
    values = iter(assignment)
    witness = [[next(values) if x == -1 else x for x in row] for row in raw]
    bounds = defaultdict(lambda: [defaultdict(set), defaultdict(set)])
    possible_ties = []
    for i, j in combinations(range(len(raw)), 2):
        signs = {(x > y) - (x < y) for x, y in zip(raw[i], raw[j]) if min(x, y) >= 0} - {0}
        if len(signs) == 2:
            continue
        if not signs:
            if -1 in raw[i] + raw[j]:
                possible_ties.append((i, j))
            continue
        if -1 in signs:
            i, j = j, i
        for k, (x, y) in enumerate(zip(raw[i], raw[j])):
            if x < 0 and y > 0:
                bounds[i, k][0][y].add((i, j))
            if y < 0 and 0 <= x < 5:
                bounds[j, k][1][x].add((i, j))

    # Each vertex represents an activity pair with a known direction.
    # An edge means those two directions require incompatible assignments.
    graph = defaultdict(set)
    for lower, upper in bounds.values():
        for low, high in product(lower, upper):
            if low > high:
                for u, v in product(lower[low], upper[high]):
                    graph[u].add(v)
                    graph[v].add(u)
    reserved = set()
    matches = []

    def priority(e):
        return len(graph[e]), tuple(sorted(e))

    for u in sorted(graph, key=priority):
        options = graph[u] - reserved
        if u not in reserved and options:
            v = min(options, key=priority)
            matches.append([u, v])
            reserved.update([u, v])

    def requirements(rows, exceptions):
        needed = []
        for r in rows:
            for k, x in enumerate(raw[r]):
                if x >= 0:
                    continue
                interval = exceptions.get(k, (witness[r][k], witness[r][k]))
                for side, value in enumerate(interval):
                    if value != (0, 5)[side]:
                        needed.append(bounds[r, k][side][value] - reserved)
        return needed

    ties = []
    for i, j in possible_ties:
        if witness[i] != witness[j]:
            continue
        anchors = cover(requirements([i, j], {}), graph)
        if anchors:
            ties.append([(i, j)] + anchors)
            reserved.update(anchors)

    # Four exchanges preserve the matching size and release bounds for
    # the last two-row group. All indices below are zero-based.
    for i, j in product([165, 170], [138, 259]):
        u = (j, i)
        for pos, edge in enumerate(matches):
            if u in edge:
                other = edge[1 - edge.index(u)]
                replacement = min(graph[other] - reserved)
                matches[pos] = [other, replacement]
                reserved.remove(u)
                reserved.add(replacement)
                break

    clusters = []
    # The first two groups may vary on one service within the stated
    # interval. Each of the remaining groups is restricted to one profile.
    for rows, exceptions in [
            ([37, 38, 39, 40], {2: (0, 1)}),
            ([148, 150, 152, 153, 154], {4: (1, 3)}),
            ([157, 158], {4: (0, 0)}),
            ([92, 116], {6: (0, 0)}),
            ([268, 238], {2: (0, 0)}),
            ([165, 170], {})]:
        reserved.update(combinations(sorted(rows), 2))
        group = []
        for i in rows:
            anchors = cover(requirements([i], exceptions))
            if not anchors:
                raise ValueError("Insufficient comparisons to constrain a row")
            reserved.update(anchors)
            group.append([i, anchors])
        if len(rows) > 2:
            clusters.append(group)
        else:
            ties.append([tuple(rows)] + [e for _, anchors in group for e in anchors])
    return dict(assignment=assignment, conflicts=matches, forced_ties=ties, clusters=clusters)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("input", "certificate", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    with args.input.open(encoding="utf-8-sig", newline="") as source:
        header, *rows = csv.reader(source)
    labels = ("N/A", "VL", "L", "M", "H", "VH")
    raw = [[-1 if s.strip() == "ND" else labels.index(s.strip())
            for s in row[6:]] for row in rows]
    assignment = json.loads(args.certificate.read_text(encoding="utf-8"))["assignment"]
    proof = construct(raw, assignment)
    args.output.write_text(json.dumps(proof, separators=(",", ":")) + "\n", encoding="utf-8")
