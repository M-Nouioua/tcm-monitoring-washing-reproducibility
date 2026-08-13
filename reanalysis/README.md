# Leakage-safe re-analysis

This folder reproduces the paper's empirical demonstration of sensitivity to
partition choice. The classifier and features are held fixed across all three
protocols. The result is a single-dataset demonstration, not an estimate of
leakage prevalence or average inflation across tool condition monitoring.

## Data

`mill.mat` is the public NASA/UC-Berkeley milling dataset: 146 labelled cuts,
16 operating conditions, and six sensor channels (AC/DC spindle current, table
and spindle vibration, and table and spindle acoustic emission).

Source: NASA Prognostics Data Repository. Public mirror used:
`https://phm-datasets.s3.amazonaws.com/NASA/3.+Milling.zip`.

## Run

```text
pip install scipy scikit-learn numpy
python tcm_leakage_reanalysis.py
```

The script locates `mill.mat` relative to its own directory and writes
`result.json` to that directory. No machine-specific paths are required.

## Method and measured results

A single `RandomForestClassifier` uses identical window-level statistical
features (10 windows per cut, 8 features per channel, 6 channels). Only the
partition protocol changes.

| Protocol | Independent test unit | Accuracy |
|---|---|---:|
| Window-random 5-fold | Individual windows; windows from one cut can straddle train and test | 92.8% +/- 0.4 |
| Cut-disjoint `GroupKFold` | Complete cuts | 84.4% +/- 5.2 |
| Leave-one-condition-out | Complete operating conditions | 80.3% +/- 11.1 |

The majority-class baseline is 72.6%. The A-to-C difference is 12.4 percentage
points. The A-to-B difference is 8.4 points, but it combines removal of
within-cut dependence with a harder independent-cut generalisation question and
must not be interpreted as a field-wide causal estimate.

`result.json` contains the exact values used in the manuscript figure.

## Scope

This is a modest feature-based demonstration on one small public dataset. It
shows that partition choice materially changes the estimate and its dispersion.
It does not establish how common leakage is across TCM, how deep models behave,
or whether any model transfers across machines or delivers production value.
