"""Draw the manuscript figure from the pinned ENCORE CSV and illustrative loadings."""
import argparse
import math
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle
from encore_input import ORDINAL_RATINGS, load_matrix

def whole_profile_conflicts(input_path):
    """Absence ranks below Very Low. Both ND domains have extremes 0 and 5."""
    rows, services, _, _ = load_matrix(input_path)
    grades = {label: index for index, label in enumerate(ORDINAL_RATINGS, 1)}
    grades.update({"ND": -1, "N/A": 0})
    encoded = [[grades[row[s].strip()] for s in services] for row in rows]
    possible = fixed = shared = 0
    for left, right in combinations(encoded, 2):
        def direction(x, y):
            forward = any((5 if a < 0 else a) > (0 if b < 0 else b)
                          for a, b in zip(x, y))
            known = any(a > b >= 0 for a, b in zip(x, y))
            graded = any(a > b > 0 for a, b in zip(x, y))
            return forward, known, graded
        f, k, g = direction(left, right)
        r, h, j = direction(right, left)
        possible += f and r
        fixed += k and h
        shared += g and j
    return possible, fixed, shared


def draw_figure(input_path, output_path):
    total, fixed, shared = whole_profile_conflicts(input_path)
    blue, ochre, ink = "#174d70", "#895225", "#192733"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                         "text.color": ink, "axes.labelcolor": ink,
                         "pdf.fonttype": 42, "axes.edgecolor": "#65747a"})
    fig = plt.figure(figsize=(7.05, 3.04), facecolor="white")
    a = fig.add_axes([.028, .07, .45, .90])
    a.set(xlim=(0, 1), ylim=(0, 1))
    a.axis("off")
    a.text(0, .98, "A   Whole-profile trade-offs", va="top", fontsize=11, weight="bold")
    a.text(0, .81, f"Either direction is possible for {total:,} pairs.", fontsize=8.6)
    a.text(0, .71, f"{fixed:,} ({fixed/total:.2%}) have a known conflict.", fontsize=8.6, weight="bold")
    bars = [("Opposing grades on shared services", shared, blue),
            ("Conflict requires a recorded absence", fixed-shared, blue),
            ("Conflict depends on missing entries", total-fixed, ochre)]
    for y, (label, count, color) in zip((.485,.27,.055),bars):
        a.text(0,y+.106,label,fontsize=8.3)
        width = count / shared * .81
        a.add_patch(Rectangle((0, y),width,.075,facecolor=color))
        a.text(width+.018,y+.0375,f"{count:,}",ha="left",va="center",color=color,
               fontsize=8.5,weight="bold")
    fig.text(.557,.938,"B   Hypothetical positions",va="top",fontsize=11,weight="bold")
    fig.text(.557,.845,"Monetary loadings (2, 2) and (1, 2)", fontsize=8.6)
    fig.text(.557,.778,"Bars span feasible differences when eigenvalues lie in [1, M]",fontsize=7.35)
    b = fig.add_axes([.608,.245,.305,.475])
    b.set(xlim=(-2.2,20.3), ylim=(3.47,-.47))
    b.set_xticks((0,5,10,15,20))
    b.set_yticks(range(4),["M = 1","M = 3","M = 4","M = 5"])
    b.tick_params(axis="both",labelsize=8,length=2.5,pad=2)
    b.tick_params(axis="y",length=0)
    b.spines[["top","right","left"]].set_visible(False)
    b.grid(axis="x",color="#e0e5e7",linewidth=.6)
    b.axvline(0,color=ink,ls=(0,(3,2)),linewidth=.9)
    x, y = (1,0), (3,4)  # difference and sum of the illustrative monetary loading vectors
    dot = sum(u*v for u,v in zip(x,y))
    product = math.hypot(*x)*math.hypot(*y)
    for row, M in enumerate((1,3,4,5)):
        center = (M+1)*dot/2
        radius = (M-1)*product/2
        lo, hi = center-radius, center+radius
        b.plot([lo,hi],[row,row],color=blue,linewidth=2.1,marker="o",markersize=3.4)
        label = f"{{{lo:g}}}" if lo==hi else f"[{lo:g}, {hi:g}]"
        b.text(1.03, row, label, transform=b.get_yaxis_transform(),va="center",fontsize=8)
    b.set_xlabel("Variance of i minus variance of k\n(squared monetary units)",fontsize=8.2,labelpad=5)
    output_path.parent.mkdir(parents=True,exist_ok=True)
    metadata = {"Software":"Matplotlib"} if output_path.suffix.lower()==".png" else {"CreationDate":None,"ModDate":None}
    fig.savefig(output_path,dpi=360,metadata=metadata)
    plt.close(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True,help="unchanged ENCORE dependency materiality CSV")
    parser.add_argument("--output",type=Path,required=True,help="destination PNG or vector PDF")
    args=parser.parse_args()
    draw_figure(args.input,args.output)
