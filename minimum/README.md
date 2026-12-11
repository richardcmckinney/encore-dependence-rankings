# Minimum simultaneous coverage

Use Python 3.10 or later from the repository root. The verifier reads the
September 2025 ENCORE dependency CSV and prints a JSON summary. It requires
only the standard library. It never writes to the input or the certificates.

```sh
python3 -B minimum/verify.py
python3 -B minimum/verify.py --input /path/to/encore_dependency_raw.csv
```

The first command uses the included `data/encore_dependency_raw.csv`. The second
accepts an independently obtained copy with the same byte order mark and line
endings. Both commands check SHA-256
`1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9`.

| Admissible cultural ND outcomes | Exact minimum strict pairs | Fixed in all completions | Additional count at minimum |
| --- | ---: | ---: | ---: |
| Absence or Very High | 4,669 | 4,512 | 157 |
| Absence or any grade | 4,665 | 4,512 | 153 |

Each comparison requires weak dominance over all 25 services and strict
advantage on at least one. Each ND cell has one value throughout the matrix.
The two certificates include hypothetical completions achieving the reported
bounds. Their `nd` strings encode only the 363 ND cells in row-major order.
Digits 0 through 5 represent N/A, VL, L, M, H and VH respectively. All other
cells come from the supplied CSV.

## Why a minimum count need not identify the pairs

In data rows 247–249, the only ND is service 24, education, scientific and
research services for medical and dental practices. An absence puts hospitals
above practices. Very High puts practices above other human health activities.
The other comparison is a trade-off in each case. Any intermediate grade
makes both trade-offs. Under the primary convention exactly one comparison
must be strict, and neither is determined in advance. The verifier also checks
that changing this one cell in the primary minimum witness exchanges the two
comparisons and leaves all others unchanged.

## Proof replay

1. With outsiders held fixed, assign every member of an identical-profile
   class the completion of the member with the fewest strict comparisons
   against outsiders. Within-class comparisons become ties. This cannot
   increase the count, so a minimum exists on the 210 distinct profiles.
   Each pair of profiles carries the product of its multiplicities.
2. Threshold bits encode grades. In each candidate direction, any strict
   service advantage forces its cost indicator to one unless another service
   opposes it. Truthful indicators attain the direct cost. For costs depending
   on one profile, the checker enumerates small joint grade domains to obtain
   32 primary or 31 wider lower bounds. It regenerates and compares every
   stored local inequality before using it.
3. For constraints `Ax <= b`, binary variables and costs `c` and nonnegative rational
   multipliers `w`, a lower bound on the variable cost is
   `-wᵀb + sum_j min(0, c_j + (Aᵀw)_j)`. Here `c` contains integer objective
   coefficients. Rows with positive multipliers define connected blocks of
   variables. Each block contributes an integer cost, so its bound can be
   rounded up separately. The checker adds the fixed cost, then requires
   exact equality with a direct recount of all 36,585 named pairs.
   The proof uses zero-based triples of row index, numerator and denominator.

## Attribution

The Python code is MIT licensed. The ENCORE-derived proof files
`primary.json` and `wide.json` are provided under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
They contain analytical assignments and proof coefficients. The bundled
[dependency matrix](../data/encore_dependency_raw.csv) is an unchanged copy
from the September 2025 version of
[ENCORE](https://doi.org/10.34892/dz3x-y059) by ENCORE Partners
(Global Canopy, UNEP FI and UNEP-WCMC). Activity classification follows
[United Nations ISIC Rev. 4](https://unstats.un.org/unsd/publication/seriesm/seriesm_4rev4e.pdf).
See the [ENCORE terms](https://encorenature.org/legal) for third-party
materials. The hypothetical assignments imply no endorsement.
