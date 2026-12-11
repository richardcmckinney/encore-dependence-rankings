"""Cross-check per-cell consequences independently by substituting each admissible outcome."""
import argparse
import csv
from collections import Counter
from itertools import combinations
from pathlib import Path

from encore_input import ORDINAL_RATINGS, load_matrix


CULTURAL = {
    "Recreation related services", "Visual amenity services",
    "Education, scientific and research services", "Spiritual, artistic and symbolic services",
}
GRADE = {label: i for i, label in enumerate(ORDINAL_RATINGS)}
OUTCOMES = ("N/A", *ORDINAL_RATINGS)


def could_oppose(leader, follower, cultural):
    if "N/A" in (leader, follower) or cultural:
        return False
    leader_min = 0 if leader == "ND" else GRADE[leader]
    follower_max = 4 if follower == "ND" else GRADE[follower]
    return leader_min < follower_max


def check(input_path, table_path):
    rows, services, _, _ = load_matrix(input_path)
    observed = [[row[s].strip() for s in services] for row in rows]
    counts = Counter()
    for i, j in combinations(range(len(rows)), 2):
        a, b = observed[i], observed[j]
        differences = [GRADE[x]-GRADE[y] for x,y in zip(a,b) if x in GRADE and y in GRADE]
        if min(differences) >= 0 and max(differences) > 0:
            leader_id, follower_id = i, j
        elif max(differences) <= 0 and min(differences) < 0:
            leader_id, follower_id = j, i
        else:
            continue
        leader, follower = observed[leader_id], observed[follower_id]
        possible = [could_oppose(x, y, s.strip() in CULTURAL) for s,x,y in zip(services,leader,follower)]
        if not any(possible):
            continue
        for g, service in enumerate(services):
            cultural = service.strip() in CULTURAL
            outcomes = ("N/A", "VH") if cultural else OUTCOMES
            for side, activity in enumerate((leader_id, follower_id)):
                if observed[activity][g] != "ND":
                    continue
                for result in outcomes:
                    x,y = (result, follower[g]) if side==0 else (leader[g],result)
                    after = possible[:g] + [could_oppose(x,y,cultural)] + possible[g+1:]
                    code = "absent" if result=="N/A" else result
                    if not any(after):
                        counts[activity+1,service.strip(),"strict_"+code] += 1
                    if x in GRADE and y in GRADE and GRADE[x] < GRADE[y]:
                        counts[activity+1,service.strip(),"tradeoff_"+code] += 1
    verified = 0
    with table_path.open(encoding="utf-8",newline="") as handle:
        for row in csv.DictReader(handle):
            service = row["service"]
            for outcome in OUTCOMES:
                permitted = service not in CULTURAL or outcome in ("N/A","VH")
                code = "absent" if outcome=="N/A" else outcome
                for label in ("strict_"+code,"tradeoff_"+code):
                    if not permitted:
                        if row[label] != "":
                            raise ValueError(f"Inadmissible cultural outcome for {service}: {label}")
                    elif int(row[label]) != counts[int(row["row_id"]),service,label]:
                        raise ValueError(f"Mismatch at row {row['row_id']}, service {service}, {label}.")
                    else:
                        verified += 1
    print(f"Independently verified {verified} admissible conditional counts.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--table",type=Path,required=True)
    args=parser.parse_args()
    check(args.input, args.table)
