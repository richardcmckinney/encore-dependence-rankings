# ENCORE data attribution and license

ENCORE Partners (Global Canopy, UNEP FI, and UNEP-WCMC) (2024). *ENCORE: Exploring Natural Capital Opportunities, Risks and Exposure*. Online, September 2025 version. Cambridge, UK: ENCORE Partners. [ENCORE](https://encorenature.org/en) · [DOI 10.34892/dz3x-y059](https://doi.org/10.34892/dz3x-y059)

ENCORE data © 2023 UN Environment Programme (UNEP).

The activity classification uses United Nations Statistics Division, *International Standard Industrial Classification of All Economic Activities (ISIC), Revision 4* (2008), Statistical Papers, Series M, No. 4/Rev. 4. [United Nations publication](https://unstats.un.org/unsd/publication/seriesm/seriesm_4rev4e.pdf)

The ENCORE dependency matrix and ENCORE-derived outputs are provided under [Creative Commons Attribution–ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/). The provider documents source attribution and separate conditions for third-party materials in its [Terms and Conditions](https://encorenature.org/legal). Source methodology and downloads are described on the [ENCORE methodology page](https://encorenature.org/en/data-and-methodology/methodology).

The [included matrix](data/encore_dependency_raw.csv) is a byte-for-byte copy of `06. Dependency mat ratings.csv` from the archived September 2025 distribution. Only the filename changed. See the [source record](data/source_provenance.json) and [companion audit](data/encore_companion_check.json). The calculations, interpretations and hypothetical assignments are the authors’ own. No endorsement by the ENCORE Partners is implied. This repository includes no spatial datasets.

The authors created [companion_extract.json](data/companion_extract.json) under CC BY-SA 4.0 by selecting the two version labels, 6,775 ratings and ND markers from the archived companion files, aligning them with the CSV, hashing activity keys and encoding the values as JSON. See [extraction details](data/README.md). The extract excludes narrative prose, references, graphics and maps.

The authors derived two files of mathematical evidence in `data/` under CC BY-SA 4.0. `completion_certificate.json` gives a hypothetical filling of unconfirmed links and the groups of comparisons used for the upper bound. Its row and service indices start at zero. `optimal_examples.json` contains two further hypothetical assignments, A and B. Each vector follows row-major order over unconfirmed entries. Zero denotes absence and one through five denote Very Low to Very High. No changes are made to recorded source grades. The companion audit, generated ENCORE tables and the ENCORE-derived panel of the optional figure are also covered by CC BY-SA 4.0.

The issuer receipt in `data/hii_fy2025_segment_receipt.json` records selected financial values and their source. The issuer example uses publicly reported figures from the [Huntington Ingalls Industries fiscal 2025 Form 10-K](https://www.sec.gov/Archives/edgar/data/1501585/000150158526000006/hii-20251231.htm), Results of Operations by Segment, pages 72–73. The figures and other third-party materials retain their respective terms.

The two files in `minimum/` with extension `.json` contain constructed assignments for missing entries and proof coefficients. These certificates and the new assessment counts are ENCORE-derived evidence under CC BY-SA 4.0. No hypothetical grade is an observed assessment.

## Software

The original Python code and instructions are distributed under the [MIT License](LICENSE). This grant covers the software. The input data, published source material, mathematical certificates, rendered figures and computed datasets are outside the software grant.
