# ENCORE dependence rankings

Research software for *Which activities depend more on ecosystem services? Exact bounds from ENCORE*.

How much can a complete set of dependency assessments tell us about the order of economic activities? This repository tests ordinal comparisons, missing links and rating sensitivity in ENCORE’s September 2025 release. It also checks a public segment-revenue example and separate mathematical examples of private valuation.

The full run uses Python 3.10 or later and its standard library. No network calls, optimizer or API key are needed once the source CSV is available. The code runs offline. The original ENCORE matrix and generated output tables are excluded from this repository.

## Run the checks

From the repository root, check file integrity and run the five data-free examples.

```bash
python3 check_manifest.py
python3 verify.py --examples-only
```

For the full analysis, obtain the September 2025 ENCORE knowledge base from [ENCORE Methodology & Downloads](https://encorenature.org/en/data-and-methodology/methodology). Sign-in may be required. The provider may offer a later version by default. Use the unchanged file named `06. Dependency mat ratings.csv` from the distribution whose overview workbook states September 2025. The verifier expects 62,214 bytes and SHA-256 `1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9`. Opening and saving the CSV in a spreadsheet can change its bytes.

Set the path to your copy and choose a new output directory. Omit `--save results` to verify without keeping the computed files.

```bash
MATRIX="/path/to/06. Dependency mat ratings.csv"
python3 verify.py --input "$MATRIX" --save results
python3 code/lookup_pair.py 19 85 --input "$MATRIX" --results results
```

The full run verifies 33 outputs against [reference SHA-256 digests](output_checksums.json). These comprise 27 ENCORE outputs, one issuer reconciliation and five analytical examples. Row IDs count from one after the header. Some activities share a code, so use row IDs in `results/encore_activity_keys.csv` to select a pair. The lookup reports feasible directions and whether a pair must remain strictly ordered in every maximum-coverage completion. Use rows 22 and 24 or 106 and 147 to inspect two cases. Rows 19 and 85 illustrate how a dependence comparison can change when the screen expands beyond shared services.

## Exact minima and targeted assessment

The standard verification also checks two new outputs. `minimum_coverage.json` contains the exact lower endpoints for the same comparison rule as the maximum. The smallest attainable counts are 4,669 under the ENCORE cultural convention and 4,665 under unrestricted grading. The [proof and health illustration](minimum/README.md) distinguish those counts from the 4,512 individual orders guaranteed before observing any missing entries.

`assessment_yields.csv` gives all 3,872 possible single observations across the two specifications, including repeated outcomes across specifications. A row reports the number of initially open pairs newly settled by a strict order or a definitive deferral. A deferral means no admissible completion can give a strict order. `min_*` columns give the smallest count across all outcomes for that entry. `common_*` columns count the same pair identities resolved at every outcome. Counts weight each pair equally, keep the other unknowns free, and assume no probabilities or assessment costs.

From the project root, set MATRIX to the original CSV. For instance, to audit just the steel and coke-oven comparison and the three beverage comparisons, run

```bash
python3 -B minimum/verify.py --input "$MATRIX"
python3 -B code/assess.py --input "$MATRIX" --pair 70 74 --pair 22 23 --pair 22 24 --pair 23 24 --output selected.csv
```

Use a fresh output path. Omitting all `--pair` flags selects all 36,585 pairs. The script prints the smallest fixed list of entries needed for the selected actions. For each `RiSk`, i counts rows from one after the CSV header and k counts service columns from one after the six activity fields. To check the seven reversible pairs that are always strict at maximum coverage, add `--stability results/optimal_stability.csv` after verifying with `--save results`. The script reports their 14 required observations separately from any user selection. A fixed list must work before knowing any outcomes. These results do not assume maximum coverage for actual assessments.

## Interpreting the outputs

| Question | Evidence in the results directory |
|---|---|
| Which activity pairs are ordered on shared services or the whole profile? | `encore_screening_pairs.csv`, `encore_comparison_evidence.csv` |
| Which single assessments clarify comparisons? | `encore_assessment_priority.csv`, `encore_rubric_cell_outcomes.csv` |
| Which comparisons change after editing one published grade? | `encore_grade_edits.csv` |
| Which pairs reverse under an activity-level index? | `encore_reversal_pairs.csv` |
| How many orders can a single completion attain? | `simultaneous_completion.csv`, `completion_witness.csv` |
| Which decisions agree or differ across all maximizing completions? | `optimal_stability.csv`, `optimal_stability.json` |
| What changes between two examples or following a one-cell edit? | `optima_comparison.csv`, `optima_alternatives.csv`, `optima_summary.json` |

The whole-profile rule places a documented absence below Very Low. A pair is strictly ordered if one activity is weakly higher on all 25 services and strictly higher on at least one. This criterion preserves the direction under all positive weights and strictly increasing, service-specific grade scales. The shared-link rule compares only dependencies present for both activities. Neither rule supplies firm-specific cash flows or expected returns.

### Mathematical checks

The exact maximum of 10,507 strict pairs among 36,585 is established by a feasible assignment and a matching upper bound. `verify_completion.py` and `check_completion_domains.py` check the proof by separate methods. Each maximum must incur exactly the allowed losses in every disjoint group and none outside. `check_optimal_stability.py` uses these conditions to enumerate possible pair outcomes over all maximizing completions under both cultural grading conventions. An independent implementation in `crosscheck_optima.py` checks all 10,827 pair outcomes, matrix counts and directed pattern counts by variable elimination. Both run automatically.

In `optimal_stability.csv`, the final three binary flags record whether each strict direction or a non-strict outcome is possible. An outcome can be possible individually without being jointly attainable with another outcome. A non-strict outcome includes ties and trade-offs. The assignments are hypothetical witnesses to feasibility. They provide no estimated or recovered grades.

For an optional reconstruction of the proof, run the following command after setting `MATRIX` as above.

```bash
python3 code/construct_upper.py --input "$MATRIX" --certificate data/completion_certificate.json --output reconstructed.json
```

The optional plot uses Matplotlib 3.10.8. It illustrates persistent whole-profile trade-offs and a separate hypothetical variance comparison.

```bash
python3 -m pip install matplotlib==3.10.8
python3 code/plot_identification.py --input "$MATRIX" --output results/identification.pdf
```

## Licensing and sources

The original Python software and instructions use the [MIT License](LICENSE). Input data, proof vectors, computed tables and third-party materials have separate terms. See [data attribution](DATA_ATTRIBUTION.md).

ENCORE Partners (Global Canopy, UNEP FI, and UNEP-WCMC) (2024). *ENCORE: Exploring Natural Capital Opportunities, Risks and Exposure*. Online, September 2025 version. Cambridge, UK, the ENCORE Partners. [ENCORE](https://encorenature.org/en) · [DOI 10.34892/dz3x-y059](https://doi.org/10.34892/dz3x-y059)
