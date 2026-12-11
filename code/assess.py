# SPDX-License-Identifier: MIT
"""Whole-profile screening after a single observation, with other ND cells free.

Python 3.10+, standard library. Rows start at 1 after the CSV header. Services
start at 1 after six metadata columns. Repeated and reversed pairs count once.
The chosen observation set is fixed before any readings, with no probabilities
or costs. No maximization assumption is imposed on the true completion.
"""
import argparse
import csv
import hashlib
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHA = '1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9'
GRADES = ('N/A', 'VL', 'L', 'M', 'H', 'VH')
SEVEN = {(22, 23), (22, 24), (23, 24), (140, 141), (243, 245), (243, 246), (245, 246)}


def label(cell):
    return 'R%dS%d' % cell


def bits(k, grade):
    # Each service occupies five bits. Grade g reaches the first g thresholds.
    return ((1 << grade) - 1) << (5 * (k - 1))


def dominates(x, y):
    return x != y and x & y == y  # strict inclusion of threshold sets


def action(lo, hi, other_lo, other_hi):
    """Endpoints are jointly attainable for a given pair."""
    if dominates(lo, other_hi):
        return 'first'
    if dominates(other_lo, hi):
        return 'second'
    if not dominates(hi, other_lo) and not dominates(other_hi, lo):
        return 'defer'
    return 'open'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT / 'data/encore_dependency_raw.csv')
    parser.add_argument('--pair', type=int, nargs=2, metavar=('I', 'J'), action='append',
                        help='one target pair, repeat for a list (default all pairs)')
    parser.add_argument('--output', type=Path, help='new CSV of one-cell yields for every grade')
    parser.add_argument('--stability', type=Path, help='check the seven targets against optimal_stability.csv')
    args = parser.parse_args()
    if hashlib.sha256(args.input.read_bytes()).hexdigest() != SHA:
        parser.error('expected the unchanged September 2025 dependency ratings CSV')
    with args.input.open(encoding='utf-8-sig', newline='') as f:
        header, *rows = csv.reader(f)
    data = {i: {k: None if v == 'ND' else GRADES.index(v)
                for k, v in enumerate(row[6:], 1)} for i, row in enumerate(rows, 1)}
    unknown = [(i, k) for i in data for k, v in data[i].items() if v is None]
    low = {i: sum(bits(k, g or 0) for k, g in row.items()) for i, row in data.items()}
    high = low.copy()
    for i, k in unknown:
        high[i] |= bits(k, 5)

    def required(pairs):
        # For unknown i,k, weak i >= j is feasible on the other services iff
        # high[i] contains low[j]. If j,k can be positive, hold that value fixed
        # and switch i,k from VH to absence. This changes the action, even when
        # the other services tie. The reverse weak order uses j,k below VH.
        # Conversely the other services must admit a weak order (a fixed
        # conflict always defers). To change a strict background order the
        # focal difference must oppose it. If all other grades can tie, at
        # least one of the two tests always succeeds. Independence
        # lets all nonpivotal cells vary one at a time without changing output.
        needed = set()
        for a, b in pairs:
            for i, j in ((a, b), (b, a)):
                ge = high[i] & low[j] == low[j]
                le = high[j] & low[i] == low[i]
                for k, g in data[i].items():
                    if g is None and ((ge and data[j][k] != 0) or (le and data[j][k] != 5)):
                        needed.add((i, k))
        return needed

    if args.stability:
        with args.stability.open(encoding='utf-8-sig', newline='') as f:
            found = {(int(r['row_i']), int(r['row_j'])) for r in csv.DictReader(f)
                     if r['i_dominates'] == r['j_dominates'] == '1' and r['can_be_unordered'] == '0'}
        if found != SEVEN:
            parser.error('the stability table disagrees with the seven named targets')
    panel = required(SEVEN)
    touched = {i for p in SEVEN for i in p}
    if any(low[i] != low[j] for i, j in SEVEN) or panel != {c for c in unknown if c[0] in touched}:
        raise ValueError('seven-pair tie argument failed')
    print('Table 3 targets (classification established separately):', sorted(SEVEN))
    print('All seven tie at absence. Raising any one listed entry to VH breaks at least one tie.')
    print('Necessary and sufficient fixed list (%d):' % len(panel), *map(label, sorted(panel)))
    print('Steel vs coke ovens, steel dilution N/A, VL, L, M, H, VH:')
    title = {'first': 'steel', 'second': 'coke ovens', 'defer': 'defer', 'open': 'open'}
    steel = [low[70] | bits(7, g) for g in range(6)]
    print(' ', [title[action(v, v, low[74], high[74])] for v in steel])

    pairs = {tuple(sorted(p)) for p in args.pair} if args.pair else set(combinations(data, 2))
    if any(i not in data or j not in data or i == j for i, j in pairs):
        parser.error('use two distinct data rows from 1 through 271')
    prior = {(i, j) for i, j in pairs if action(low[i], high[i], low[j], high[j]) == 'open'}
    needed = required(prior)
    print('Target pairs:', len(pairs), 'initially open:', len(prior), 'fixed list size:', len(needed))
    if args.pair:
        print('Required entries:', *map(label, sorted(needed)))
    incident = {i: set() for i in data}
    for i, j in prior:
        incident[i].add(j)
        incident[j].add(i)
    records = []
    for rule in ('cultural', 'broad'):
        counts = {}
        for i, k in unknown:
            outcomes = (0, 5) if rule == 'cultural' and k >= 22 else range(6)
            strict, settled = [], []
            for g in outcomes:
                lo = low[i] | bits(k, g)
                hi = (high[i] & ~bits(k, 5)) | bits(k, g)
                results = {j: action(lo, hi, low[j], high[j]) for j in incident[i]}
                strict.append({j for j, v in results.items() if v in ('first', 'second')})
                settled.append({j for j, v in results.items() if v != 'open'})
            s, t = list(map(len, strict)), list(map(len, settled))
            counts[i, k] = (s, t, len(set.intersection(*strict)), len(set.intersection(*settled)))
            for g, ns, nt in zip(outcomes, s, t):
                row = rows[i-1]
                records.append([rule, label((i, k)), (row[4] or row[3]).strip(), header[k+5].strip(),
                                GRADES[g], ns, nt-ns, nt, min(s), min(t), *counts[i, k][2:]])
        print(rule, 'in grade order N/A, VL, L, M, H, VH (cultural restriction uses N/A and VH)')
        for n, goal in enumerate(('strict priorities', 'settled actions including deferral')):
            best = max(min(v[n]) for v in counts.values())
            print('Best guaranteed count of new', goal, '=', best)
            if best:
                for c, v in counts.items():
                    if min(v[n]) == best:
                        print(' ', label(c), 'strict', v[0], 'settled', v[1])
            print('Largest number of identical counterparts newly resolved at every grade for this goal:',
                  max(v[n+2] for v in counts.values()))
    if args.output:
        with args.output.open('x', encoding='utf-8', newline='') as f:
            out = csv.writer(f, lineterminator='\n')
            out.writerow(['rule', 'cell', 'activity', 'service', 'outcome', 'new_strict', 'new_defer',
                          'new_settled', 'min_strict', 'min_settled', 'common_strict', 'common_settled'])
            out.writerows(records)


if __name__ == '__main__':
    main()
