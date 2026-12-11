"""Reproduce the descriptive ENCORE dependency counts in the manuscript."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from encore_input import METADATA_FIELDS, ORDINAL_RATINGS, RATING_CATEGORIES, RELEASE, SOURCE, load_matrix


def audit(input_path, output_dir):
    rows, services, source_bytes, source_hash = load_matrix(input_path)
    identifiers = Counter(row["ISIC Unique code"] for row in rows)
    category_counts = Counter(row[service].strip() for row in rows for service in services)

    groups = defaultdict(list)
    for row in rows:
        groups[row["ISIC Section"]].append(row)
    by_section = []
    for section, group in sorted(groups.items()):
        counts = Counter(row[service].strip() for row in group for service in services)
        by_section.append({
            "isic_section": section,
            "activities": len(group),
            "cells": len(group) * len(services),
            **{key: counts[key] for key in RATING_CATEGORIES},
        })

    cells = len(rows) * len(services)
    summary = {
        "source_original_filename": "06. Dependency mat ratings.csv",
        "source_acquisition_url": SOURCE,
        "source_sha256": source_hash,
        "source_bytes": source_bytes,
        "version_from_companion_readme": RELEASE,
        "activities": len(rows),
        "unique_activity_identifiers": len(identifiers),
        "unique_compound_metadata_keys": len(rows),
        "repeated_identifiers": {key: count for key, count in identifiers.items() if count > 1},
        "ecosystem_services": len(services),
        "activity_service_cells": cells,
        "isic_sections": len(groups),
        "isic_level_counts": dict(Counter(row[METADATA_FIELDS[-1]] for row in rows)),
        "rating_counts": {key: category_counts[key] for key in RATING_CATEGORIES},
        "rated_cells_VL_to_VH": sum(category_counts[key] for key in ORDINAL_RATINGS),
        "high_or_very_high_cells": category_counts["H"] + category_counts["VH"],
        "missing_policy": "ND retained as No Data; N/A retained as Not Applicable; neither converted to a cardinal value.",
        "interpretation": "Descriptive activity-service screening coverage only. Counts are not firms, exposures, probabilities or observed financial outcomes.",
    }
    if sum(category_counts.values()) != cells or sum(row["cells"] for row in by_section) != cells:
        raise RuntimeError("Activity-service counts do not reconcile.")

    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "encore_rating_counts.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["rating", "cells", "percent_of_all_cells"])
        writer.writeheader()
        writer.writerows(
            {"rating": key, "cells": category_counts[key], "percent_of_all_cells": 100 * category_counts[key] / cells}
            for key in RATING_CATEGORIES
        )
    with (output_dir / "encore_isic_section_counts.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["isic_section", "activities", "cells", *RATING_CATEGORIES])
        writer.writeheader()
        writer.writerows(by_section)
    (output_dir / "encore_data_audit_summary.json").write_bytes(
        (json.dumps(summary, indent=2) + "\n").encode("utf-8")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    audit(args.input, args.output_dir)


if __name__ == "__main__":
    main()
