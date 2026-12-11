"""Bound pairwise ENCORE orders with missing ratings and on a fixed service set."""

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from encore_input import ORDINAL_RATINGS, load_matrix


INDEX = {label: value for value, label in enumerate(ORDINAL_RATINGS)}
RANGES = {label: (value, value) for label, value in INDEX.items()}
RANGES["ND"] = (0, len(ORDINAL_RATINGS) - 1)
CLASSES = (
    "strict_order",
    "one_sided_weak_order_with_possible_tie",
    "universal_tie",
    "either_strict_direction_possible",
)
CROP_CODES = ("A_1_11_111", "A_1_11_112")
TRANSPORT_CODES = ("C_30_301", "C_30_302")


def classify_bounds(differences):
    """Classify directions available over all cell completions and positive service weights."""
    if not differences:
        raise ValueError("The comparison requires at least one service.")
    can_be_positive = any(high > 0 for low, high in differences)
    can_be_negative = any(low < 0 for low, high in differences)
    if can_be_positive and can_be_negative:
        return CLASSES[3]
    if not can_be_positive and not can_be_negative:
        return CLASSES[2]
    if any(low > 0 for low, high in differences) or any(high < 0 for low, high in differences):
        return CLASSES[0]
    return CLASSES[1]


def describe_outcomes(counts):
    return {label: counts[label] for label in CLASSES}


def bounds(first, second):
    lower_first, upper_first = RANGES[first]
    lower_second, upper_second = RANGES[second]
    low = lower_first - upper_second
    high = upper_first - lower_second
    # An ND cell may also resolve to no link. Omitting the service gives zero
    # signed difference, already attainable by matching the other cell's rating.
    if "ND" in (first, second) and not low <= 0 <= high:
        raise RuntimeError("Rating completions must include the absent-link difference.")
    return low, high


def select_activities(rows, codes):
    selected = []
    for code in codes:
        matches = [row for row in rows if row["ISIC Unique code"] == code]
        if len(matches) != 1:
            raise ValueError(f"The worked example must resolve to one row per code: {code}")
        selected.append(matches[0])
    return selected


def crop_example(rows, services):
    selected = select_activities(rows, CROP_CODES)
    first, second = selected
    rated = [s for s in services if first[s] in INDEX and second[s] in INDEX]
    codings = [(0, 1, 2, 3, 4), (0, 1, 2, 4, 8), (0, 1, 2, 3, 7)]
    return {
        "activity_codes": list(CROP_CODES),
        "activity_names": [row["ISIC Class"].strip() for row in selected],
        "shared_ordinal_services": len(rated),
        "service_differences": {
            s.strip(): [first[s], second[s]] for s in rated if first[s] != second[s]
        },
        "hypothetical_equal_weight_differences_first_minus_second": [
            {
                "coding": coding,
                "total_difference": sum(coding[INDEX[first[s]]] - coding[INDEX[second[s]]] for s in rated),
            }
            for coding in codings
        ],
    }


def transport_example(rows, services):
    first, second = select_activities(rows, TRANSPORT_CODES)
    included = [s for s in services if "N/A" not in (first[s], second[s])]
    rated = [s for s in included if first[s] in INDEX and second[s] in INDEX]
    unknown = [s for s in included if "ND" in (first[s], second[s])]
    if len(unknown) != 1:
        raise ValueError("The transport example requires exactly one unresolved service.")
    service = unknown[0]
    if first[service] != "ND" or second[service] not in INDEX:
        raise ValueError("The unresolved service must have ND for the first activity only.")

    observed = [INDEX[first[s]] - INDEX[second[s]] for s in rated]
    cases = {}
    for completion in ("absent_link", *ORDINAL_RATINGS):
        differences = observed if completion == "absent_link" else observed + [
            INDEX[completion] - INDEX[second[service]]
        ]
        if min(differences) < 0 < max(differences):
            outcome = "either_strict_direction_possible"
        elif max(differences) > 0:
            outcome = "first_strictly_dominates"
        elif min(differences) < 0:
            outcome = "second_strictly_dominates"
        else:
            outcome = "universal_tie"
        cases[completion] = outcome
    return {
        "activity_codes": list(TRANSPORT_CODES),
        "activity_names": [row["ISIC Group"] for row in (first, second)],
        "jointly_rated_services": len(rated),
        "identically_rated_services": sum(value == 0 for value in observed),
        "observed_service_differences": {
            s.strip(): [first[s], second[s]] for s in rated if first[s] != second[s]
        },
        "unresolved_service": {service.strip(): [first[service], second[service]]},
        "order_by_resolution_of_first_activitys_missing_link": cases,
    }


def audit(input_path):
    rows, services, _, digest = load_matrix(input_path)
    fully_rated = [s for s in services if all(row[s] in INDEX for row in rows)]
    if not fully_rated:
        raise ValueError("No service has ordinal ratings for all activities.")
    matched = Counter()
    completed = Counter()
    fixed = Counter()
    transitions = {label: Counter() for label in CLASSES}
    with_nd = 0
    for first, second in combinations(rows, 2):
        applicable = [s for s in services if "N/A" not in (first[s], second[s])]
        jointly_rated = [s for s in applicable if "ND" not in (first[s], second[s])]
        with_nd += len(applicable) > len(jointly_rated)
        baseline = classify_bounds([bounds(first[s], second[s]) for s in jointly_rated])
        extended = classify_bounds([bounds(first[s], second[s]) for s in applicable])
        fixed_order = classify_bounds([bounds(first[s], second[s]) for s in fully_rated])
        matched[baseline] += 1
        completed[extended] += 1
        fixed[fixed_order] += 1
        transitions[baseline][extended] += 1

    total = len(rows) * (len(rows) - 1) // 2
    if any(counts.total() != total for counts in (matched, completed, fixed)):
        raise RuntimeError("Pair counts do not reconcile across service-set conventions.")
    return {
        "source_sha256": digest,
        "unordered_activity_pairs": total,
        "pairs_with_nd_on_at_least_one_service_with_neither_entry_marked_na": with_nd,
        "jointly_rated_service_comparison": describe_outcomes(matched),
        "completion_bounds_on_services_with_neither_entry_marked_na": describe_outcomes(completed),
        "jointly_rated_to_full_nd_bounds": {
            observed: describe_outcomes(counts) for observed, counts in transitions.items() if counts
        },
        "services_rated_for_all_activities": [s.strip() for s in fully_rated],
        "fixed_service_comparison": describe_outcomes(fixed),
        "worked_crop_pair": crop_example(rows, services),
        "worked_transport_pair": transport_example(rows, services),
        "interpretation": (
            "For a given pair, exclude services marked N/A for either activity. Independently allow "
            "each remaining ND cell to resolve to no link or any rating from VL to VH. Omitting a service " 
            "with an absent link contributes zero to the signed comparison, already attainable by "
            "matching that service’s ratings. Each comparison permits every positive "
            "service weighting and every strictly increasing service-specific coding. Directions "
            "are identified pair by pair. Extremes need not hold jointly under a single market-wide "
            "completion or aggregation rule. No missing value is predicted or imputed."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes((json.dumps(audit(args.input), indent=2) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
