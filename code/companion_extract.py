"""Check the bundled ENCORE companion extract, or regenerate it from archived members."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from encore_input import METADATA_FIELDS, RATING_CATEGORIES, load_matrix

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EXTRACT = DATA / "companion_extract.json"


def clean(value):
    return " ".join(str(value).split()) if value is not None else ""


def key_hash(key):
    encoded = json.dumps(list(map(clean, key)), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def extract(directory, destination):
    """Read the original archive, retaining only labels, grades and ND evidence."""
    from contextlib import closing
    from openpyxl import load_workbook
    from check_encore_companions import MEMBERS, keyed_rows, read_csv, service_columns

    for name, digest in MEMBERS.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Original member has a different SHA-256: {name}")
    overview, links, ratings, detail = (directory / name for name in MEMBERS)
    with closing(load_workbook(overview, read_only=True, data_only=True)) as book:
        release = clean(book["1.Overview"]["A9"].value)
    with closing(load_workbook(detail, read_only=True, data_only=True)) as book:
        version = clean(book["Overview"]["F1"].value)
        cells = book["Dependency calculations"].iter_rows(min_row=3, values_only=True)
        header, fields = next(cells), next(cells)
        data = keyed_rows(header, cells)
    names, matrix = read_csv(ratings)
    labels, narratives = read_csv(links)
    if matrix.keys() != data.keys() or matrix.keys() != narratives.keys():
        raise ValueError("Mismatched source activity keys")
    services = service_columns(names, range(6, len(names)))
    text = service_columns(labels, [i for i in range(6, len(labels)) if clean(labels[i]) != "References"])
    blocks = service_columns(header, [i for i in range(6, len(header)) if clean(header[i])])
    if services.keys() != blocks.keys() or services.keys() != text.keys():
        raise ValueError("Mismatched service names")
    offsets = list(blocks.values()) + [len(header)]
    grades, components = {}, {}
    for s, start, stop in zip(blocks, offsets, offsets[1:]):
        cols = range(start, stop)
        grades[s], = (c for c in cols if clean(fields[c]) == "Rating")
        components[s] = [c for c in cols if c != grades[s]]

    out = {"overview_01_A9": release, "overview_08_F1": version,
           "services": list(services), "component_counts": [len(components[s]) for s in services]}
    rows = []
    for key, original in matrix.items():
        # Ratings come from 08. Member 06 selects only where to inspect ND evidence.
        values = [clean(data[key][grades[s]]) for s in services]
        if set(values) - set(RATING_CATEGORIES):
            raise ValueError("Unexpected detail rating")
        evidence = []
        for j, (s, c) in enumerate(services.items(), 1):
            if clean(original[c]) == "ND":
                tokens = [clean(narratives[key][text[s]])]
                tokens.extend(clean(data[key][k]) for k in components[s])
                if set(tokens) != {"ND"}:
                    raise ValueError("Unexpected companion entry, withholding export")
                evidence.append([j, *tokens])
        rows.append([key_hash(key), " ".join(values), evidence])

    # Keep one JSON line per activity and preserve UTF-8 and LF across platforms.
    lines = [json.dumps(row, separators=(",", ":")) for row in rows]
    payload = json.dumps(out, indent=2).rstrip("}\n") + ',\n  "rows": [\n    '
    payload += ",\n    ".join(lines) + "\n  ]\n}\n"
    with destination.open("xb") as dest:
        dest.write(payload.encode("utf-8"))


def check(path):
    rows, columns, size, digest = load_matrix(DATA / "encore_dependency_raw.csv")
    receipt = json.loads((DATA / "encore_companion_check.json").read_text(encoding="utf-8"))
    archive = receipt.pop("original_members")
    if archive["06. Dependency mat ratings.csv"] != {"bytes": size, "sha256": digest}:
        raise ValueError("Ratings CSV differs from the archived receipt")
    info = json.loads(path.read_text(encoding="utf-8"))
    services = list(map(clean, columns))
    counts = info["component_counts"]
    if info["services"] != services or len(counts) != len(columns) or len(info["rows"]) != len(rows):
        raise ValueError("Mismatched services, component widths or activity count")
    grades, missing, links, components = Counter(), Counter(), Counter(), Counter()
    affected = 0
    for i, (activity, record) in enumerate(zip(rows, info["rows"]), 1):
        key, ratings, evidence = record
        if key != key_hash(activity[k] for k in METADATA_FIELDS):
            raise ValueError(f"Activity key mismatch at row {i}")
        values = [clean(activity[k]) for k in columns]
        if ratings.split() != values:
            raise ValueError(f"Grade mismatch at row {i}")
        grades.update(values)
        indexes = [j for j, value in enumerate(values, 1) if value == "ND"]
        if [entry[0] for entry in evidence] != indexes:
            raise ValueError(f"ND coordinates differ at row {i}")
        affected += bool(indexes)
        for j, narrative, *fields in evidence:
            if len(fields) != counts[j - 1] or narrative != "ND" or any(x != "ND" for x in fields):
                raise ValueError(f"Invalid ND evidence at row {i}, service {j}")
            missing[services[j - 1]] += 1
            links[narrative] += 1
            components.update(fields)

    observed = {
        "distribution_label_in_01_1.Overview_A9": info["overview_01_A9"],
        "workbook_label_in_08_Overview_F1": info["overview_08_F1"],
        "distinct_six_field_activity_keys": len({key for key, _, _ in info["rows"]}),
        "distinct_services": len(set(services)),
        "all_materiality_grades_matched_in_06_and_08": sum(grades.values()),
        "matched_grades_by_source_label": dict(grades),
        "activities_with_ND": affected,
        "ND_by_service": dict(missing),
        "file_03_narrative_entries_at_file_06_ND_cells": dict(links),
        "file_08_existing_nonrating_fields_at_file_06_ND_cells": dict(components),
    }
    if observed != receipt:
        raise ValueError("Extracted values differ from the archived summary")
    print(f"Bundled extract agrees with {sum(grades.values()):,} ratings, {sum(links.values())} "
          f"link markers and {sum(components.values())} component markers. "
          "Original companion files were not inspected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, nargs=2, metavar=("ORIGINALS", "NEW_FILE"),
                        help="Rebuild the extract from the four original files using openpyxl")
    args = parser.parse_args()
    if args.export:
        extract(*args.export)
        if args.export[1].read_bytes() != EXTRACT.read_bytes():
            raise SystemExit("Rebuilt extract differs from the bundled file.")
        print("Rebuilt extract matches the bundled file.")
    else:
        check(EXTRACT)
