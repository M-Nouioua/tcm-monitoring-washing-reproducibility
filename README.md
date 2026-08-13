# Reproducibility package

**For the manuscript:** *From Laboratory Accuracy to Shop-Floor Reliability:
"Monitoring Washing" and Trustworthy Evaluation in Tool Condition Monitoring*

**Author:** Mourad Nouioua, Interdisciplinary Research Center for Intelligent
Manufacturing and Robotics, King Fahd University of Petroleum and Minerals
(KFUPM), Dhahran, Saudi Arabia. Contact: mourad.nouioua@kfupm.edu.sa

**Status:** manuscript under review at *Mechanical Systems and Signal Processing*.
This record will be updated with the journal DOI upon acceptance.

**Version:** 1.0.0 (2026-08-10)

---

## Contents

### `reanalysis/` — the partition-sensitivity demonstration

| File | Description |
|---|---|
| `tcm_leakage_reanalysis.py` | Executable analysis. Holds a random-forest classifier and 48 window-level statistical features fixed while varying only the data partition: (A) window-random k-fold, (B) cut-disjoint, (C) leave-one-condition-out. |
| `mill.mat` | The public NASA/UC-Berkeley milling dataset (146 labelled cuts, 16 operating conditions, six sensor channels). See provenance below. |
| `result.json` | Machine-readable results as reported in the paper: 92.8% ± 0.4 (A), 84.4% ± 5.2 (B), 80.3% ± 11.1 (C), against a 72.6% majority-class baseline. |
| `README.md` | Method details (windowing, wear threshold, grouping variables, classifier settings) and step-by-step reproduction instructions. |

To reproduce:

```
pip install scipy scikit-learn numpy
python tcm_leakage_reanalysis.py
```

The script locates `mill.mat` relative to its own directory and rewrites
`result.json`. No machine-specific paths are required.

### `supplement/` — bibliographic inventory

| File | Description |
|---|---|
| `references_master.csv` | The 237-record inventory of all works cited in the review: authors, year, title, venue, DOI, access link and bibliography key. A reference-integrity inventory, not a per-study leakage adjudication. |
| `references_master.md` | The same inventory in readable Markdown form. |

### `verification/` — reference-integrity check

| File | Description |
|---|---|
| `verify_references_crossref.py` | Script that checks the bibliography's DOIs against Crossref to guard against phantom or mis-keyed references. |
| `crossref_verification_report.json` | The verification report for the cited bibliography. |

---

## Data provenance

`mill.mat` is the milling dataset distributed by the NASA Prognostics Center of
Excellence (PCoE) data repository (public mirror:
`https://phm-datasets.s3.amazonaws.com/NASA/3.+Milling.zip`). As a work of the
United States government it is in the public domain; it is redistributed here
unmodified to make the package self-contained.

## Licenses

- Code (`*.py`): MIT License (see `LICENSE`).
- Inventory and documentation (`*.csv`, `*.md`, `*.json` results and reports):
  Creative Commons Attribution 4.0 International (CC BY 4.0).
- `mill.mat`: NASA public-domain data, redistributed with provenance stated above.

## How to cite

Until the journal article is published, please cite this record by its Zenodo
DOI (shown on the record page). After publication, please cite the journal
article together with this record.
