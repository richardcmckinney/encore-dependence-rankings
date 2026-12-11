"""Enumerate ENCORE decisions under explicit rating, missing-link and service-domain rules."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path

from encore_input import METADATA_FIELDS, ORDINAL_RATINGS, load_matrix

GRADE = {label: n for n, label in enumerate(ORDINAL_RATINGS)}
NA, ND = -1, -2
CULTURAL = {"Recreation related services", "Visual amenity services",
            "Education, scientific and research services", "Spiritual, artistic and symbolic services"}
POS, NEG, ZERO = 4, 1, 2
CLASSES = {"A":"strict", "B":"strict", "A=":"weak", "B=":"weak", "=":"tie", "<>":"both"}
FAMILIES = {
    "pollination_and_biological_control": ("Pollination", "Biological control"),
    "soil_quality_and_retention": ("Soil quality regulation", "Soil and sediment retention"),
    "water_regulation_and_purification": ("Water flow regulation", "Water purification"),
}
SCREENS = ("observed", "shared_wide", "shared_rubric", "all25_wide", "all25_rubric")


def allowed(value, cultural):
    if value != ND:
        return (value,)
    return (NA, 4) if cultural else (NA, 0, 1, 2, 3, 4)


def local_signs(first, second, *, shared, cultural):
    bits = 0
    for a, b in product(allowed(first, cultural), allowed(second, cultural)):
        if shared and NA in (a,b):
            bits |= ZERO
        elif a == b:
            bits |= ZERO
        else:
            bits |= POS if a > b else NEG
    return bits


def verdict(signs):
    positive = any(s & POS for s in signs)
    negative = any(s & NEG for s in signs)
    if positive and negative:
        return "<>"
    if positive or negative:
        direction = "A" if positive else "B"
        return direction+"=" if all(s & ZERO for s in signs) else direction
    return "="


def result_table(counts):
    return {k:counts[k] for k in ("strict", "weak", "tie", "both")}


def mask(indices):
    return format(sum(1 << i for i in indices), "x")


def common_coding(differences):
    if any(d > 0 for d in differences) and any(d < 0 for d in differences):
        return "<>"
    if any(d > 0 for d in differences):
        return "A"
    if any(d < 0 for d in differences):
        return "B"
    return "="


def index_components(row, water):
    grades = [g for i,g in enumerate(row) if i != water and g != NA]
    known = [g for g in grades if g != ND]
    # ND receives the Dashboard's zero and a published VL receives one fifth.
    # Breadth, mean and maximum are separate, activity-level descriptive analogues.
    return (Fraction(len(known),len(row)-1),
            Fraction(sum(g+1 for g in known),5*len(grades)),Fraction(max(known)+1,5))


def grade_perturbation(above, below, eligible):
    """Classify one adjacent-grade change on the fixed observed set of a strict pair."""
    gaps = [a-b for a,b in zip(above, below) if a>=0 and b>=0]
    for i in eligible:
        if above[i]>=0 and below[i]>=0 and above[i]==below[i]:
            # At a tied grade, one of the two legal one-step changes can favor the lower row.
            return "both"
    positive = [i for i in range(len(above)) if min(above[i],below[i])>=0 and above[i]>below[i]]
    if len(positive)==1 and positive[0] in eligible and gaps.count(1)==1:
        return "weak"
    return "strict"


def save_rows(path, fieldnames, rows):
    with path.open("w",encoding="utf-8",newline="") as target:
        writer=csv.writer(target, lineterminator="\n")
        writer.writerow(fieldnames)
        writer.writerows(rows)


def section_class(row):
    return row["ISIC Section"].strip(), row["ISIC level used for analysis "].strip()


def main(input_path, output_dir):
    records, headings, _, sha = load_matrix(input_path)
    services = [s.strip() for s in headings]
    data = [tuple({**GRADE,"ND":ND,"N/A":NA}[r[s].strip()] for s in headings) for r in records]
    n = len(services)
    indices=range(n)
    cultural = {i for i,s in enumerate(services) if s in CULTURAL}
    if len(cultural)!=4 or any(x[i] not in (NA,ND,4) for x in data for i in cultural):
        raise ValueError("Cultural services or observed grades do not match the published rubric.")
    common = [i for i in indices if all(x[i]>=0 for x in data)]
    water=services.index("Water supply")
    noncultural=set(indices)-cultural
    families={k:[services.index(s) for s in v] for k,v in FAMILIES.items()}
    raw_values=(ND,NA,0,1,2,3,4)
    signs={(shared,c,a,b):local_signs(a,b,shared=shared,cultural=c)
            for shared,c,a,b in product((False,True),(False,True),raw_values,raw_values)}
    profiles = {}
    for i,row in enumerate(data):
        profiles.setdefault(row,i)
    first_profile=set(profiles.values())
    sections=[section_class(r) for r in records]
    components=[index_components(r,water) for r in data]
    names=["row_id",*METADATA_FIELDS]
    output_dir.mkdir(parents=True,exist_ok=True)
    save_rows(output_dir/"encore_activity_keys.csv",names,
              ((i+1,*(r[s].strip() for s in METADATA_FIELDS)) for i,r in enumerate(records)))
    bins=defaultdict(Counter)
    transitions=defaultdict(Counter)
    strata=defaultdict(lambda:defaultdict(Counter))
    edges=[set() for row in data]
    stress=Counter()
    decision_yield = {(i,g):Counter() for i,row in enumerate(data) for g,x in enumerate(row) if x==ND}
    lone_threat=Counter()
    comparative_indices=defaultdict(Counter)
    transport_cases={}
    transport_pair=tuple(next(i for i,r in enumerate(records) if r[METADATA_FIELDS[0]]==code)
                         for code in ("C_30_301","C_30_302"))
    pairfile=output_dir/"encore_screening_pairs.csv"
    with pairfile.open("w",newline="",encoding="utf-8") as target:
        writer=csv.writer(target,lineterminator="\n")
        writer.writerow(["row_A","row_B","shared_graded_n","shared_possible_n",*SCREENS,
                         "graded_A_higher_mask","graded_B_higher_mask",
                         "rubric_ND_can_favor_A_mask","rubric_ND_can_favor_B_mask"])
        for i,j in combinations(range(len(data)),2):
            a,b=data[i],data[j]
            shared_obs=[g for g in indices if a[g]>=0 and b[g]>=0]
            eligible=[g for g in indices if NA not in (a[g],b[g])]
            observed=[POS if a[g]>b[g] else NEG if a[g]<b[g] else ZERO for g in shared_obs]
            sets={ "observed":observed }
            for key,shared,rubric in (("shared_wide",True,False),("shared_rubric",True,True),
                                      ("all25_wide",False,False),("all25_rubric",False,True)):
                sets[key]=[signs[shared,rubric and g in cultural,a[g],b[g]] for g in indices]
            outcomes={k:verdict(s) for k,s in sets.items()}
            for k, values in (("universal_four",common),("universal_three_no_water",[g for g in common if g!=water])):
                outcomes[k]=verdict([POS if a[g]>b[g] else NEG if a[g]<b[g] else ZERO for g in values])
            cuts=[sum((a[g]>=t)-(b[g]>=t) for g in shared_obs) for t in (1,2,3,4)]
            observed_coding=common_coding(cuts)
            drop_water=common_coding([sum((a[g]>=t)-(b[g]>=t) for g in shared_obs if g!=water) for t in (1,2,3,4)])
            outcomes["common_coding"]=observed_coding
            outcomes["common_coding_no_water"]=drop_water
            for k,domain in families.items():
                if all(a[g]>=0 and b[g]>=0 for g in domain):
                    outcomes[k]=verdict([POS if a[g]>b[g] else NEG if a[g]<b[g] else ZERO for g in domain])
            for k,v in outcomes.items():
                bins[k][CLASSES[v]]+=1
            for s,t in (("observed","shared_wide"),("observed","shared_rubric"),("shared_wide","shared_rubric"),
                        ("shared_wide","all25_wide"),("shared_rubric","all25_rubric"),
                        ("universal_four","universal_three_no_water"),("observed","common_coding"),
                        ("common_coding","common_coding_no_water")):
                transitions[s+"_to_"+t][CLASSES[outcomes[s]]+"_"+CLASSES[outcomes[t]]]+=1
            groups=["joint_support_"+str(len(shared_obs)),
                    "same_section" if sections[i][0]==sections[j][0] else "cross_section",
                    "_".join(sorted((sections[i][1],sections[j][1])))]
            if i in first_profile and j in first_profile:
                groups.append("distinct_profiles")
            for group in groups:
                for k in SCREENS:
                    strata[group][k][CLASSES[outcomes[k]]]+=1
            obs=outcomes["observed"]
            if obs in ("A","B"):
                winner,loser=(i,j) if obs=="A" else (j,i)
                edges[winner].add(loser)
                stress[grade_perturbation(data[winner],data[loser],noncultural)]+=1
                wa,lo=data[winner],data[loser]
                threats=[g for g in eligible if signs[True,g in cultural,wa[g],lo[g]] & NEG]
                if threats:
                    if len(threats)==1:
                        g=threats[0]
                        lone_threat["single_service_"+str(int(wa[g]==ND)+int(lo[g]==ND))+"_missing_cells"]+=1
                    else:
                        lone_threat["multiple_services"]+=1
                    for g in threats:
                        for activity,winner_side in ((winner,True),(loser,False)):
                            if data[activity][g]!=ND:
                                continue
                            cnt=decision_yield[activity,g]
                            cnt["threat_pair_count"]+=1
                            if len(threats)==1 and int(wa[g]==ND)+int(lo[g]==ND)==1:
                                cnt["sole_cell_count"]+=1
                            for o in allowed(ND,g in cultural):
                                x,y=(o,lo[g]) if winner_side else (wa[g],o)
                                sig=signs[True,g in cultural,x,y]
                                if len(threats)==1 and not sig & NEG:
                                    cnt["strict",o]+=1
                                if sig==NEG:
                                    cnt["tradeoff",o]+=1
            for key,vA,vB in zip(("breadth","mean","peak"),components[i],components[j]):
                direction="A" if vA>vB else "B" if vA<vB else "="
                rubric=outcomes["shared_rubric"]
                if rubric in ("A","B"):
                    comparative_indices[key]["agrees" if rubric==direction else
                                             "ties" if direction=="=" else "opposes"]+=1
            if set((i,j))==set(transport_pair):
                s=services.index("Solid waste remediation")
                for o in allowed(ND,False):
                    fixed0=list(data[transport_pair[0]]); fixed0[s]=o
                    fixed1=data[transport_pair[1]]
                    outcome={}
                    for key,shared in (("shared",True),("whole_footprint",False)):
                        outcome[key]=verdict([signs[shared,g in cultural,fixed0[g],fixed1[g]] for g in indices])
                    transport_cases["absent" if o==NA else ORDINAL_RATINGS[o]]=outcome
            writer.writerow([i+1,j+1,len(shared_obs),len(eligible),*(outcomes[k] for k in SCREENS),
                             mask(g for g in shared_obs if a[g]>b[g]),mask(g for g in shared_obs if a[g]<b[g]),
                             mask(g for g in eligible if ND in (a[g],b[g]) and sets["shared_rubric"][g]&POS),
                             mask(g for g in eligible if ND in (a[g],b[g]) and sets["shared_rubric"][g]&NEG)])
    # A directed strict edge is determined on its own pair-specific domain.
    two_step=sum(len(set().union(*(edges[j] for j in edges[i]))-edges[i]-{i}) for i in range(len(data)))
    indegree=[0]*len(data)
    for ns in edges:
        for j in ns:
            indegree[j]+=1
    stack=[i for i,v in enumerate(indegree) if v==0]
    visits=0
    while stack:
        i=stack.pop(); visits+=1
        for j in edges[i]:
            indegree[j]-=1
            if indegree[j]==0: stack.append(j)
    cell_rows=[]
    outcomes_labels=("absent", *ORDINAL_RATINGS)
    for (i,g), c in decision_yield.items():
        poss=allowed(ND,g in cultural)
        outcomes_values=[c[k,o] if o in poss else "" for k in ("strict","tradeoff") for o in (NA,0,1,2,3,4)]
        cell_rows.append([i+1,services[g],c["threat_pair_count"],c["sole_cell_count"],*outcomes_values])
    save_rows(output_dir/"encore_rubric_cell_outcomes.csv",["row_id","service","threat_pairs","sole_cell_pairs",
               *(k+"_"+o for k in ("strict","tradeoff") for o in outcomes_labels)], cell_rows)
    counts_by_section_service={}
    for section in sorted({x[0] for x in sections}):
        sub=[d for i,d in enumerate(data) if sections[i][0]==section]
        counts_by_section_service[section]={s:{"graded":sum(x[g]>=0 for x in sub),
                                                "NA":sum(x[g]==NA for x in sub),"ND":sum(x[g]==ND for x in sub)}
                                           for g,s in enumerate(services)}
    summary={
        "input_sha256": sha, "activity_rows":len(data),"pairs": len(data)*(len(data)-1)//2,
        "outcomes":{k:result_table(v) for k,v in bins.items()},
        "transitions":{k:dict(sorted(v.items())) for k,v in transitions.items()},
        "strata":{k:{r:result_table(v) for r,v in groups.items()} for k,groups in strata.items()},
        "distinct_profiles":len(profiles), "one_observed_noncultural_grade_step_among_initially_strict":dict(stress),
        "observed_graph_two_step_endpoints_without_direct_edge":two_step,
        "observed_graph_acyclic":visits==len(data),
        "rubric_threshold_threats_among_ambiguous_originally_strict":dict(lone_threat),
        "activity_level_dashboard_component_analogue_vs_rubric_strict_pairs":dict(comparative_indices),
        "shipbuilders_vs_rail_resolutions":transport_cases,
        "service_order_for_masks":services,
        "cell_coverage_by_section_and_service":counts_by_section_service
    }
    (output_dir/"encore_screening_domains.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n",encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    args=parser.parse_args()
    main(args.input,args.output_dir)
