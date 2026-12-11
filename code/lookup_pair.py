"""Retrieve the published pair verdicts and decode the underlying service evidence by row ID."""
import argparse
import csv
import json
from encore_input import load_matrix
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def stability(first, second, out):
    with (out / "optimal_stability.csv").open(encoding="utf-8", newline="") as src:
        r = next((r for r in csv.DictReader(src)
                  if (int(r["row_i"]), int(r["row_j"])) == (first, second)), None)
    if r is None:
        status = "No admissible completion can strictly order this pair."
        leaders = []
        nonstrict = True
    else:
        leaders = [x for x, col in ((first, "i_dominates"), (second, "j_dominates"))
                   if r[col] == "1"]
        nonstrict = r["can_be_unordered"] == "1"
        if not leaders:
            status = "A strict order is possible, but no maximum-coverage completion attains it."
        elif len(leaders) == 2:
            status = ("Sometimes strict" if nonstrict else "Always strict") + ", either direction possible."
        elif nonstrict:
            status = f"Sometimes strict, with row {leaders[0]} higher whenever strict."
        else:
            status = f"Always strict, with row {leaders[0]} higher."
    return {"rows": [first, second], "possible_leaders": leaders,
            "tie_or_tradeoff_possible": nonstrict, "interpretation": status,
            "scope": "Hypothetical maximum coverage under the 25-service convention. These are dependence comparisons."}


def lookup(first, second, source, out):
    if not 1<=first<second<=271:
        raise ValueError("Supply two ascending source-row IDs from 1 to 271 (see encore_activity_keys.csv).")
    load_matrix(source)
    with (out/'encore_screening_pairs.csv').open(encoding='utf-8',newline='') as src:
        row=next(r for r in csv.DictReader(src) if r['row_A']==str(first) and r['row_B']==str(second))
    with source.open(encoding='utf-8-sig',newline='') as src:
        raw=list(csv.DictReader(src))
    a,b=raw[first-1],raw[second-1]; headers=list(a); service_keys=headers[6:]
    def decoded(mask):
        return [k.strip() for i,k in enumerate(service_keys) if int(mask,16)&(1<<i)]
    with (out / "encore_comparison_evidence.csv").open(encoding="utf-8", newline="") as src:
        witnesses = next(r for r in csv.DictReader(src)
                         if (int(r["row_A"]), int(r["row_B"])) == (first, second))
    with (out / "encore_reversal_pairs.csv").open(encoding="utf-8", newline="") as src:
        reversal = next((r for r in csv.DictReader(src) if
                         {int(r["shared_leader_row_id"]), int(r["composite_leader_row_id"])}
                         == {first, second}), None)
    return {'activity_A':{k.strip():a[k].strip() for k in headers[:6]},'activity_B':{k.strip():b[k].strip() for k in headers[:6]},
            'maximum_coverage':stability(first,second,out),
            'decisions':{k:(decoded(v) if k.endswith('_mask') else v) for k,v in row.items()},
            'whole_profile_and_grade_edit_evidence':witnesses,
            'composite_reversal_if_present':reversal,
            'grades_A_and_B_by_service':{k.strip():[a[k].strip(),b[k].strip()] for k in service_keys}}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('row_A',type=int);p.add_argument('row_B',type=int)
    p.add_argument("--input", type=Path, default=ROOT/"data"/"encore_dependency_raw.csv")
    p.add_argument("--results", type=Path, default=ROOT/"expected_outputs")
    a=p.parse_args()
    try: print(json.dumps(lookup(a.row_A,a.row_B,a.input,a.results),indent=2))
    except (OSError, ValueError) as e: p.error(str(e))
