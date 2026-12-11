"""Compare a fixed set of activity-level screening conventions on the pinned ENCORE matrix."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
from statistics import median

from audit_screening_domains import CULTURAL, GRADE, NA, ND, index_components, local_signs, verdict
from encore_input import load_matrix


def compare(a, b):
    return "A" if a > b else "B" if b > a else "="


def joint_screens(grades):
    # Both activities have the same denominator, so a sum orders their means.
    # A median of integer grades has integer or exactly representable half-integer values.
    return sum(grades), sum(g >= GRADE["H"] for g in grades), median(grades)


def main(input_path, output_path):
    records, services, _, digest = load_matrix(input_path)
    encoding = {**GRADE, "ND": ND, "N/A": NA}
    rows = [[encoding[record[service].strip()] for service in services] for record in records]
    cultural = [s.strip() in CULTURAL for s in services]
    water = services.index("Water supply")
    dashboards = [sum(index_components(row, water), Fraction()) / 3 for row in rows]
    bits = {(c, a, b): local_signs(a, b, shared=True, cultural=c)
            for c in (False, True) for a in encoding.values() for b in encoding.values()}
    on_strict = {k: Counter() for k in ("equal_spaced_mean", "count_high_or_very_high",
                                        "median_equal_spaced", "dashboard_equal_thirds")}
    on_tradeoffs = {k: Counter() for k in on_strict if k != "dashboard_equal_thirds"}
    rule_disagreements = Counter()
    for i, j in combinations(range(len(rows)), 2):
        a, b = rows[i], rows[j]
        shared = [(x, y) for x, y in zip(a, b) if min(x, y) >= 0]
        shared_a, shared_b = zip(*shared)
        strict = verdict([bits[c, x, y] for c, x, y in zip(cultural, a, b)])
        signs = {k: compare(x, y) for k, x, y in
                 zip(("equal_spaced_mean", "count_high_or_very_high", "median_equal_spaced"),
                     joint_screens(shared_a), joint_screens(shared_b))}
        if strict in ("A", "B"):
            for name, sign in {**signs, "dashboard_equal_thirds": compare(dashboards[i], dashboards[j])}.items():
                result = "tie" if sign == "=" else "agree" if sign == strict else "oppose"
                on_strict[name][result] += 1
        if any(x > y for x, y in shared) and any(x < y for x, y in shared):
            for name, sign in signs.items():
                on_tradeoffs[name]["tie" if sign == "=" else "strict"] += 1
        if "A" in signs.values() and "B" in signs.values():
            rule_disagreements["opposed_strict_directions"] += 1
        elif len(set(signs.values())) > 1:
            rule_disagreements["strict_and_tie"] += 1
        else:
            rule_disagreements["identical_directions_including_ties"] += 1
    output = {
        "input_sha256": digest,
        "unit": "One unordered pair of activity rows in the September 2025 release.",
        "joint_rules": "Arithmetic mean of equally spaced grades, number at H/VH, and median of equally spaced grades on the jointly graded services of that pair.",
        "dashboard_rule": "Drop water supply, score ND as 0, exclude NA from intensity and peak. Give equal thirds to known links/24, mean score and peak score. No sector crosswalk or country and supply-chain weights.",
        "rules_among_shared_rubric_strict_pairs": {
            n: {k: t[k] for k in ("agree", "oppose", "tie")} for n, t in on_strict.items()
        },
        "joint_rules_among_observed_tradeoffs": {
            n: {k: t[k] for k in ("strict", "tie")} for n, t in on_tradeoffs.items()
        },
        "three_joint_rules_across_all_pairs": dict(rule_disagreements),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.input, args.output)
