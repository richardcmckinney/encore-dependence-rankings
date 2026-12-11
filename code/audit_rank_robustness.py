"""Compare matched ENCORE ratings and stress-test hypothetical ordinal aggregation."""

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median

from encore_input import ORDINAL_RATINGS, load_matrix

CATEGORY_INDEX = {rating: index for index, rating in enumerate(ORDINAL_RATINGS)}
CUTPOINTS = ORDINAL_RATINGS[1:]
THRESHOLDS = (1, 5, 10)
LINEAR = (0, 1, 2, 3, 4)
SEVERE_HIGH = (0, 1, 2, 4, 8)
WITHIN_SERVICE_OUTCOMES = (
    "strict_within_service_dominance",
    "identical_matched_ratings",
    "mixed_service_ordering",
)
EXACT_OUTCOMES = (
    "strict_order_all_increasing_codings",
    "tie_all_increasing_codings",
    "rank_reversal_possible",
)
COMPARISON_OUTCOMES = (
    "same_strict_order",
    "strict_order_reversed",
    "tie_both",
    "tie_linear_only",
    "tie_severe_high_only",
)


def pair_outcome(first, second):
    shared = [(a, b) for a, b in zip(first, second) if a is not None and b is not None]
    if not shared:
        return 0, None, None, None
    first_higher = any(a > b for a, b in shared)
    second_higher = any(b > a for a, b in shared)
    if first_higher and second_higher:
        within_service = WITHIN_SERVICE_OUTCOMES[2]
    elif first_higher or second_higher:
        within_service = WITHIN_SERVICE_OUTCOMES[0]
    else:
        within_service = WITHIN_SERVICE_OUTCOMES[1]

    differences = [
        sum((a >= cutpoint) - (b >= cutpoint) for a, b in shared)
        for cutpoint in range(1, len(ORDINAL_RATINGS))
    ]
    if not any(differences):
        exact = EXACT_OUTCOMES[1]
    elif min(differences) >= 0 or max(differences) <= 0:
        exact = EXACT_OUTCOMES[0]
    else:
        exact = EXACT_OUTCOMES[2]

    linear = sum(LINEAR[a] - LINEAR[b] for a, b in shared)
    severe = sum(SEVERE_HIGH[a] - SEVERE_HIGH[b] for a, b in shared)
    if linear * severe > 0:
        comparison = COMPARISON_OUTCOMES[0]
    elif linear * severe < 0:
        comparison = COMPARISON_OUTCOMES[1]
    elif linear == severe == 0:
        comparison = COMPARISON_OUTCOMES[2]
    elif linear == 0:
        comparison = COMPARISON_OUTCOMES[3]
    else:
        comparison = COMPARISON_OUTCOMES[4]
    return len(shared), within_service, exact, comparison


def rank_robustness(input_path):
    rows, services, _, source_hash = load_matrix(input_path)
    scores = [tuple(CATEGORY_INDEX.get(row[service].strip()) for service in services) for row in rows]
    pair_counts = Counter()
    support = {threshold: [] for threshold in THRESHOLDS}
    within_service_counts = {threshold: Counter() for threshold in THRESHOLDS}
    exact_counts = {threshold: Counter() for threshold in THRESHOLDS}
    comparisons = {threshold: Counter() for threshold in THRESHOLDS}
    for first, second in combinations(scores, 2):
        common, within_service, exact, comparison = pair_outcome(first, second)
        pair_counts[common] += 1
        for threshold in THRESHOLDS:
            if common >= threshold:
                support[threshold].append(common)
                within_service_counts[threshold][within_service] += 1
                exact_counts[threshold][exact] += 1
                comparisons[threshold][comparison] += 1

    total = len(rows) * (len(rows) - 1) // 2
    if pair_counts.total() != total:
        raise RuntimeError("Pair counts do not reconcile.")
    results = []
    for threshold in THRESHOLDS:
        eligible = len(support[threshold])
        checks = (within_service_counts, exact_counts, comparisons)
        if any(counts[threshold].total() != eligible for counts in checks):
            raise RuntimeError("Pair classifications do not reconcile.")
        results.append({
            "minimum_joint_ordinal_services": threshold,
            "eligible_pairs": eligible,
            "excluded_pairs": total - eligible,
            "median_joint_ordinal_services_eligible_pairs": median(support[threshold]) if eligible else None,
            "within_service_classification": {
                label: within_service_counts[threshold][label] for label in WITHIN_SERVICE_OUTCOMES
            },
            "hypothetical_equal_weight_common_coding_classification": {
                label: exact_counts[threshold][label] for label in EXACT_OUTCOMES
            },
            "hypothetical_coding_comparison": {
                label: comparisons[threshold][label] for label in COMPARISON_OUTCOMES
            },
        })

    return {
        "source_sha256": source_hash,
        "activities": len(rows),
        "ecosystem_services": len(services),
        "unordered_activity_pairs": total,
        "zero_joint_ordinal_service_pairs": pair_counts[0],
        "joint_ordinal_service_count_distribution": {str(k): pair_counts[k] for k in sorted(pair_counts)},
        "ordinal_rating_order": list(ORDINAL_RATINGS),
        "ordinal_cutpoint_minimum_ratings": list(CUTPOINTS),
        "illustrative_codings": {"linear": list(LINEAR), "severe_high": list(SEVERE_HIGH)},
        "thresholds": results,
        "interpretation": {
            "within_service": "Compares only ratings of the same service across activities. Dominance survives every positive weighting and strictly increasing service-specific coding on the matched services.",
            "hypothetical_equal_weight_common_coding": "Uses equal weights and the same ordinal coding for every service as a screening sensitivity. ENCORE does not endorse cross-service comparability.",
            "scope": "Pair-specific jointly rated services can differ across comparisons. Results are descriptive and support neither a transitive global ranking nor market inference.",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = rank_robustness(args.input)
    args.output.write_bytes((json.dumps(result, indent=2) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
