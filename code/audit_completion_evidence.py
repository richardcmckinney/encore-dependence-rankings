"""Classify fixed conflicts, enumerate one-cell grade changes and rank ND assessments.

This implementation enumerates all admissible local outcomes. It validates the
existing signed pair table and cross-checks each grade vulnerability result
against a separate test using tied grades and boundary grades facing ND.
"""
import argparse
import csv
import json
from collections import Counter
from itertools import combinations, product
from pathlib import Path

from encore_input import ORDINAL_RATINGS, load_matrix

CULTURE = {
    "Recreation related services", "Visual amenity services",
    "Education, scientific and research services", "Spiritual, artistic and symbolic services",
}
LABEL = ("N/A", *ORDINAL_RATINGS, "ND")
ABSENT, ND = 0, 6
STRICT = ("A", "B")


def read_table(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_table(path, data):
    with path.open("w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, list(data[0]))
        out.writeheader()
        out.writerows(data)


def candidates(v, cultural):
    if v != ND:
        return (v,)
    return (ABSENT, 5) if cultural else range(6)


def local(x, y, cultural, shared):
    signs = {0 if shared and ABSENT in (a, b) else (a > b) - (a < b)
             for a, b in product(candidates(x, cultural), candidates(y, cultural))}
    return (1 in signs, -1 in signs, signs == {1}, signs == {-1})


def classify(a, b, force_a, force_b):
    if a and b:
        return "<>"
    if a:
        return "A" if force_a else "A="
    if b:
        return "B" if force_b else "B="
    return "="


def assessment_priority(table, records, names, cultural):
    expected = {(i, names[g]) for i, r in enumerate(records, 1)
                for g, v in enumerate(r) if v == ND}
    if len(table) != len(expected) or {(int(r["row_id"]), r["service"]) for r in table} != expected:
        raise ValueError("Missing or duplicated ND cell in the conditional table.")
    rows = []
    for r in table:
        possible = candidates(ND, cultural[names.index(r["service"])])
        totals = {}
        for value in possible:
            code = "absent" if value == ABSENT else LABEL[value]
            totals[code] = int(r["strict_" + code]) + int(r["tradeoff_" + code])
        rows.append(dict(row_id=int(r["row_id"]), service=r["service"],
                         minimum=min(totals.values()), maximum=max(totals.values()), **totals))
    rows.sort(key=lambda r: (-r["minimum"], r["row_id"], r["service"]))
    # All six outcome columns are present even for two-outcome services.
    return [{**{k: r[k] for k in ("row_id", "service", "minimum", "maximum")},
             **{k: r.get(k, "") for k in ("absent", *ORDINAL_RATINGS)}} for r in rows]


def audit(raw, output):
    meta, fields, _, sha = load_matrix(raw)
    names = [s.strip() for s in fields]
    culture = [s in CULTURE for s in names]
    data = [[LABEL.index(row[k].strip()) for k in fields] for row in meta]
    if sum(culture) != 4 or any(v not in (ABSENT, 5, ND)
                               for r in data for v, c in zip(r, culture) if c):
        raise ValueError("Cultural-service rubric mismatch.")
    keys = list(product(range(7), range(7), (True, False)))
    shared = {k: local(*k, True) for k in keys}
    whole = {k: local(*k, False) for k in keys}
    neighbors = {x: tuple(v for v in (x-1, x+1) if 1 <= v <= 5) if 1 <= x <= 5 else ()
                 for x in range(7)}
    edits = {(i, g, v): Counter() for i, row in enumerate(data, 1)
             for g, x in enumerate(row) if not culture[g] for v in neighbors[x]}
    base = read_table(output / "encore_screening_pairs.csv")
    counts, profile, support = Counter(), Counter(), Counter()
    evidence = []
    for (i, j), d in zip(combinations(range(1, len(data)+1), 2), base, strict=True):
        left, right = data[i-1], data[j-1]
        coords = list(zip(left, right, culture))
        # Under independent cell completions, strict dominance is feasible for A
        # if A can win somewhere and B is nowhere strictly ahead for every outcome.
        pos, neg, a_forced, b_forced = map(sum, zip(*(whole[k] for k in coords)))
        possible_a, possible_b = bool(pos and not b_forced), bool(neg and not a_forced)
        full = classify(pos, neg, a_forced, b_forced)
        fixed_a = [g for g, (x, y, _) in enumerate(coords) if ND not in (x,y) and x > y]
        fixed_b = [g for g, (x, y, _) in enumerate(coords) if ND not in (x,y) and y > x]
        graded_a = [g for g in fixed_a if right[g] != ABSENT]
        graded_b = [g for g in fixed_b if left[g] != ABSENT]
        observed = classify(graded_a, graded_b, graded_a, graded_b)
        values = [shared[k] for k in coords]
        total = tuple(map(sum, zip(*values)))
        before = classify(*total)
        if (i, j, observed, before, full) != (int(d["row_A"]), int(d["row_B"]),
                                              d["observed"], d["shared_rubric"], d["all25_rubric"]):
            raise ValueError(f"Signed pair classification differs at {i}, {j}.")
        if full == "<>":
            if fixed_a and fixed_b:
                group = "opposing grades" if graded_a and graded_b else "opposition requires absence"
            elif possible_a and possible_b:
                group = "either dominance feasible"
            elif possible_a or possible_b:
                group = "one dominance feasible"
            else:
                raise ValueError("Two-sided pair lacks a witness or feasible dominance.")
        elif full == "=":
            group = "fixed tie"
        elif full in STRICT:
            group = "strict"
        else:
            group = "one-sided with possible tie"
        profile[group] += 1
        if before in STRICT:
            counts["original_strict"] += 1
            support.update((i, j))
            if full == "<>":
                counts["shared_strict_to_persistent" if fixed_a and fixed_b else
                       "shared_strict_to_recoverable"] += 1
        if observed in STRICT and before == "<>":
            counts["observed_strict_lost_to_ND"] += 1

        # Each edit contributes to one and the same scenario for all partners.
        # A service with a documented absence as counterpart contributes zero
        # before and after. Those incidences are counted, too.
        witnesses = {}
        for g, (x, y, cultural) in enumerate(coords):
            if cultural:
                continue
            a, b, u, v = (n - m for n, m in zip(total, values[g]))
            for row, old, opposite in ((i, x, y), (j, y, x)):
                for new in neighbors[old]:
                    tally = edits[row, g, new]
                    tally["incident"] += 1
                    s, t, f, h = shared[new, y, False] if row == i else shared[x, new, False]
                    after = classify(a+s, b+t, u+f, v+h)
                    if after == before:
                        continue
                    if before in STRICT and after in STRICT:
                        tally["flipped"] += 1
                    elif before in STRICT:
                        kind = "ND" if opposite == ND else "graded"
                        tally["lost_" + kind] += 1
                        witnesses.setdefault(kind, (row, names[g], LABEL[new]))
                        if after == "<>":
                            witnesses["opposite_" + kind] = True
                    elif after in STRICT:
                        tally["gained"] += 1
        if before in STRICT:
            winner, other = (left, right) if before == "A" else (right, left)
            differences = [x-y for x, y, c in zip(winner, other, culture)
                           if not c and 1 <= x <= 5 and 1 <= y <= 5]
            # An adverse one-step edit can break a tie or remove a sole one-step lead.
            joint_fail = 0 in differences or differences == [1]
            # An edit against ND can open a new adverse direction only at
            # a boundary. The leader's VH can fall or the follower's VL rise.
            nd_fail = any((x, y) in ((5, ND), (ND, 1)) and not c
                          for x, y, c in zip(winner, other, culture))
            if (joint_fail, nd_fail) != ("graded" in witnesses, "ND" in witnesses):
                raise ValueError(f"Margin and enumeration disagree at {i}, {j}.")
            counts["survive_jointly_graded"] += not joint_fail
            counts["opposite_possible_jointly_graded"] += "opposite_graded" in witnesses
            counts["survive_all_edits"] += not joint_fail and not nd_fail
            counts["additional_losses_only_against_ND"] += nd_fail and not joint_fail
        rec = dict(row_A=i, row_B=j, whole_class=group, whole_feasible_A=int(possible_a),
                   whole_feasible_B=int(possible_b), shared_rubric=before,
                   known_A_lead=names[(graded_a or fixed_a)[0]] if fixed_a else "",
                   known_B_lead=names[(graded_b or fixed_b)[0]] if fixed_b else "")
        for key in ("graded", "ND"):
            row_id, name, grade = witnesses.get(key, ("", "", ""))
            rec.update({key+"_edit_row": row_id, key+"_edit_service": name, key+"_edit_to": grade})
        evidence.append(rec)

    scenarios = []
    n = counts["original_strict"]
    for (i, g, v), tally in edits.items():
        if tally["incident"] != len(data)-1:
            raise ValueError("Incomplete incident pair enumeration.")
        lost = tally["lost_graded"] + tally["lost_ND"]
        scenarios.append(dict(row_id=i, service=names[g], from_grade=LABEL[data[i-1][g]],
                              to_grade=LABEL[v], lost=lost, lost_counterpart_graded=tally["lost_graded"],
                              lost_counterpart_ND=tally["lost_ND"], gained=tally["gained"],
                              strict_direction_flips=tally["flipped"],
                              retained_original_strict=n-lost-tally["flipped"],
                              updated_strict_total=n-lost+tally["gained"]))
    priorities = assessment_priority(read_table(output / "encore_rubric_cell_outcomes.csv"),
                                     data, names, culture)
    write_table(output / "encore_comparison_evidence.csv", evidence)
    write_table(output / "encore_grade_edits.csv", scenarios)
    write_table(output / "encore_assessment_priority.csv", priorities)
    persistent = profile["opposing grades"] + profile["opposition requires absence"]
    report = dict(input_sha256=sha, whole_profile=dict(profile),
                  whole_persistent=persistent,
                  whole_individually_attainable_strict=len(base)-persistent-profile["fixed tie"],
                  shared_pair_counts=dict(counts),
                  shared_edit_scenarios=dict(eligible_cells=len({(i,g) for i,g,v in edits}),
                    edits=len(edits), incidences=sum(t["incident"] for t in edits.values()),
                    max_original_strict_incidence=max(support.values()),
                    max_lost=max(r["lost"] for r in scenarios),
                    min_original_retained=min(r["retained_original_strict"] for r in scenarios),
                    min_total=min(r["updated_strict_total"] for r in scenarios),
                    max_total=max(r["updated_strict_total"] for r in scenarios),
                    strict_reversals=sum(r["strict_direction_flips"] for r in scenarios)),
                  shared_assessment_yield=dict(eligible_cells=len(priorities),
                    positive_minimum=sum(r["minimum"] > 0 for r in priorities),
                    maximin=[r for r in priorities if r["minimum"] == priorities[0]["minimum"]]))
    (output / "encore_completion_evidence.json").write_text(
        json.dumps(report, sort_keys=True, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True,
                        help="Directory with regenerated signed pair and cell outcome tables.")
    args = parser.parse_args()
    audit(args.input, args.output_dir)
