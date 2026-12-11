"""Classify the strict outcomes of all candidate pairs across all maximizers.

Run verify_completion.py on the same input and certificate first. This program
uses its disjoint upper-bound certificate, never its particular assignment.
All arithmetic is integer. Each row number starts at 1 after the input header.
A zero outcome denotes any failure of strict dominance (tie or trade-off).
"""
import argparse
from collections import Counter
import csv
from functools import lru_cache
import hashlib
from itertools import combinations
import json
from math import prod
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(source, certificate):
    require(hashlib.sha256(source.read_bytes()).hexdigest() ==
            '1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9',
            'Expected the September 2025 dependency matrix')
    with source.open(encoding='utf-8-sig', newline='') as f:
        header, *rows = csv.reader(f)
    grades = ['ND', 'N/A', 'VL', 'L', 'M', 'H', 'VH']
    matrix = [[grades.index(x.strip())-1 for x in row[6:]] for row in rows]
    candidates = set()
    for i, j in combinations(range(len(matrix)), 2):
        signs = {(a > b) - (a < b) for a, b in zip(matrix[i], matrix[j])
                 if min(a, b) >= 0} - {0}
        if len(signs) == 1 or (not signs and -1 in matrix[i] + matrix[j]):
            candidates.add((i, j))

    # A disjoint upper bound is attained only if every loss budget binds.
    # The converse follows by summing the budgets over the partition.
    proof = json.loads(certificate.read_text(encoding='utf-8'))
    blocks = [(group, 1) for group in proof['conflicts'] + proof['forced_ties']]
    for cluster in proof['clusters']:
        internal = list(combinations([r for r, anchors in cluster], 2))
        anchors = [edge for r, edges in cluster for edge in edges]
        blocks.append((internal + anchors, 2))
    blocks = [([tuple(sorted(e)) for e in g], loss) for g, loss in blocks]
    reserved = [e for g, loss in blocks for e in g]
    require(len(candidates) == 10827 and len(reserved) == len(set(reserved)) == 725
            and set(reserved) <= candidates and sum(b for g, b in blocks) == 320,
            'Invalid candidate partition')
    blocks.extend(([e], 0) for e in sorted(candidates - set(reserved)))
    return matrix, blocks


def classify(matrix, blocks, unrestricted=False, *, observer=None):
    domains = {(i, k): (x,) if x >= 0 else
               tuple(range(6)) if unrestricted or k < 21 else (0, 5)
               for i, row in enumerate(matrix) for k, x in enumerate(row)}
    size = len(matrix[0])
    pairs = [e for g, budget in blocks for e in g]

    def coordinates(i, j):
        for k in range(size):
            a, b = domains[i, k], domains[j, k]
            yield a[0], a[-1], b[0], b[-1]

    def bounds(e):
        """Possible strict directions and a guaranteed sign on this box."""
        box = list(coordinates(*e))
        plus = (all(b >= c for a,b,c,d in box) and any(b > c for a,b,c,d in box))
        minus = (all(a <= d for a,b,c,d in box) and any(a < d for a,b,c,d in box))
        fixed = 0
        if all(a >= d for a,b,c,d in box) and any(a > d for a,b,c,d in box):
            fixed = 1
        if all(b <= c for a,b,c,d in box) and any(b < c for a,b,c,d in box):
            fixed = -1
        return plus, minus, fixed

    # Narrow domains only by necessary conditions. Each restricted pair
    # must remain strict and only one direction is feasible. If only one
    # coordinate can be strict, that particular inequality must be strict.
    while True:
        before = sum(map(len, domains.values()))
        info = {e: bounds(e) for e in pairs}
        for group, budget in blocks:
            viable = [e for e in group if any(info[e][:2])]
            missing = len(group) - len(viable)
            require(missing <= budget, 'Too many losses')
            if missing != budget:
                continue
            for e in viable:
                plus, minus, fixed = info[e]
                if fixed or (plus and minus):
                    continue
                i, j = e if plus else e[::-1]
                box = list(coordinates(i, j))
                strict = [k for k, (a,b,c,d) in enumerate(box) if b > c]
                require(strict, 'Strictness unavailable')
                for k, (a,b,c,d) in enumerate(box):
                    step = int(strict == [k])
                    if a < c + step:
                        domains[i,k] = tuple(x for x in domains[i,k] if x >= c + step)
                    if d > b - step:
                        domains[j,k] = tuple(x for x in domains[j,k] if x <= b - step)
                    require(domains[i,k] and domains[j,k], 'Empty domain')
        if before == sum(map(len, domains.values())):
            break

    outcomes = {}
    # A factor consists of its variable cells and a predicate. On success
    # the predicate returns its pair outcomes in the specified order.
    factors = []
    varying = {cell for cell, d in domains.items() if len(d) > 1}
    base = {cell: d[0] for cell, d in domains.items()}

    def weak(i, j, k):
        return lambda at: () if at((i,k)) >= at((j,k)) else None

    def exact_loss(edges, required):
        def evaluate(at):
            result = []
            for i, j in edges:
                signs = set()
                for k in range(size):
                    a, b = at((i,k)), at((j,k))
                    if a != b:
                        signs.add(1 if a > b else -1)
                result.append(next(iter(signs)) if len(signs) == 1 else 0)
            return tuple(result) if result.count(0) == required else None
        return evaluate

    for group, budget in blocks:
        open_pairs = []
        for e in group:
            plus, minus, fixed = info[e]
            if fixed or not (plus or minus):
                outcomes[e] = {fixed}
                budget -= int(fixed == 0)
            else:
                open_pairs.append(e)
        require(0 <= budget <= len(open_pairs), 'Invalid residual budget')
        active, scope = [], set()
        for e in open_pairs:
            i,j = e
            box = list(coordinates(i,j))
            pos = any(a>d for a,b,c,d in box)
            neg = any(b<c for a,b,c,d in box)
            # A known strict advantage fixes the only possible direction.
            # When no loss is allowed this leaves independent weak tests.
            if budget == 0 and (pos or neg):
                outcomes[e] = {1 if pos else -1}
                if neg:
                    i,j = j,i
                for k,(a,b,c,d) in enumerate(coordinates(i,j)):
                    if a < d:
                        v = {(i,k),(j,k)} & varying
                        factors.append((v, (), weak(i,j,k)))
                continue
            active.append(e)
            for k,(a,b,c,d) in enumerate(box):
                # A coordinate already weakly favorable in a known strict
                # direction cannot change the status. All other varying
                # inputs to this group are retained in the same factor.
                if (pos and a>=d) or (neg and b<=c):
                    continue
                scope.update({(i,k),(j,k)} & varying)
        if active:
            factors.append((scope, active, exact_loss(active, budget)))

    components = []
    for factor in factors:
        region = factor[0].copy()
        require(region, 'Constant condition should have been resolved')
        linked = [c for c in components if c[0] & region]
        joined = [factor]
        for c in linked:
            components.remove(c)
            region.update(c[0])
            joined.extend(c[1])
        components.append((region, joined))
    free = varying - set().union(*(v for v,g in components))
    count = prod(len(domains[x]) for x in free)
    patterns = 1
    for region, tests in components:
        n, labels, results = enumerate_component(region, tests, domains, base)
        if observer is not None and len(results) > 1:
            observer(region, tests, domains, base, n, labels, results)
        require(n > 0, 'Infeasible component')
        count *= n
        patterns *= len(results)
        for edge, column in zip(labels, zip(*results)):
            require(edge not in outcomes, 'Repeated edge')
            outcomes[edge] = set(column)
    require(len(outcomes) == len(pairs), 'Unclassified pairs')
    return outcomes, count, patterns


def enumerate_component(region, tests, domains, base, *, project=()):
    """Count assignments and collect their distinct vectors of pair signs.

    Schedule each test after its last variable. Prefix values can be forgotten
    if no later test uses them. Cached suffixes count *all* assignments,
    even when those assignments imply the same vector of comparisons.
    """
    order = []
    while set(order) != region:
        def weight(cell):
            # Integer heuristic for evaluation order only.
            return (sum(10000 // len(f[0]-set(order))**2 for f in tests
                        if cell in f[0]), -len(domains[cell]), cell)
        order.append(max(region-set(order), key=weight))
    schedule = [[] for x in order]
    for f in tests:
        schedule[max(order.index(x) for x in f[0])].append(f)
    # Optional zero-cost observations emit grades alongside the pair outcomes.
    # Attach them after selecting an order so they cannot change its efficiency.
    for cell in sorted(project):
        schedule[order.index(cell)].append(({cell}, [('grade', *cell)],
                                            lambda at, c=cell: (at(c),)))
    labels = [e for step in schedule for f in step for e in f[1]]
    live = []
    for t in range(len(order)+1):
        later = set().union(*(f[0] for step in schedule[t:] for f in step))
        live.append(sorted(later & set(order[:t])))

    @lru_cache(None)
    def visit(t, prefix):
        if t == len(order):
            return 1, {()}
        values = dict(zip(live[t], prefix))
        count, patterns = 0, set()
        for x in domains[order[t]]:
            values[order[t]] = x
            signs = []
            for scope, edges, evaluate in schedule[t]:
                # The base value is used only for a constant or an input
                # already proved irrelevant to this particular condition.
                row = evaluate(lambda cell: values.get(cell, base[cell]))
                if row is None:
                    break
                signs.extend(row)
            else:
                n, suffixes = visit(t+1, tuple(values[c] for c in live[t+1]))
                count += n
                patterns.update(tuple(signs)+other for other in suffixes)
        return count, patterns
    count, patterns = visit(0, ())
    visit.cache_clear()
    return count, labels, patterns


def run(source, certificate, output):
    matrix, blocks = load(source, certificate)
    narrow, n1, t1 = classify(matrix, blocks)
    broad, n2, t2 = classify(matrix, blocks, True)
    require(narrow == broad, 'Different pair outcomes under the two rules')
    require(t1 == t2, 'Different numbers of strict-order patterns')
    labels = {(-1,): 'fixed', (1,): 'fixed', (-1,1): 'strict_both_directions',
              (0,): 'never_strict', (-1,0): 'sometimes_one_direction',
              (0,1): 'sometimes_one_direction', (-1,0,1): 'sometimes_both_directions'}
    freq = Counter(labels[tuple(sorted(v))] for v in narrow.values())
    require(freq == {'fixed':10457, 'strict_both_directions':7, 'never_strict':292,
                     'sometimes_one_direction':52, 'sometimes_both_directions':19},
            'Unexpected stability counts')
    identical = Counter(0 in v for (i,j), v in narrow.items()
                        if {-1, 1} <= v and matrix[i] == matrix[j])
    require(identical == {False:5, True:12}, "Unexpected number of identical reversible profiles")
    summary = dict(candidate_pairs=len(narrow), outcomes=freq,
                   reversible_with_identical_source_profiles=sum(identical.values()),
                   always_strict_reversible_with_identical_source_profiles=identical[False],
                   sometimes_strict_reversible_with_identical_source_profiles=identical[True],
                   maximizing_completions_cultural=n1,
                   maximizing_completions_unrestricted=n2,
                   distinct_directed_patterns_per_rule=t1,
                   always_strict=sum(0 not in v for v in narrow.values()),
                   reversible=sum({-1,1} <= v for v in narrow.values()))
    output.mkdir(parents=True, exist_ok=True)
    with (output/'optimal_stability.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['row_i','row_j','i_dominates','j_dominates','can_be_unordered'])
        for (i,j), v in sorted(narrow.items()):
            w.writerow([i+1,j+1,int(1 in v),int(-1 in v),int(0 in v)])
    text = json.dumps(summary,sort_keys=True,indent=2)
    (output/'optimal_stability.json').write_text(text+'\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('input', 'certificate', 'output-dir'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    run(args.input, args.certificate, args.output_dir)
