"""Independently cross-check all optimum counts and individual pair verdicts.

Run after verify_completion.py and check_optimal_stability.py. This verifier
uses sign-set filtering and variable elimination on the objective itself,
without the first checker's recursive enumeration or component scheduling.
"""
import argparse
import csv
import functools
import hashlib
import itertools
import json
import math
from pathlib import Path



def require(test, message):
    if not test:
        raise ValueError(message)



def rank(x, y):
    """One bit for each direction. Bitwise OR over coordinates gives 0 (tie), 3
    (mixed), 1 or 2 (strict).
    """
    return int(x > y) + 2 * int(y > x)


@functools.lru_cache(None)
def signs(X, Y):
    return frozenset((rank(x, y) for x, y in itertools.product(X, Y)))


@functools.lru_cache(None)
def join(s, t):
    return frozenset((x | y for x, y in itertools.product(s, t)))


Z = frozenset([0])


def possibilities(s):
    return {x if x in (1, 2) else 0 for x in functools.reduce(join, s, Z)}


def state(e):
    a, b = e
    parts = [signs(x, y) for x, y in zip(D[a], D[b])]
    return possibilities(parts)


def restrict(e, want):
    """Keep a grade iff it supports the required strictness against some settings of
    the other coordinates. Prefix and suffix bit sets exclude the coordinate
    currently being tested.
    """
    a, b = e
    parts = [signs(x, y) for x, y in zip(D[a], D[b])]
    pre = [Z]
    for part in parts:
        pre.append(join(pre[-1], part))
    post = Z
    for k in range(24, -1, -1):
        rest = join(pre[k], post)
        post = join(post, parts[k])
        valid = {s for s in parts[k] if any((((s | t) in (1, 2)) == want for t in rest))}
        if valid != parts[k]:
            allowed = [(x, y) for x, y in itertools.product(D[a][k], D[b][k]) if rank(x, y) in valid]
            require(allowed, 'Empty grade domain')
            D[a][k], D[b][k] = map(frozenset, zip(*allowed))


def norm(e):
    return tuple(sorted(e))


def initialize(wide):
    levels = ('N/A', 'VL', 'L', 'M', 'H', 'VH')
    global D, rawcand, edgegroups
    def domain(k, v):
        if v != 'ND':
            return frozenset([levels.index(v)])
        return frozenset(range(6)) if wide or k < 21 else frozenset((0, 5))
    D = [[domain(k, v) for k, v in enumerate(r[6:])] for r in raw]
    rawcand = [e for e in P if state(e) != {0}]
    edgegroups = [({norm(e) for e in group}, 1) for group in proof['conflicts'] + proof['forced_ties']]
    for cluster in proof['clusters']:
        anchors = {norm(e) for r, rr in cluster for e in rr}
        interior = {norm(e) for e in itertools.combinations([r for r, _ in cluster], 2)}
        edgegroups.append((anchors | interior, 2))
    rest = set(rawcand).difference(*(x[0] for x in edgegroups))
    edgegroups.extend([({e}, 0) for e in sorted(rest)])


def prune():
    """The verified upper certificate partitions candidate pairs. Every optimal
    solution attains each block budget, so once the allowable losses or wins
    are spent we can filter all remaining comparisons in that block.
    """
    fixed = {}
    while True:
        size = sum((len(c) for row in D for c in row))
        states = {e: state(e) for e in rawcand}
        for g, b in edgegroups:
            definite = {e for e in g if 0 not in states[e]}
            impossible = {e for e in g if states[e] == {0}}
            require(len(definite) <= len(g) - b and len(impossible) <= b, 'Inconsistent loss budget')
            for e in g - definite - impossible:
                if len(impossible) == b:
                    fixed[e] = True
                if len(definite) == len(g) - b:
                    fixed[e] = False
        for e, want in fixed.items():
            if len(states[e]) > 1:
                restrict(e, want)
        if sum((len(c) for row in D for c in row)) == size:
            break
    return (fixed, states)


def optima(wide):
    """Maximize the direct count of strict orders over reduced domains. Each table
    entry contains a score, its assignment multiplicity and a set of distinct
    sign patterns packed in two-bit slots.
    """
    initialize(wide)
    fixed, states = prune()
    pos = {}

    def vid(v):
        if v not in pos:
            pos[v] = len(pos)
        return pos[v]
    baseline = {}
    factors = []

    def assignments(scope):
        return itertools.product(*(sorted(D[i][k]) for i, k in scope))
    neutral = (0, 1, {0})

    def subdomain(i, k, x):
        return frozenset([x[i, k]]) if (i, k) in x else D[i][k]
    # A direction known to be strict in a maximizer requires only per-service
    # checks against adverse grades. Every remaining uncertain pair contributes
    # its actual dominance payoff as a factor over all relevant cells.
    for e, options in states.items():
        i, j = e
        if len(options) == 1:
            baseline[e] = options
            continue
        sg = [signs(a, b) for a, b in zip(D[i], D[j])]
        confirmed = any((q == {1} or q == {2} for q in sg))
        if fixed.get(e) and confirmed:
            require(len(options - {0}) == 1, 'Direction not determined')
            baseline[e] = options - {0}
            v = next(iter(options - {0}))
            for k, q in enumerate(sg):
                if 3 - v in q:
                    scope = tuple(((r, k) for r in e if len(D[r][k]) > 1))
                    vals = {}
                    for a in assignments(scope):
                        z = dict(zip(scope, a))
                        local = signs(subdomain(i, k, z), subdomain(j, k, z))
                        if 3 - v not in local:
                            vals[a] = neutral
                    factors.append((scope, vals))
            continue
        scope = tuple(((r, k) for r in e for k in range(25) if len(D[r][k]) > 1 and len(sg[k]) > 1))
        vals = {}
        for a in assignments(scope):
            z = dict(zip(scope, a))
            obj = possibilities((signs(subdomain(i, k, z), subdomain(j, k, z)) for k in range(25)))
            require(len(obj) == 1, 'Missing variable in factor')
            x = next(iter(obj))
            vals[a] = (int(x != 0), 1, {x << (2 * vid(e))})
        factors.append((scope, vals))
    free = {(i, k) for i, row in enumerate(D) for k, t in enumerate(row) if len(t) > 1}
    score = sum((z != {0} for z in baseline.values()))
    n = 1
    patterns = 1
    supports = [set() for e in pos]
    # Join all factors touching one cell and maximize over that cell.
    # Choose the smallest Cartesian product first. This affects cost only.
    # At equal scores, sum assignment counts and merge pattern sets.
    while free:
        neigh = {v: {v} for v in free}
        for s, t in factors:
            for i in s:
                neigh[i].update(s)
        size = lambda v: math.prod((len(D[i][j]) for i, j in neigh[v]))
        v = min(free, key=lambda v: (size(v), v))
        free.remove(v)
        scope = tuple(sorted(neigh[v] - {v})) + (v,)
        batch = [([scope.index(x) for x in s], t) for s, t in factors if v in s]
        factors = [(s, t) for s, t in factors if v not in s]
        f = {}
        for a in assignments(scope):
            vals = [t.get(tuple((a[j] for j in shifts))) for shifts, t in batch]
            if not all(vals):
                continue
            best = sum((t[0] for t in vals))
            if a[:-1] in f and f[a[:-1]][0] > best:
                continue
            num = math.prod((t[1] for t in vals))
            flags = {0}
            for _, _, w in vals:
                flags = {x | y for x in flags for y in w}
            if a[:-1] in f and f[a[:-1]][0] == best:
                _, total, previous = f[a[:-1]]
                num += total
                flags |= previous
            f[a[:-1]] = (best, num, flags)
        require(f, 'Empty factor')
        if len(scope) > 1:
            factors.append((scope[:-1], f))
            continue
        # A closed component shares no cell with other pending factors.
        # Counts multiply and scores add. A cell outside all factors simply
        # multiplies the assignment count by its number of possible grades.
        best, num, flags = f[()]
        n *= num
        score += best
        patterns *= len(flags)
        for i in range(len(pos)):
            have = {(w >> (i * 2)) & 3 for w in flags}
            if have != {0}:
                supports[i].update(have)
    for e, i in pos.items():
        baseline[e] = supports[i] or {0}
    return (baseline, n, score, patterns)



def run(source, certificate, results):
    global raw, proof, P
    require(hashlib.sha256(source.read_bytes()).hexdigest() ==
            '1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9',
            'Unexpected September 2025 ENCORE source')
    with source.open(encoding='utf-8-sig', newline='') as f:
        _, *raw = csv.reader(f)
    P = list(itertools.combinations(range(len(raw)), 2))
    proof = json.loads(certificate.read_text(encoding='utf-8'))
    summary = json.loads((results/'optimal_stability.json').read_text(encoding='utf-8'))
    with (results/'optimal_stability.csv').open(encoding='utf-8', newline='') as f:
        _, *rows = csv.reader(f)
    reported = {(int(i)-1, int(j)-1): {flag for flag, bit in zip((1,2,0), (a,b,c))
                                      if int(bit)} for i,j,a,b,c in rows}
    require(len(reported) == len(rows) == 10827, 'Unexpected candidate set')
    for wide, name in ((False, 'cultural'), (True, 'unrestricted')):
        states, count, best, patterns = optima(wide)
        require(best == 10507 and states == reported, 'Pair stability mismatch')
        require(count == summary['maximizing_completions_' + name], 'Assignment total mismatch')
        require(patterns == summary['distinct_directed_patterns_per_rule'], 'Pattern count mismatch')
        print(name, 'verified', best, 'strict pairs and', patterns, 'distinct patterns across',
              count, 'maximizers. All', len(states), 'pair outcomes agree.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('input', 'certificate', 'results'):
        parser.add_argument('--' + arg, type=Path, required=True)
    args = parser.parse_args()
    run(args.input, args.certificate, args.results)
