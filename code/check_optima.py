"""Compare certified maximum-coverage examples and vary one unknown in A.

The common upper bound is proved separately by verify_completion.py.
Inputs A and B are hypothetical assignments in row-major ND order.
Rows in all reports are one-based and exclude the CSV header.
"""
import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path


SOURCE_SHA = "1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9"
LEVEL = ("N/A", "VL", "L", "M", "H", "VH")
CULTURAL = {
    "Recreation related services", "Visual amenity services",
    "Education, scientific and research services", "Spiritual, artistic and symbolic services",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def order(x, y):
    """Return +1 if x dominates, -1 if y dominates, 0 for mixed or tied."""
    u = any(a > b for a, b in zip(x, y))
    v = any(a < b for a, b in zip(x, y))
    return int(u) - int(v)


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def evaluate(source, witnesses, output):
    require(hashlib.sha256(source.read_bytes()).hexdigest() == SOURCE_SHA,
            "Unexpected September 2025 ENCORE CSV")
    with source.open(encoding="utf-8-sig", newline="") as stream:
        header, *records = csv.reader(stream)
    services = [s.strip() for s in header[6:]]
    raw = [[-1 if s.strip() == "ND" else LEVEL.index(s.strip()) for s in r[6:]]
           for r in records]
    cells = [(i, k) for i, row in enumerate(raw) for k, v in enumerate(row) if v < 0]
    domains = [(0, 5) if services[k] in CULTURAL else tuple(range(6)) for _, k in cells]
    inputs = json.loads(witnesses.read_text(encoding="utf-8"))

    def complete(values):
        require(len(cells) == len(values) == 363, "Unexpected assignment length")
        filled = [row[:] for row in raw]
        for (i, k), choices, v in zip(cells, domains, values):
            require(type(v) is int and v in choices, "Inadmissible assignment")
            filled[i][k] = v
        return filled

    A, B = (complete(inputs[name]) for name in ("A", "B"))
    pairs = list(itertools.combinations(range(len(records)), 2))
    # Pack verdicts as the one-based ID of the dominant row. Keep ties and
    # trade-offs separate, so a missing order can be checked directly.
    def verdict(matrix, i, j):
        s = order(matrix[i], matrix[j])
        return str(i + 1) if s > 0 else str(j + 1) if s < 0 else (
            "tie" if matrix[i] == matrix[j] else "trade-off")

    left = {(i, j): verdict(A, i, j) for i, j in pairs}
    right = {(i, j): verdict(B, i, j) for i, j in pairs}
    sets = [{p for p, result in panel.items() if result.isdigit()} for panel in (left, right)]
    first, second = sets
    changes = []
    reversals = []
    for i, j in sorted(first | second):
        u, v = left[i, j], right[i, j]
        if u == v:
            continue
        if u.isdigit() and v.isdigit():
            reversals.append((i, j))
        changes.append((i+1, j+1, records[i][0], records[j][0], u, v, int(raw[i] == raw[j])))

    # Recompute all 270 incident comparisons after each one-cell change.
    def incident(i, row):
        return {j+1: order(row, x) for j, x in enumerate(A) if j != i}

    baseline = {i: incident(i, A[i]) for i in sorted({i for i, _ in cells})}
    trials, neutral, exchanges, flips = [], 0, 0, 0
    unchanged_cells = set()
    wholesale = {}
    wine = {}
    def ids(rows):
        return " ".join(map(str, rows))

    for (i, k), choices in zip(cells, domains):
        old = baseline[i]
        for v in choices:
            row = A[i][:]
            row[k] = v
            new = incident(i, row)
            gain = [j for j in old if new[j] and not old[j]]
            loss = [j for j in old if old[j] and not new[j]]
            flip = [j for j in old if new[j] * old[j] == -1]
            n = len(first) + len(gain) - len(loss)
            if i+1 == 147 and services[k] == "Water purification":
                # A plus sign means wholesale dominates. Zero denotes a
                # trade-off here because the four counterpart rows are unequal.
                focus = (106, 118, 224, 225)
                require(all(row != A[j-1] for j in focus), "Unexpected wholesale tie")
                wholesale[LEVEL[v]] = [n, *[new[j] for j in focus]]
            if i+1 == 24 and services[k] == "Biological control" and LEVEL[v] == "M":
                require(all(A[21][g] == A[22][g] == A[23][g]
                            for g in range(25) if g != k), "Unexpected beverage differences")
                wine = dict(count=n, gained=gain, lost=loss, reversed=flip,
                            spirits_malt_wine_before=[LEVEL[A[r][k]] for r in (21, 22, 23)],
                            wine_after=LEVEL[v])
            if v == A[i][k]:
                continue
            trials.append((i+1, records[i][0], services[k], LEVEL[A[i][k]], LEVEL[v],
                           n, ids(gain), ids(loss), ids(flip)))
            require(n <= len(first), "Alternative exceeds the certified bound")
            if n == len(first):
                neutral += 1
                unchanged_cells.add((i, k))
                exchanges += bool(gain or loss)
                flips += bool(flip)
                require(not (gain and flip), "Overlap between the two local change classes")

    distance = sum(A[i][k] != B[i][k] for i, k in cells)
    same_direction = len(first & second) - len(reversals)
    require((len(first), len(second), distance, len(first & second), same_direction) ==
            (10507, 10507, 82, 10489, 10484), "Unexpected optimum comparison")
    require((len(trials), neutral, exchanges, flips) == (1331, 263, 17, 5),
            "Unexpected local change counts")
    require(wine == dict(count=10507, gained=[], lost=[], reversed=[22, 23],
                         spirits_malt_wine_before=["L", "VL", "N/A"], wine_after="M"),
            "Unexpected wine example")
    require(list(wholesale.values()) == [
        [10507, -1, -1, 0, 0], *[[10507, 0, 0, 1, 1]] * 3,
        [10501, 0, 0, 1, 1], [10494, 0, 0, 1, 1]], "Unexpected wholesale example")
    summary = dict(
        universe=len(pairs), strict_A=len(first), strict_B=len(second), differing_cells=distance,
        common_strict=len(first & second), same_direction=same_direction,
        only_A=len(first - second), only_B=len(second - first), reversals=len(reversals),
        reversals_identical_input_profiles=sum(raw[i] == raw[j] for i, j in reversals),
        alternatives=len(trials), still_optimal=neutral, cells_with_alternative_optimum=len(unchanged_cells),
        optimal_with_membership_change=exchanges, optimal_with_direction_change_only=flips,
        optimal_with_same_directed_orders=neutral - exchanges - flips,
        distinct_optima_demonstrated_including_B=2+neutral,
        wine_M=wine,
        wholesale_legend="Total strict count, then wholesale vs rows 106, 118, 224, 225. "
                         "1 = wholesale leads, -1 = counterpart leads, 0 = trade-off.",
        wholesale=wholesale)
    output.mkdir(parents=True, exist_ok=True)
    (output/"optima_summary.json").write_bytes((json.dumps(summary, indent=2) + "\n").encode())
    write_csv(output/"optima_comparison.csv", ("row_i", "row_j", "code_i", "code_j",
              "leader_or_status_A", "leader_or_status_B", "identical_source_profiles"), changes)
    write_csv(output/"optima_alternatives.csv", ("row", "code", "service", "from_A", "to",
              "strict_count", "gained_row_ids", "lost_row_ids", "reversed_row_ids"), trials)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("input", "witnesses", "output-dir"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    evaluate(args.input, args.witnesses, args.output_dir)
