# ENCORE dependence rankings

Research software for *Which activities depend more on ecosystem services? Exact bounds from ENCORE*.

How much can a complete set of dependency assessments tell us about the order of economic activities? This repository tests ordinal comparisons, missing links and rating sensitivity in ENCORE’s September 2025 release. It also checks a public segment-revenue example and separate mathematical examples of private valuation.

## Reproduce all 35 numerical outputs offline

From the repository root, run this command with Python 3.10 or later and the standard library on Linux or macOS.

```bash
python3 verify.py --save results
```

The [September 2025 dependency matrix](data/encore_dependency_raw.csv), proof certificates and issuer figures are included. No separate download, credentials, network connection or optimizer are required for the analysis. The verifier checks the original matrix digest and compares each regenerated file with its [reference SHA-256 digest](output_checksums.json). The 35 outputs comprise 29 ENCORE files, one issuer reconciliation and five analytical examples.

Choose a new directory for each run. Use `python3 verify.py` to check everything without saving output files. To check the repository files against their [manifest](SHA256SUMS), run `python3 check_manifest.py`. See [source details](data/README.md) for the precise input version, coding, and optional source audit.

An optional offline cross-check compares the CSV with the [selected values from the companion files](data/companion_extract.json). Run `python3 code/companion_extract.py` to check 6,775 grades, 363 dependency-link markers and 735 component markers using the standard library. [Instructions for the original-file audit](data/README.md) explain how to regenerate the extract from the archived distribution.

For the 35 precomputed reference outputs and the figure, download the replication ZIP under [Releases](https://github.com/richardcmckinney/encore-dependence-rankings/releases). It includes the same input matrix and checks regenerated tables byte for byte.

### Inspect a comparison

After the run above, inspect basic chemicals and games and toys.

```bash
python3 code/lookup_pair.py 19 85 --results results
```

Row IDs count from one after the header. Some activities share a code, so use row IDs in `results/encore_activity_keys.csv` to select a pair. The lookup reports feasible directions and whether a pair must remain strictly ordered in every maximum-coverage completion. Use rows 22 and 24 or 106 and 147 to inspect two cases. Rows 19 and 85 illustrate how a dependence comparison can change when the screen expands beyond shared services.

## Minimum observation lists

Run `python3 verify.py --save results` before these examples. Start with specific decisions. Each pair can favor either side or require deferral if the completed profiles tie or show opposing differences. The smallest **fixed list** is chosen before any grade is observed. Each observation reveals a single missing entry. Outcomes remain independent within the permitted sets. There are no probabilities, monetary weights or sampling costs in these counts.

| Target group | Pairs | Distinct observations needed without assuming maximum coverage |
|---|---:|---:|
| Always strict but reversible at the maximum | 7 | 14 |
| Reversible at the maximum | 26 | 72 |
| Variable at the maximum | 78 | 104 |
| Individually possible but never strict at the maximum | 292 | 248 |
| All initially open pairs | 6,315 | 357 |

The target groups overlap. The lists in `screening_lists.json` include each necessary cell once per group. An entry is necessary if changing it alone can change a target action. Changing the remaining independent entries one at a time proves sufficiency. For each of the 26 reversible pairs, every single observation leaves at least two actions possible at every grade. The program checks 457,380 incident pair and grade combinations under the cultural rule and 588,060 under the broader rule.

To export the requirements for every pair and see the unique minimum list for a custom selection, use the following example. The first command includes two beverage pairs. Look under `unique_minimum_lists.selected` in the resulting JSON. The second ranks one-at-a-time assessments for those same pairs. Use new output paths and repeat `--pair` to add targets.

```bash
python3 code/screening_lists.py --stability results/optimal_stability.csv --pair 22 23 --pair 22 24 --export all_pairs.csv > selected.json
python3 code/assess.py --pair 22 23 --pair 22 24 --output selected_yields.csv
```

### Conditional comparison

Only if the true completion is independently known to attain 10,507 strict orders do the 78 varying targets require just 32 entries. The check in `decision_panels.json` supplies 27 mandatory entries. Add any three of four transport entries and any two of three education entries. Every one of these 12 minimum lists separates all 142,767,360 signed patterns. The observations cannot establish the assumption. Use 104 for the unrestricted set of completions of those same targets.

The conditional verifier uses paired assignments to check 36 necessary contrasts. It compares projected readings and order vectors for each candidate list under the broader rule. It groups local patterns by the pairs they order and verifies constant directional multiplicity within each component. The products yield 330,480 sets and 432 assignments of direction per set. Pattern counts carry no probabilities.

## Exact minima and targeted assessment

`minimum_coverage.json` contains the exact lower endpoints for the same comparison rule as the maximum. The smallest attainable counts are 4,669 under the ENCORE cultural convention and 4,665 under unrestricted grading. The [proof and health illustration](minimum/README.md) distinguish those counts from the 4,512 individual orders guaranteed before observing any missing entries.

`assessment_yields.csv` gives all 3,872 possible single observations across the two specifications, including repeated outcomes across specifications. A row reports the number of initially open pairs newly settled by a strict order or a definitive deferral. A deferral means no admissible completion can give a strict order. `min_*` columns give the smallest count across all outcomes for that entry. `common_*` columns count the same pair identities resolved at every outcome. Counts weight each pair equally, keep the other unknowns free, and assume no probabilities or assessment costs.

To audit just the steel and coke-oven comparison and the three beverage comparisons, run these commands from the project root.

```bash
python3 -B minimum/verify.py
python3 -B code/assess.py --pair 70 74 --pair 22 23 --pair 22 24 --pair 23 24 --output selected.csv
```

Use a fresh output path. Omitting all `--pair` flags selects all 36,585 pairs. The script prints the smallest fixed list of entries needed for the selected actions. For each `RiSk`, i counts rows from one after the CSV header and k counts service columns from one after the six activity fields. To check the seven reversible pairs that are always strict at maximum coverage, add `--stability results/optimal_stability.csv` after verifying with `--save results`. The script reports their 14 required observations separately from any user selection. A fixed list must work before knowing any outcomes. These results do not assume maximum coverage for actual assessments.

## Interpreting the outputs

| Question | Evidence in the results directory |
|---|---|
| Which activity pairs are ordered on shared services or the whole profile? | `encore_screening_pairs.csv`, `encore_comparison_evidence.csv` |
| Which single assessments clarify comparisons? | `encore_assessment_priority.csv`, `encore_rubric_cell_outcomes.csv` |
| Which comparisons change after editing one published grade? | `encore_grade_edits.csv` |
| Which pairs reverse under an activity-level index? | `encore_reversal_pairs.csv` |
| What are the minimum and maximum counts under each grading convention? | `minimum_coverage.json`, `simultaneous_completion.csv`, `completion_witness.csv` |
| Which observations guarantee new strict orders or definitive deferrals? | `assessment_yields.csv` |
| Which decisions agree or differ across all maximizing completions? | `optimal_stability.csv`, `optimal_stability.json` |
| What changes between two examples or following a one-cell edit? | `optima_comparison.csv`, `optima_alternatives.csv`, `optima_summary.json` |

The whole-profile rule places a documented absence below Very Low. A pair is strictly ordered if one activity is weakly higher on all 25 services and strictly higher on at least one. This criterion preserves the direction under all positive weights and strictly increasing, service-specific grade scales. The shared-link rule compares only dependencies present for both activities. Neither rule supplies firm-specific cash flows or expected returns.

### Mathematical checks

The exact maximum of 10,507 strict pairs among 36,585 is established by a feasible assignment and a matching upper bound. `verify_completion.py` and `check_completion_domains.py` check the proof by separate methods. Each maximum must incur exactly the allowed losses in every disjoint group and none outside. `check_optimal_stability.py` uses these conditions to enumerate possible pair outcomes over all maximizing completions under both cultural grading conventions. An independent implementation in `crosscheck_optima.py` checks all 10,827 pair outcomes, matrix counts and directed pattern counts by variable elimination. Both run automatically.

In `optimal_stability.csv`, the final three binary flags record whether each strict direction or a non-strict outcome is possible. An outcome can be possible individually without being jointly attainable with another outcome. A non-strict outcome includes ties and trade-offs. The assignments are hypothetical witnesses to feasibility. They provide no estimated or recovered grades.

For an optional reconstruction of the proof, run the following command.

```bash
python3 code/construct_upper.py --input data/encore_dependency_raw.csv --certificate data/completion_certificate.json --output reconstructed.json
```

The optional plot uses Matplotlib 3.10.8. It illustrates persistent whole-profile trade-offs and a separate hypothetical variance comparison.

```bash
python3 -m pip install matplotlib==3.10.8
python3 code/plot_identification.py --input data/encore_dependency_raw.csv --output results/identification.pdf
```

For an additional numerical check of the finance examples, run `python3 code/check_finance_examples.py` with NumPy installed. Plotting, this optional cross-check and the archive audit described in [source details](data/README.md) are independent of the 33 numerical outputs.

## Licensing and sources

The original Python software and instructions use the [MIT License](LICENSE). Input data, proof vectors, computed tables and third-party materials have separate terms. See [data attribution](DATA_ATTRIBUTION.md).

ENCORE Partners (Global Canopy, UNEP FI, and UNEP-WCMC) (2024). *ENCORE: Exploring Natural Capital Opportunities, Risks and Exposure*. Online, September 2025 version. Cambridge, UK, the ENCORE Partners. [ENCORE](https://encorenature.org/en) · [DOI 10.34892/dz3x-y059](https://doi.org/10.34892/dz3x-y059)
