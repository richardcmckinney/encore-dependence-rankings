# SPDX-License-Identifier: MIT
"""Smallest fixed assessment lists for whole-profile comparisons, without assuming maximality.

Uses only the standard library. Run verify.py --save results first in the repository.
The optimization results select the targets. They impose no constraints on grades.
"""
import argparse
from collections import Counter
import csv
from itertools import combinations
import json
from pathlib import Path

from assess import action, bits, GRADES, label
from encore_input import load_matrix

ROOT = Path(__file__).resolve().parents[1]


def targets(path):
    groups = {name: set() for name in ('always_strict_reversible', 'reversible', 'variable', 'excluded')}
    with path.open(encoding='utf-8-sig', newline='') as file:
        for r in csv.DictReader(file):
            pair = int(r['row_i']), int(r['row_j'])
            a, b, z = [int(r[k]) for k in ('i_dominates', 'j_dominates', 'can_be_unordered')]
            if a and b:
                groups['reversible'].add(pair)
                if not z:
                    groups['always_strict_reversible'].add(pair)
            if a + b + z > 1:
                groups['variable'].add(pair)
            if not (a or b):
                groups['excluded'].add(pair)
    return groups


def pivotal(i, j, bounds):
    # Record the number of forced differences against each potential order.
    # At a missing entry both endpoints, absence and VH, are feasible.
    # Weak dominance on the other services plus a vulnerable comparison in
    # the focal service is equivalent to a strict change or loss of an action.
    lo, hi = bounds[i]
    lower, upper = bounds[j]
    ge = all(x >= y for x, y in zip(hi, lower))
    le = all(x <= y for x, y in zip(lo, upper))
    for k, (x, y, a, b) in enumerate(zip(lo, hi, lower, upper), 1):
        if x != y and ((ge and b > 0) or (le and a < 5)):
            yield (i, k)


def make_list(group, essential):
    cells = set().union(*(essential[p] for p in group))
    return {'pairs': len(group), 'incidences': sum(len(essential[p]) for p in group),
            'size': len(cells), 'cells': [label(c) for c in sorted(cells)]}


def study(stability, pairs=(), export=None):
    raw, services, _, digest = load_matrix(ROOT / 'data/encore_dependency_raw.csv')
    rows = {i: [None if r[k].strip() == 'ND' else GRADES.index(r[k].strip()) for k in services]
            for i, r in enumerate(raw, 1)}
    bounds = {i: ([x if x is not None else 0 for x in row], [x if x is not None else 5 for x in row])
              for i, row in rows.items()}
    low = {i: sum(bits(k, x) for k, x in enumerate(lo, 1)) for i, (lo, _) in bounds.items()}
    high = {i: sum(bits(k, x) for k, x in enumerate(hi, 1)) for i, (_, hi) in bounds.items()}
    essential = {(i, j): sorted([*pivotal(i, j, bounds), *pivotal(j, i, bounds)])
                 for i, j in combinations(rows, 2)}
    groups = targets(stability)
    groups['open'] = {p for p, v in essential.items() if v}
    if pairs:
        if any(i not in rows or j not in rows or i == j for i, j in pairs):
            raise ValueError('Expected distinct row numbers from 1 through 271.')
        groups['selected'] = {tuple(sorted(p)) for p in pairs}
    counts = Counter(map(len, essential.values()))
    summary = {'matrix_sha256': digest, 'distribution_of_required_counts': dict(sorted(counts.items())),
               'unique_minimum_lists': {n: make_list(g, essential) for n, g in groups.items()}}
    if export:
        with export.open('x', encoding='utf-8', newline='') as file:
            writer = csv.writer(file, lineterminator='\n')
            writer.writerow(('row_i', 'row_j', 'number_required', 'required_cells'))
            for (i, j), cells in essential.items():
                writer.writerow((i, j, len(cells), '|'.join(map(label, cells))))
    prior = {p: action(low[p[0]], high[p[0]], low[p[1]], high[p[1]]) for p in essential}
    if groups['open'] != {p for p, status in prior.items() if status == 'open'}:
        raise ValueError('Inconsistent set of open targets')
    # Evaluate each grade against all 270 incident pairs, including settled
    # ones, which cannot be reopened by restricting the set of completions.
    summary['single_observations'] = {}
    for rule in ('cultural', 'broad'):
        totals = {name: {} for name in ('variable', 'reversible', 'open')}
        checks = 0
        for i, row in rows.items():
            incident = {j: tuple(sorted((i, j))) for j in rows if i != j}
            for k, old in enumerate(row, 1):
                if old is not None:
                    continue
                domain = (0, 5) if rule == 'cultural' and k >= 22 else range(6)
                scores = {name: [] for name in totals}
                for g in domain:
                    l = low[i] | bits(k, g)
                    h = high[i] & ~bits(k, 5) | bits(k, g)
                    outcomes = {p: action(l, h, low[j], high[j]) for j, p in incident.items()}
                    checks += len(outcomes)
                    if any(v == 'open' and prior[p] != 'open' for p, v in outcomes.items()):
                        raise ValueError('Prior action reopened')
                    closed = {p for p, v in outcomes.items() if prior[p] == 'open' and v != 'open'}
                    for name in scores:
                        scores[name].append(len(closed & groups[name]))
                for name in totals:
                    totals[name][label((i, k))] = scores[name]
        results = {'incident_pair_outcomes': checks}
        for name, scores in totals.items():
            best = max(map(min, scores.values()))
            results[name] = {'most_settled_in_any_outcome': max(map(max, scores.values())),
                             'largest_guaranteed_count': best,
                             'leaders_if_positive': {c: v for c, v in scores.items() if best and min(v) == best}}
        summary['single_observations'][rule] = results
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stability', type=Path, default=ROOT / 'expected_outputs/optimal_stability.csv')
    parser.add_argument('--pair', type=int, nargs=2, action='append', metavar=('I', 'J'))
    parser.add_argument('--export', type=Path, help='Write all 36,585 minimum lists to a new CSV')
    args = parser.parse_args()
    if not args.stability.is_file():
        parser.error('Use --stability results/optimal_stability.csv after python3 verify.py --save results')
    print(json.dumps(study(args.stability, args.pair, args.export), indent=2))
