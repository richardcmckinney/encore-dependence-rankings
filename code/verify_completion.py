"""Certify the exact maximum count of strict whole profiles in one completion.

python3 code/verify_completion.py --input data/encore_dependency_raw.csv \
    --certificate data/completion_certificate.json --output results

The JSON lists all missing entries in row-major order. Values are ordinal
indices 0 = absent and 1..5 = VL through VH. Pairs index data rows from zero.
Each conflicts group contains two pairs, each oriented from higher to lower
by at least one known comparison. Each forced_ties group starts with the
would-be tied pair and follows with the oriented pairs that force the tie.
Two clusters list each row together with oriented pairs constraining its
possible profiles. The last argument below uses the pigeonhole principle.
This verifier uses integer comparisons only. The witness is a mathematical
construction and must not be interpreted as recovered ENCORE observations.
"""
import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path


def require(test, message):
    if not test:
        raise ValueError(message)


def signs(a, b):
    """Directions implied by fixed entries, before filling any unknowns."""
    return {(x > y) - (x < y) for x, y in zip(a, b) if min(x, y) >= 0} - {0}


def write_csv(path, header, records):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(records)


def verify(source, certificate, output):
    require(hashlib.sha256(source.read_bytes()).hexdigest() ==
            "1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9",
            "Expected pinned raw ENCORE dependency CSV")
    with source.open(encoding="utf-8-sig", newline="") as file:
        header, *rows = csv.reader(file)
    labels = ("N/A", "VL", "L", "M", "H", "VH")
    raw = [[-1 if v.strip() == "ND" else labels.index(v.strip())
            for v in row[6:]] for row in rows]
    pairs = list(itertools.combinations(range(len(raw)), 2))
    cells = [(i, k) for i, row in enumerate(raw) for k, g in enumerate(row) if g < 0]
    proof = json.loads(certificate.read_text(encoding="utf-8"))
    witness = [r[:] for r in raw]
    assign = proof["assignment"]
    require(len(cells) == len(assign) == 363, "Incorrect witness length")
    for (i, k), x in zip(cells, assign):
        require(type(x) is int and x in (range(6) if k < 21 else (0, 5)),
                "Inadmissible witness value")
        witness[i][k] = x
    attainable = sum(len(signs(witness[i], witness[j])) == 1 for i, j in pairs)
    candidates, mixed, fixed_ties = set(), 0, 0
    for i, j in pairs:
        directions = signs(raw[i], raw[j])
        if len(directions) == 2:
            mixed += 1
        elif not directions and -1 not in raw[i] + raw[j]:
            fixed_ties += 1
        else:
            candidates.add((i, j))

    used = set()
    for category in ("conflicts", "forced_ties"):
        for group in proof[category]:
            # No unordered pair may be charged for the same loss twice.
            for i, j in group:
                key = (min(i, j), max(i, j))
                require(key in candidates and key not in used, "Invalid or reused pair")
                used.add(key)
            # For a strict comparison to survive, all its coordinates must
            # agree weakly with the fixed direction. Propagate only the bounds
            # given directly by known cells of the other activity.
            lower, upper = {}, {}
            constraints = group if category == "conflicts" else group[1:]
            for i, j in constraints:
                require(signs(raw[i], raw[j]) == {1}, "Direction not forced")
                for k, (x, y) in enumerate(zip(raw[i], raw[j])):
                    if x < 0 <= y:
                        lower[i, k] = max(lower.get((i, k), 0), y)
                    if y < 0 <= x:
                        upper[j, k] = min(upper.get((j, k), 5), x)
            if category == "conflicts":
                require(len(group) == 2 and any(lower[c] > upper.get(c, 5) for c in lower),
                        "Contradiction missing")
            else:
                i, j = group[0]
                for k in range(25):
                    possible = set()
                    for r in (i, j):
                        x = raw[r][k]
                        if x >= 0:
                            possible.add(x)
                        else:
                            possible.update([lower.get((r, k), 0), upper.get((r, k), 5)])
                    require(len(possible) == 1, "Tie not forced on all services")

    # The pigeonhole principle gives a stronger certificate for larger
    # clusters. If an anchor comparison fails for a row, charge one loss to
    # that comparison. If all its anchors hold, count the row in a small
    # common profile set. Every excess row in that set creates at least one
    # tied pair. Each anchor and every within-cluster pair is reserved once.
    cluster_losses = 0
    cluster_counts = []
    for cluster in proof["clusters"]:
        profiles = set()
        activities = [r for r, _ in cluster]
        require(len(set(activities)) == len(activities), "Repeated activity")
        for i, j in itertools.combinations(activities, 2):
            key = (min(i, j), max(i, j))
            require(key in candidates and key not in used, "Invalid or reused internal pair")
            used.add(key)
        for r, anchors in cluster:
            lo = [max(0, x) for x in raw[r]]
            hi = [5 if x < 0 else x for x in raw[r]]
            for i, j in anchors:
                key = (min(i, j), max(i, j))
                require(key in candidates and key not in used, "Invalid or reused anchor")
                used.add(key)
                require(r in (i, j) and signs(raw[i], raw[j]) == {1},
                        "Invalid anchor direction")
                for k in range(25):
                    if i == r and raw[j][k] >= 0:
                        lo[k] = max(lo[k], raw[j][k])
                    if j == r and raw[i][k] >= 0:
                        hi[k] = min(hi[k], raw[i][k])
            # A superset of possible profiles suffices for an upper bound.
            options = [range(x, y + 1) for x, y in zip(lo, hi)]
            count = 1
            for values in options:
                count *= len(values)
            require(count <= 3, "Anchor profile set exceeds the reported size")
            profiles.update(itertools.product(*options))
        cluster_counts.append((len(activities), len(profiles)))
        cluster_losses += max(0, len(activities) - len(profiles))
    require(cluster_counts == [(4, 2), (5, 3)], "Unexpected cluster counts")
    upper_bound = (len(candidates) - len(proof["conflicts"])
                   - len(proof["forced_ties"]) - cluster_losses)
    summary = dict(total_pairs=len(pairs), permanent_tradeoffs=mixed,
                   complete_ties=fixed_ties, pairwise_ceiling=len(candidates),
                   conflicting_groups=len(proof["conflicts"]),
                   forced_tie_groups=len(proof["forced_ties"]),
                   cluster_losses=cluster_losses,
                   feasible_count=attainable, upper_bound=upper_bound,
                   gap=upper_bound - attainable)
    require(list(summary.values()) == [36585, 25641, 117, 10827, 245, 71, 4, 10507, 10507, 0],
            "Certificate does not reproduce the reported results")
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "simultaneous_completion.csv", summary.keys(), [summary.values()])
    write_csv(output / "completion_witness.csv",
              ["row_id", "ISIC_code", "service", "hypothetical_assignment"],
              [(i + 1, rows[i][0], header[k + 6].strip(), labels[witness[i][k]]) for i, k in cells])
    print("Verified lower and upper bounds on simultaneous whole-profile maximum", attainable, upper_bound)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("input", "certificate", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    verify(args.input, args.certificate, args.output)
