# September 2025 ENCORE source

[encore_dependency_raw.csv](encore_dependency_raw.csv) contains all 271 activities, six activity metadata fields and 25 ecosystem service ratings per activity. The source is ENCORE Partners (Global Canopy, UNEP FI and UNEP-WCMC), *ENCORE: Exploring Natural Capital Opportunities, Risks and Exposure* (2024), September 2025 release. [Provider](https://encorenature.org/en/data-and-methodology/methodology) · [Product DOI](https://doi.org/10.34892/dz3x-y059) · [CC BY-SA 4.0 and attribution](../DATA_ATTRIBUTION.md)

| Property | Value |
|---|---|
| Original filename | `06. Dependency mat ratings.csv` |
| Modification | Renamed only. All 62,214 bytes are unchanged. |
| SHA-256 | `1f31dfe1c2fb74f6eb29f31246fbc607b8869d809cf9c1870711228ce6d184f9` |
| Grade scale | VL, L, M, H, VH in ascending order |
| N/A | 3,026 unlinked or inapplicable cells. The whole-profile analysis places them below VL. |
| ND | 363 cells with inadequate evidence. The analysis considers alternative outcomes for these cells. |

Preserve the original byte order mark, line endings and header spacing. Read both `N/A` and `ND` as literal strings. Some software converts `N/A` to a missing value by default. Use row numbers starting at one after the header to identify activities. ISIC codes alone do not uniquely identify rows.

## Replication inputs

The [main command](../README.md) reads this CSV directly. To use an independent copy of the same matrix, run `python3 verify.py --input "/path/to/06. Dependency mat ratings.csv"`. The verifier rejects a different digest.

[completion_certificate.json](completion_certificate.json), [optimal_examples.json](optimal_examples.json) and the [minimum certificates](../minimum/README.md) contain hypothetical assignments and proof evidence. The source grades remain unchanged. The [issuer receipt](hii_fy2025_segment_receipt.json) records the financial figures and filing reference for the separate issuer example.

## Cross-check against companion values

The [provenance record](source_provenance.json) identifies the release, change note and source digests. The distribution overview labels the release September 2025. The materiality detail workbook carries an older October 2024 label. The archived [cross-check](encore_companion_check.json) reconciles all 6,775 grades between the ratings CSV and that workbook and records the narrative and component checks for all 363 ND cells.

The authors’ [data extract](companion_extract.json) is adapted from the archived ENCORE distribution, © 2023 UN Environment Programme (UNEP), under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). It excludes narrative text, images, references and maps. Run this offline check from the project root with the standard library.

```bash
python3 code/companion_extract.py
```

This command compares each CSV grade and ND location against the selected companion values and reconciles the counts and labels with the archived cross-check. It cannot independently authenticate the original companion files.

### How the extract was made

The exporter verifies all four original SHA-256 digests, reads the two labels from `1.Overview!A9` in member 01 and `Overview!F1` in member 08, and aligns the three data tables using the six metadata fields and service names. It collapses whitespace, maps “Flood control” to “Flood mitigation services” and “Water purification services” to “Water purification”, and retains service order from member 06.

Each entry in `rows` contains three elements in CSV activity order.

1. The SHA-256 digest of the six normalized key fields, serialized as a compact UTF-8 JSON array.
2. The 25 space-separated grades from the `Rating` columns of `Dependency calculations` in member 08.
3. An array for each ND location selected by member 06. Each begins with a one-based service number, followed by the marker from member 03 and all nonrating markers from the corresponding service block of member 08. The `component_counts` array gives the expected number of these nonrating fields by service. The four cultural services have none.

### Optional audit of the original distribution

The standard analysis needs only the ratings CSV from ENCORE. To independently repeat the additional archive audit, obtain the original September 2025 members listed in `original_members` of the cross-check. Place the overview workbook (01), dependency links file (03), original ratings CSV (06) and dependency detail workbook (08) together under their original names. The additional workbooks and links file are outside this repository. With `openpyxl` installed, run these commands from the repository root. Choose a new destination for the regenerated file.

```bash
python3 code/check_encore_companions.py /path/to/originals
python3 code/companion_extract.py --export /path/to/originals rebuilt.json
```

The first command checks all four digests before printing a JSON record for comparison with [encore_companion_check.json](encore_companion_check.json). The second regenerates the extract and checks it byte for byte against the bundled copy. The provider may now distribute a later release.
