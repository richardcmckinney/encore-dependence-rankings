"""Directly perturb every eligible grade in the initially strict comparisons; recheck finite screens."""
import argparse
import csv
import json
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from statistics import median
from encore_input import load_matrix

CULTURE = {"Recreation related services", "Visual amenity services", "Education, scientific and research services", "Spiritual, artistic and symbolic services"}
GRADE = {label: n for n,label in enumerate(("VL","L","M","H","VH"),1)}

def sign(a,b):
    return "A" if a>b else "B" if a<b else "="

def check(path, outputs):
    records, services, _, _ = load_matrix(path)
    a_rows=[[r[s].strip() for s in services] for r in records]
    cultural={g for g,h in enumerate(services) if h.strip() in CULTURE}
    water=services.index("Water supply")
    def scores(r):
        keep=[g for i,g in enumerate(r) if i!=water and g!="N/A"]
        known=[GRADE[g] for g in keep if g!="ND"]
        breadth=Fraction(len(known),len(r)-1)
        mean=Fraction(sum(known),5*len(keep))
        peak=Fraction(max(known),5)
        return [breadth,mean,peak,(breadth+mean+peak)/3]
    scores_all=[scores(r) for r in a_rows]
    emp=json.loads((outputs/'encore_screening_domains.json').read_text())
    bench=json.loads((outputs/'encore_external_benchmarks.json').read_text())
    stressed=Counter();comp=Counter(); disagreement=Counter(); mixed=Counter(); parameters=0
    with (outputs/'encore_screening_pairs.csv').open(newline='',encoding='utf-8') as h:
        pairs=csv.DictReader(h)
        for i,j in combinations(range(len(a_rows)),2):
            pair=next(pairs)
            xy=[(g,GRADE[x],GRADE[y]) for g,(x,y) in enumerate(zip(a_rows[i],a_rows[j])) if x in GRADE and y in GRADE]
            a=[x for _,x,_ in xy]; b=[y for _,_,y in xy]
            baseline=pair['observed']
            codes=[sign(sum(a),sum(b)),sign(sum(x>=4 for x in a),sum(y>=4 for y in b)),sign(median(a),median(b))]
            if {'A','B'}.issubset(codes): d='opposed_strict_directions'
            elif len(set(codes))>1: d='strict_and_tie'
            else: d='identical_directions_including_ties'
            disagreement[d]+=1
            if baseline=='<>':
                for name,code in zip(('equal_spaced_mean','count_high_or_very_high','median_equal_spaced'),codes):
                    mixed[name,'tie' if code=='=' else 'strict']+=1
            primary=pair['shared_rubric']
            if primary in ('A','B'):
                screens=codes+[sign(x,y) for x,y in zip(scores_all[i],scores_all[j])]
                for name,code in zip(('equal_spaced_mean','count_high_or_very_high','median_equal_spaced','breadth','mean','peak','dashboard_equal_thirds'),screens):
                    comp[name, 'agree' if code==primary else 'tie' if code=='=' else 'oppose']+=1
            if baseline not in ('A','B'):continue
            normalize=1 if baseline=='A' else -1
            gaps=[(x-y)*normalize for _,x,y in xy]
            can_oppose=False;can_tie=False
            for h,(g,x,y) in enumerate(xy):
                if g in cultural: continue
                # Every legal +/-1 edit of one cell at a time, with all other gaps held fixed.
                for side,rating in ((1,x),(-1,y)):
                    for change in (-1,1):
                        if not 1<=rating+change<=5:continue
                        test=gaps.copy();test[h]+=normalize*side*change
                        parameters+=1
                        can_oppose |= min(test)<0
                        can_tie |= not any(test)
            stressed['both' if can_oppose else 'weak' if can_tie else 'strict']+=1
    assert dict(stressed)==emp['one_observed_noncultural_grade_step_among_initially_strict']
    for name,counts in bench['rules_among_shared_rubric_strict_pairs'].items():
        assert {k:comp[name,k] for k in counts}==counts
    for name,counts in emp['activity_level_dashboard_component_analogue_vs_rubric_strict_pairs'].items():
        assert {k:comp[name,{'agrees':'agree','ties':'tie','opposes':'oppose'}[k]] for k in counts}==counts
    for name,counts in bench['joint_rules_among_observed_tradeoffs'].items():
        assert {k:mixed[name,k] for k in counts}==counts
    assert dict(disagreement)==bench['three_joint_rules_across_all_pairs']
    print(f"Rechecked {parameters:,} eligible one-cell adjacent-grade changes and all fixed-rule benchmark counts.")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True);p.add_argument('--outputs',type=Path,required=True)
    a=p.parse_args();check(a.input,a.outputs)
