"""Check shared-link versus composite reversals on the September 2025 release.

    python code/check_reversal.py data/encore_dependency_raw.csv OUTPUT_DIR

The standard library suffices. Row IDs start at one after the CSV header.
"""
import argparse
from collections import Counter
import csv
from fractions import Fraction as F
import hashlib
from itertools import combinations, combinations_with_replacement
import json
from pathlib import Path

SHA256 = "1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9"
CULTURAL = {
    "Recreation related services", "Visual amenity services",
    "Education, scientific and research services", "Spiritual, artistic and symbolic services",
}
CODES = {"ND": -1, "N/A": 0, "VL": 1, "L": 2, "M": 3, "H": 4, "VH": 5}
LABELS = {v:k for k,v in CODES.items()}


def load(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Expected unchanged September 2025 ENCORE dependency file")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        services = [s.strip() for s in next(reader)[6:]]
        data = list(reader)
    rows = [[CODES[x.strip()] for x in r[6:]] for r in data]
    return services, rows, data


def shared_above(a, b, cultural):
    """Some recorded strict advantage and no feasible shared disadvantage."""
    strict = False
    for x, y, c in zip(a, b, cultural):
        if x == 0 or y == 0:
            continue  # Documented absence removes this coordinate.
        if x > y > 0:
            strict = True
        # Omission of an unresolved link cannot create an opposing grade.
        if (x if x > 0 else (5 if c else 1)) < (y if y > 0 else 5):
            return False
    return strict


def whole_profile(a, b):
    # Called only when a has a strict advantage on a known shared grade.
    if any(x == 0 and y > 0 for x, y in zip(a, b)):
        return "fixed_conflict"
    if any(max(x, 0) < (y if y >= 0 else 5) for x, y in zip(a, b)):
        return "completion_dependent"
    return "strict_shared_direction"


def components(positive, unresolved=0):
    return (F(len(positive), 24), F(sum(positive), 5*(len(positive)+unresolved)),
            F(max(positive), 5))


def scores(row, services):
    """Initial activity score and attainable extremes after all ND are resolved."""
    keep = [(x, s) for x, s in zip(row, services) if s != "Water supply"]
    p = [x for x, _ in keep if x > 0]
    missing = [s for x, s in keep if x < 0]
    nc = sum(s in CULTURAL for s in missing)
    nu = len(missing) - nc
    base = components(p, len(missing))
    # Within each admissible set the composite ignores permutations.
    # Grade multisets therefore exhaust all outcomes, including N/A (code 0).
    possible = set()
    for multiset in combinations_with_replacement(range(6), nu):
        fixed = p + [x for x in multiset if x]
        for high in range(nc+1):
            possible.add(sum(components(fixed + [5]*high)) / 3)
    lo, hi = min(possible), max(possible)
    # Independent cross-check. For a fixed number of present noncultural
    # links, VL minimizes variable grades. Adding cultural VH cannot lower
    # the score. Assigning all missing links VH maximizes all components.
    low_check = min(sum(components(p + [1]*k))/3 for k in range(nu+1))
    high_check = sum(components(p + [5]*len(missing)))/3
    if (lo, hi) != (low_check, high_check):
        raise ValueError("Inconsistent completion extrema")
    return base, sum(base)/3, lo, hi


def status(leader, other):
    # Distinct activity rows can be completed independently.
    _, _, amin, amax = leader
    _, _, bmin, bmax = other
    if amax < bmin:
        return "always_reversed"
    if amin > bmax:
        return "always_agree"
    if amax == bmin and amin == bmax:
        return "always_tie"
    if amax == bmin:
        return "reverse_or_tie"
    if amin == bmax:
        return "agree_or_tie"
    return "both_strict_directions_possible"


def main(path, out):
    services, rows, data = load(path)
    cultural = [s in CULTURAL for s in services]
    stats = [scores(row, services) for row in rows]
    out.mkdir(exist_ok=True, parents=True)
    base, complete, whole, example = Counter(), Counter(), Counter(), {}
    no_nd = 0
    with (out/"encore_reversal_pairs.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["shared_leader_row_id", "composite_leader_row_id",
                         "shared_leader_score", "composite_leader_score",
                         "shared_leader_min", "shared_leader_max",
                         "composite_leader_min", "composite_leader_max",
                         "nd_cells_both_rows_25", "after_completion", "whole_profile"])
        for i, j in combinations(range(len(rows)), 2):
            if shared_above(rows[j], rows[i], cultural):
                i, j = j, i
            elif not shared_above(rows[i], rows[j], cultural):
                continue
            x, y = stats[i], stats[j]
            if x[1] >= y[1]:
                base["agree" if x[1] > y[1] else "tie"] += 1
                continue
            base["reversed"] += 1
            a, b = rows[i], rows[j]
            nd = a.count(-1) + b.count(-1)
            no_nd += int(nd == 0)
            rule = status(x, y)
            profile = whole_profile(a, b)
            complete[rule] += 1
            whole[profile] += 1
            writer.writerow([i+1,j+1,x[1],y[1],*x[2:],*y[2:],nd,rule,profile])
            if (data[i][0], data[j][0]) == ("C_20_201_2011", "C_32_324"):
                example = {
                    "shared_leader_then_composite_leader": [data[i][0], data[j][0]],
                    "row_ids": [i+1, j+1], "ND_cells": nd,
                    "jointly_graded": sum(min(u, v) > 0 for u, v in zip(a, b)),
                    "differing_services": {s:[LABELS[u], LABELS[v]] for s, u, v in
                                            zip(services, a, b) if u != v},
                    "breadth_mean_peak": [[str(z) for z in t[0]] for t in (x, y)],
                    "composite_scores": [str(t[1]) for t in (x, y)],
                    "scores_rounded": [round(float(t[1]), 3) for t in (x, y)],
                }
    report = {
        "input_sha256": SHA256,
        "row_id": "One-based data row, excluding the header. The first ID is the shared leader.",
        "comparison": "Strict shared order under every cultural-rule completion versus an activity-level equal-thirds analogue. This is not an official country score.",
        "composite": "Drop Water supply. Average (graded count / 24), (grade sum / (5 times non-N/A count)), and (highest grade / 5). VL through VH score 1 to 5. Initially ND scores zero and stays in the mean denominator.",
        "completion": "Resolve each ND independently to N/A or a legal grade (only VH if cultural). Recompute all components including denominators. Pair classifications use exact row extrema. Different pairs need not attain their extrema at one completion.",
        "strict_shared_orders": sum(base.values()),
        "initial_composite": dict(base),
        "reversals_without_any_ND_in_either_25_service_row": no_nd,
        "reversals_after_completion": dict(complete),
        "reversals_by_whole_profile_with_absence_below_VL": dict(whole),
        "basic_chemicals_vs_games_and_toys": example,
    }
    if sum(complete.values()) != base["reversed"] or not example:
        raise ValueError("Missing reversal classifications or example")
    (out/"encore_reversal_evidence.json").write_text(
        json.dumps(report, indent=2, sort_keys=True)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    main(args.input_csv, args.output_dir)
