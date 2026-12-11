"""Certify fixed observation panels conditional on maximum whole-profile coverage.

Run with Python 3.10+ from a replication checkout. Each outcome is signed
dominance (+1, -1, or 0 for no strict order). Every observation has unit cost
and reveals one exact grade. A maximum is a hypothetical restriction.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from io import StringIO
from itertools import combinations, permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from check_optimal_stability import classify, enumerate_component, load, require
from verify_completion import verify

ROOT = Path(__file__).resolve().parents[1]
GRADES = ('N/A', 'VL', 'L', 'M', 'H', 'VH')


def tag(cell):
    i, k = cell
    return f'R{i + 1}S{k + 1}'


def cells(text):
    return frozenset(tuple(int(x) - 1 for x in tok[1:].split('S')) for tok in text.split())


# Candidate proof constraints. These cell lists carry no assignment or sign data.
# Every specified contrast and every candidate panel must pass an exact check.
FIXED = cells("""R22S8 R23S8 R24S8 R93S7 R117S7 R140S3 R140S8 R141S3 R141S8
R143S3 R147S5 R149S5 R151S5 R153S5 R154S5 R155S5 R157S3 R158S5 R159S5
R166S3 R166S9 R167S3 R171S3 R171S9 R175S3 R175S5 R234S5""")
TRANSPORT = cells('R38S3 R39S3 R40S3 R41S3')
EDUCATION = cells('R243S5 R245S5 R246S5')
ALL = FIXED | TRANSPORT | EDUCATION
CONTRASTS = {frozenset([c]) for c in FIXED}
for group in (TRANSPORT, EDUCATION):
    CONTRASTS.update(map(frozenset, combinations(group, 2)))
PANELS = {ALL - {a, b} for a in TRANSPORT for b in EDUCATION}


def distinguish(region, tests, domains, base, contrast):
    """Two copies share all variables outside contrast. Check that both can
    meet the exact loss budgets and emit a different outcome on some edge.
    Other components may take the same feasible values in the two completions.
    """
    doubled = dict(domains)
    for cell in contrast:
        doubled[cell] = tuple(permutations(domains[cell], 2))

    def paired(test):
        scope, edges, evaluate = test

        def replay(at):
            def read(cell, side):
                v = at(cell)
                return v[side] if isinstance(v, tuple) else v
            a = evaluate(lambda c: read(c, 0))
            b = evaluate(lambda c: read(c, 1))
            if a is None or b is None:
                return None
            return (a != b,) if edges else ()
        return scope, [True] if edges else [], replay

    _, _, vectors = enumerate_component(region, list(map(paired, tests)), doubled, base)
    require(any(any(row) for row in vectors), f'Missing lower-bound contrast: {contrast}')


def project(region, tests, domains, base, n, labels, results, selected):
    """Join exact readings to the sign vectors without enumerating full matrices."""
    count, columns, rows = enumerate_component(region, tests, domains, base, project=selected)
    signs = [i for i, e in enumerate(columns) if len(e) == 2]
    require(count == n and [columns[i] for i in signs] == labels, 'Projection changed the problem')
    grades = {e[1:]: i for i, e in enumerate(columns) if len(e) == 3}
    require(set(grades) == selected, 'Missing projection')
    records = [({c: r[i] for c, i in grades.items()}, tuple(r[i] for i in signs)) for r in rows]
    require({z for _, z in records} == results, 'Lost sign vectors under projection')
    return records


def observe_cell(cell, records, prior):
    allowed = defaultdict(set)
    for readings, vector in records:
        allowed[readings[cell]].add(vector)
    report = {}
    for grade, feasible in sorted(allowed.items()):
        after = [set(col) for col in zip(*feasible)]
        settled = [col for pre, col in zip(prior, after) if len(pre) > 1 and len(col) == 1]
        report[GRADES[grade]] = {
            'resolved': len(settled), 'strict': sum(0 not in x for x in settled),
            'narrowed': sum(a != b for a, b in zip(prior, after)),
        }
    return report


def analysis(matrix, blocks, wide):
    checked, covered, singles = set(), set(), {}
    sets = orientations = 1

    def audit(region, tests, domains, base, n, labels, results):
        nonlocal sets, orientations
        weights = Counter(tuple(v != 0 for v in row) for row in results)
        require(len(set(weights.values())) == 1, 'Direction multiplicity varies')
        sets *= len(weights)
        orientations *= next(iter(weights.values()))
        # Lower witnesses from the narrower rule are legal under both rules.
        if not wide:
            for contrast in sorted(CONTRASTS, key=sorted):
                if contrast <= region:
                    distinguish(region, tests, domains, base, contrast)
                    checked.add(contrast)
        candidates = ALL & region
        covered.update(candidates)
        args = (region, tests, domains, base, n, labels, results)
        readings = project(*args, candidates)
        # Checking all wider-rule readings also proves sufficiency in the subset.
        if wide:
            for local in {p & region for p in PANELS}:
                seen = {}
                keys = sorted(local)
                for r, vector in readings:
                    values = tuple(r[c] for c in keys)
                    require(seen.setdefault(values, vector) == vector, 'Ambiguous panel')
        prior = [set(col) for col in zip(*results)]
        # Other components have constant signs. Within this component an
        # observation may carry information even through an indirect constraint.
        for cell in sorted(region):
            records = readings if cell in candidates else project(*args, {cell})
            item = observe_cell(cell, records, prior)
            if any(q['narrowed'] for q in item.values()):
                singles[tag(cell)] = item

    status, count, patterns = classify(matrix, blocks, wide, observer=audit)
    require(covered == ALL and (wide or checked == CONTRASTS), 'Unchecked contrast or cell')
    require(sum(len(v) > 1 for v in status.values()) == 78, 'Unexpected variable comparisons')
    require(sets * orientations == patterns, 'Inconsistent directed count')
    return count, sets, orientations, singles


def run(source, certificate):
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        verify(source, certificate, Path(tmp))
    matrix, blocks = load(source, certificate)
    narrow = analysis(matrix, blocks, False)
    broad = analysis(matrix, blocks, True)
    require(narrow[1:] == broad[1:], 'Different results across grading rules')
    _, sets, orientations, singles = narrow
    guaranteed = {k: min(d['resolved'] for d in grades.values()) for k, grades in singles.items()}
    possible = {k: max(d['resolved'] for d in grades.values()) for k, grades in singles.items()}
    require((sets, orientations) == (330480, 432), 'Unexpected membership or direction count')
    require((len(FIXED), len(CONTRASTS), len(PANELS), {len(p) for p in PANELS}) ==
            (27, 36, 12, {32}), 'Unexpected panel dimensions')
    require((len(singles), sum(x > 0 for x in guaranteed.values()),
             sum(x > 0 for x in possible.values()), max(guaranteed.values()), max(possible.values()))
            == (33, 19, 28, 4, 11), 'Conditional single-assessment results changed')
    return {
        'scope': 'Conditional on maximum coverage under either rule. Sign zero combines ties and trade-offs.',
        'strict_pair_sets': sets, 'orientations_per_set': orientations,
        'signed_patterns': sets * orientations,
        'maximizing_completions': {'cultural': narrow[0], 'unrestricted': broad[0]},
        'minimum_panel_size': min(map(len, PANELS)), 'minimum_panel_count': len(PANELS),
        'lower_bound_contrasts': len(CONTRASTS),
        'mandatory': list(map(tag, sorted(FIXED))),
        'choose_three': list(map(tag, sorted(TRANSPORT))),
        'choose_two': list(map(tag, sorted(EDUCATION))),
        'some_grade_narrows': len(singles),
        'some_grade_resolves': sum(x > 0 for x in possible.values()),
        'every_compatible_grade_resolves': sum(x > 0 for x in guaranteed.values()),
        'most_guaranteed': sorted(k for k, v in guaranteed.items() if v == max(guaranteed.values())),
        'most_possible': sorted(k for k, v in possible.items() if v == max(possible.values())),
        'cells_that_narrow_at_least_once_by_compatible_grade': singles,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT / 'data' / 'encore_dependency_raw.csv')
    parser.add_argument('--certificate', type=Path, default=ROOT / 'data' / 'completion_certificate.json')
    parser.add_argument('--output', type=Path, help='Write JSON to a fresh path instead of stdout')
    args = parser.parse_args()
    report = json.dumps(run(args.input, args.certificate), indent=2, sort_keys=True)
    if args.output is None:
        print(report)
    else:
        with args.output.open('x', encoding='utf-8', newline='\n') as f:
            f.write(report + '\n')
