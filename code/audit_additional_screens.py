"""Recheck pair exports and quantify ordinal margins, water grouping and row weighting."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from statistics import median

from encore_input import load_matrix

GRADE = {"N/A": -1, "ND": -2, "VL": 0, "L": 1, "M": 2, "H": 3, "VH": 4}
CULTURE = {"Recreation related services", "Visual amenity services",
           "Education, scientific and research services", "Spiritual, artistic and symbolic services"}
RULES = ("observed", "shared_wide", "shared_rubric", "all25_wide", "all25_rubric")
VERDICTS = ("strict", "weak", "tie", "both")


def collapse(code):
    return {"A": "strict", "B": "strict", "B=": "weak", "A=": "weak", "=": "tie", "<>": "both"}[code]


def ends(a, b, shared, cultural):
    # A cultural ND is either absent or VH. For a mutually linked comparison
    # its difference is zero, as every observed cultural grade is VH.
    if shared and (-1 in (a, b) or (cultural and -2 in (a, b))):
        return (0, 0)
    floor = 0 if shared else -1
    low_a, high_a = (floor, 4) if a == -2 else (a, a)
    low_b, high_b = (floor, 4) if b == -2 else (b, b)
    return low_a - high_b, high_a - low_b


def verdict(intervals):
    lows, highs = zip(*intervals)
    if min(lows) < 0 < max(highs):
        return "<>"
    if max(highs) > 0:
        return "A" if max(lows) > 0 else "A="
    if min(lows) < 0:
        return "B" if min(highs) < 0 else "B="
    return "="


def classify(a, b, cultural, table):
    observed = [(x-y, x-y) for x,y in zip(a,b) if min(x,y)>=0]
    out = {"observed": verdict(observed)}
    for rule in RULES[1:]:
        shared = rule.startswith("shared")
        rubric = rule.endswith("rubric")
        out[rule] = verdict([table[x,y,shared,rubric and c] for x,y,c in zip(a,b,cultural)])
    return out


def rounded_fraction(n):
    return {"exact_numerator": n.numerator, "exact_denominator": n.denominator, "percent": round(float(n)*100, 6)}


def group_water(a, b, water, parts):
    observed = [g for g,(x,y) in enumerate(zip(a,b)) if min(x,y)>=0 and g!=water]
    n_parts = sum(g in parts for g in observed)
    # Non-water services have unit weight. All jointly graded component water
    # services share one unit, independently of how many of the two are graded.
    weights = [2 if g not in parts or n_parts < 2 else 1 for g in observed]
    cuts = [sum(w*((a[g]>=k)-(b[g]>=k)) for w,g in zip(weights,observed)) for k in (1,2,3,4)]
    return verdict([(x,x) for x in cuts])


def full_counts(counts):
    return {key:counts[key] for key in VERDICTS}


def two_step_paths(successors):
    paths = 0
    missing_edge_triples = 0
    missing_endpoint_pairs = set()
    for first, second_nodes in enumerate(successors):
        for second in second_nodes:
            for third in successors[second]:
                paths += 1
                if third not in second_nodes:
                    missing_edge_triples += 1
                    missing_endpoint_pairs.add((first, third))
    return {"oriented_strict_edges": sum(len(s) for s in successors),
            "ordered_two_step_paths": paths,
            "paths_without_direct_strict_edge": missing_edge_triples,
            "distinct_ordered_endpoint_pairs_without_direct_strict_edge": len(missing_endpoint_pairs)}


def report(input_path, output_dir):
    records, raw_headers, _, digest = load_matrix(input_path)
    names = [s.strip() for s in raw_headers]
    matrix = [tuple(GRADE[r[s].strip()] for s in raw_headers) for r in records]
    ids = [r['ISIC Unique code'] for r in records]
    sections = [r['ISIC Section'] for r in records]
    cultural = [s in CULTURE for s in names]
    assert all(x[g] in (-2,-1,4) for x in matrix for g,c in enumerate(cultural) if c)
    table = {(a,b,h,c):ends(a,b,h,c) for a in GRADE.values() for b in GRADE.values()
             for h in (False,True) for c in (False,True)}
    water = names.index("Water supply")
    parts = {names.index("Water flow regulation"), names.index("Water purification")}
    target, = (i for i,r in enumerate(records) if r['ISIC Class'].strip()=='Transmission and distribution of electricity')
    col = names.index('Water flow regulation')
    assert matrix[target][col] == GRADE['L']
    perturb = list(matrix[target]); perturb[col] = GRADE['VL']
    hist, sizes, sectors, support = Counter(), [], defaultdict(Counter), defaultdict(Counter)
    domain, transitions, margins = defaultdict(Counter), defaultdict(Counter), Counter()
    prior = {k:Counter() for k in RULES}
    graphs = {k: [set() for row in matrix] for k in ("observed", "all25_rubric")}
    all25_diff = 0
    electricity = [i for i,x in enumerate(ids) if x=="D_35_351"]
    id_sizes=Counter(ids)
    code_weighted=defaultdict(Counter)
    def inc(group,out):
        for rule,v in out.items():
            domain[group,rule][collapse(v)] += 1
    with (output_dir/'encore_screening_pairs.csv').open(newline='',encoding='utf-8') as f:
        reader=csv.DictReader(f)
        for i,j in combinations(range(len(matrix)),2):
            a,b=matrix[i],matrix[j]
            row=next(reader)
            assert (int(row['row_A']),int(row['row_B']))==(i+1,j+1)
            out=classify(a,b,cultural,table)
            for k in RULES:
                assert row[k]==out[k], (i,j,k,out[k],row[k])
            all25_diff+=out['all25_rubric'] != out['all25_wide']
            masks=[0,0,0,0]; obs=[]; eligible=0
            for g,(x,y) in enumerate(zip(a,b)):
                if -1 not in (x,y):
                    eligible+=1
                    if -2 in (x,y):
                        lo,hi=table[x,y,True,cultural[g]]
                        masks[2]|=(hi>0)<<g; masks[3]|=(lo<0)<<g
                if min(x,y)>=0:
                    obs.append(x-y)
                    masks[0]|=(x>y)<<g; masks[1]|=(x<y)<<g
            assert len(obs)==int(row['shared_graded_n']) and eligible==int(row['shared_possible_n'])
            assert masks==[int(row[k],16) for k in ('graded_A_higher_mask','graded_B_higher_mask',
                'rubric_ND_can_favor_A_mask','rubric_ND_can_favor_B_mask')]
            for rule, successors in graphs.items():
                direction = out[rule]
                if direction in ("A", "B"):
                    winner, loser = (i, j) if direction == "A" else (j, i)
                    successors[winner].add(loser)
            s0,s1=sorted((sections[i],sections[j]))
            for rule in RULES:
                v=collapse(out[rule])
                support[(s0,s1,len(obs),rule)][v]+=1
                sectors[(s0,s1,rule)][v]+=1
                if ids[i]!=ids[j]:
                    code_weighted[rule][v]+=Fraction(1, id_sizes[ids[i]]*id_sizes[ids[j]])
            if ids[i]!=ids[j]: inc('different_codes',out)
            if i not in electricity and j not in electricity: inc('omit_all_nine_electricity_rows',out)
            elif i in electricity and j in electricity: inc('within_nine_electricity_rows',out)
            else: inc('one_electricity_row',out)
            if target in (i,j):
                altered=classify(perturb if i==target else a,perturb if j==target else b,cultural,table)
                for k in RULES:
                    prior[k][out[k]+' -> '+altered[k]]+=1
            codes=[sum((x>=t)-(y>=t) for x,y in zip(a,b) if min(x,y)>=0) for t in (1,2,3,4)]
            old=verdict([(x,x) for x in codes]); new=group_water(a,b,water,parts)
            transitions['equal_service_to_grouped_water'][old+' -> '+new]+=1
            domain['grouped_water','common_coding'][collapse(new)]+=1
            if out['observed'] in ('A','B'):
                gaps=[abs(x) for x in obs if x]
                sizes.append(len(gaps)); hist[len(gaps)]+=1
                if len(gaps)==1: margins[gaps[0]]+=1
        if next(reader,None) is not None:
            raise ValueError("Unexpected extra pair records.")
    sc={(x,y) for x,y,k in sectors}; n_codes=len(id_sizes)*(len(id_sizes)-1)//2
    assert len(sizes)==22028 and all(sum(c.values())==n_codes for c in code_weighted.values())
    sector_weights={}
    for k in RULES:
        sector_weights[k]={c:rounded_fraction(sum((Fraction(sectors[s,t,k][c],sum(sectors[s,t,k].values()))
                          for s,t in sc),Fraction())/len(sc)) for c in VERDICTS}
    fd=output_dir/'encore_support_by_section_pair.csv'
    with fd.open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['section_A','section_B','jointly_graded','screen','denominator',*VERDICTS])
        for key,c in sorted(support.items()):
            w.writerow([*key,sum(c.values()),*(c[v] for v in VERDICTS)])
    result={
        'source_sha256':digest,'pair_records_and_four_hex_masks_independently_checked': len(matrix)*(len(matrix)-1)//2,
        'signed_differences_between_all25_rubric_and_all25_wide':all25_diff,
        'strict_grade_margins':{'n_initial_strict':len(sizes),'favorable_service_count_histogram':dict(sorted(hist.items())),
        'median_favorable_services':median(sizes),'range_favorable_services':[min(sizes),max(sizes)],
        'only_one_favorable_service_gap_in_adjacent_category_steps':dict(sorted(margins.items()))},
        'sector_pair_weighting':{'scheme':'Equal weight for each nonempty unordered section pair including within-section pairs; equal dyad weight inside each block.',
        'n_nonempty_section_pairs':len(sc),'shares':sector_weights},
        'shared_electricity_code_sensitivity':{'code':'D_35_351','nine_source_row_ids':[i+1 for i in electricity],
        'strict_and_other_class_counts':{g:{k:full_counts(domain[g,k]) for k in RULES} for g in
        ('different_codes','omit_all_nine_electricity_rows','within_nine_electricity_rows','one_electricity_row')},
        'equal_weight_for_distinct_code_pairs':{'code_pairs':n_codes,'scheme':'Each unordered distinct published code pair receives equal weight. Average uniformly over its row pairs; omit within-code pairs.',
        'shares':{k:{v:rounded_fraction(Fraction(c[v])/n_codes) for v in VERDICTS} for k,c in code_weighted.items()}}},
        'grouped_water_equal_family_weight_common_coding':{'rule':'Omit composite water supply. Among jointly graded water flow regulation and water purification share one unit of weight; assign each other jointly graded service one unit. Test all common strictly increasing grade codings.',
        'counts':full_counts(domain['grouped_water','common_coding']),'signed_transitions_from_equal_service_common_coding':dict(sorted(transitions['equal_service_to_grouped_water'].items()))},
        'documented_single_cell_historical_grade_stress':{'activity_row_id':target+1,'service':names[col],
        'current':'L','hypothetical_replacement':'VL','affected_pairs_examined':len(matrix)-1,
        'status':'One documented dependence-grade change applied in isolation to the pinned 2025 matrix; this construction does not reproduce the 2024 release.',
        'signed_transitions_2025_to_perturbed_on_incident_pairs':{k:dict(sorted(c.items())) for k,c in prior.items()}},
    }
    result['two_step_strict_paths'] = {k:two_step_paths(g) for k,g in graphs.items()}
    assert result['two_step_strict_paths']['all25_rubric']['paths_without_direct_strict_edge'] == 0
    (output_dir/'encore_additional_screens.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args()
    report(a.input,a.output_dir)
