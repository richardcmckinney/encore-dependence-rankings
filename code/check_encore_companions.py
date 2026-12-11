"""Reconcile original members of the archived ENCORE September 2025 distribution."""
import argparse
import csv
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path

from openpyxl import load_workbook


MEMBERS = {
    "01. Overview - IMPORTANT (READ ME).xlsx": "7289bbab22236c1a2f6c5fd316bbec7827d3721a39056e8cfe63cfcfdb0f8d65",
    "03. Dependency links.csv": "d7d3c7c6de79400321d9d43c88252ee891363e11892b48b06398209c9b727e56",
    "06. Dependency mat ratings.csv": "1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9",
    "08. Dependency materiality detail.xlsx": "51e5404ce64bd24fa7e9a0ddcf82d8f0d5356be728640de27c1bab073cfec278",
}
FIELDS = ("ISIC Unique code", "ISIC Section", "ISIC Division", "ISIC Group", "ISIC Class", "ISIC level used for analysis")
ALIASES = {"Flood control": "Flood mitigation services", "Water purification services": "Water purification"}


def normalized(value):
    return " ".join(str(value).split()) if value is not None else ""


def service_name(value):
    text = normalized(value)
    return ALIASES.get(text, text)


def keyed_rows(header, rows):
    if tuple(map(normalized, header[:6])) != FIELDS:
        raise ValueError("The six activity key fields differ from the documented export.")
    result = {}
    for row in rows:
        key = tuple(map(normalized, row[:6]))
        if not key[0] or key in result:
            raise ValueError(f"Missing or duplicate activity key: {key}")
        result[key] = row
    return result


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.reader(src)
        header = next(reader)
        return header, keyed_rows(header, reader)


def service_columns(names, columns):
    by_name = {}
    for col in columns:
        service = service_name(names[col])
        if not service or service in by_name:
            raise ValueError(f"Missing or ambiguous service name at column {col + 1}.")
        by_name[service] = col
    return by_name


def inspect_originals(directory):
    manifest = {}
    for name, expected in MEMBERS.items():
        data = (directory / name).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != expected:
            raise ValueError(f"Original member has a different SHA-256: {name}")
        manifest[name] = {"bytes": len(data), "sha256": digest}
    overview_name, links_name, ratings_name, detail_name = MEMBERS
    link_head, links = read_csv(directory / links_name)
    grade_head, grades = read_csv(directory / ratings_name)
    with closing(load_workbook(directory / overview_name, read_only=True, data_only=True)) as book:
        version = normalized(book["1.Overview"]["A9"].value)
    with closing(load_workbook(directory / detail_name, read_only=True, data_only=True)) as book:
        detail_version = normalized(book["Overview"]["F1"].value)
        rows = book["Dependency calculations"].values
        next(rows)
        next(rows)
        header, subheader = next(rows), next(rows)
        detail = keyed_rows(header, rows)
    if set(grades) != set(links) or set(grades) != set(detail):
        raise ValueError("Activity keys differ between the three data members.")
    grade_cols = service_columns(grade_head, range(6, len(grade_head)))
    link_cols = service_columns(link_head, [i for i in range(6, len(link_head)) if normalized(link_head[i]) != "References"])
    block_cols = service_columns(header, [i for i in range(6, len(header)) if normalized(header[i])])
    if set(grade_cols) != set(link_cols) or set(grade_cols) != set(block_cols):
        raise ValueError("Service keys differ after applying the two documented aliases.")

    starts = list(block_cols.values())
    component_cols, rating_cols = {}, {}
    for (service, start), end in zip(block_cols.items(), starts[1:] + [len(header)]):
        indexes = range(start, end)
        designated = [i for i in indexes if normalized(subheader[i]) == "Rating"]
        if len(designated) != 1:
            raise ValueError(f"Expected one rating in the {service} block.")
        rating_cols[service] = designated[0]
        component_cols[service] = [i for i in indexes if i != designated[0]]

    matches, narrative_nd, component_nd = Counter(), Counter(), Counter()
    missing_by_service, nd_activities = defaultdict(int), set()
    for key, grade_row in grades.items():
        for service, grade_col in grade_cols.items():
            grade = normalized(grade_row[grade_col])
            detailed = normalized(detail[key][rating_cols[service]])
            if grade != detailed:
                raise ValueError(f"Grade mismatch for {key!r} / {service}: {grade!r} versus {detailed!r}")
            matches[grade] += 1
            if grade == "ND":
                nd_activities.add(key)
                missing_by_service[service] += 1
                narrative_nd[normalized(links[key][link_cols[service]])] += 1
                for col in component_cols[service]:
                    component_nd[normalized(detail[key][col])] += 1
    if set(narrative_nd) != {"ND"} or set(component_nd) != {"ND"}:
        raise ValueError("A source ND cell contains a different narrative or component entry. Inspect the original member.")
    return {
        "original_members": manifest,
        "distribution_label_in_01_1.Overview_A9": version,
        "workbook_label_in_08_Overview_F1": detail_version,
        "distinct_six_field_activity_keys": len(grades),
        "distinct_services": len(grade_cols),
        "all_materiality_grades_matched_in_06_and_08": sum(matches.values()),
        "matched_grades_by_source_label": dict(matches),
        "activities_with_ND": len(nd_activities),
        "ND_by_service": dict(missing_by_service),
        "file_03_narrative_entries_at_file_06_ND_cells": dict(narrative_nd),
        "file_08_existing_nonrating_fields_at_file_06_ND_cells": dict(component_nd),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, help="Folder containing the four original numbered members.")
    args = cli.parse_args()
    print(json.dumps(inspect_originals(args.directory), sort_keys=True, indent=2, ensure_ascii=False))
