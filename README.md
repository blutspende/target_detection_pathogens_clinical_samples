# Target Detection of Pathogens in Clinical Samples Pipeline

**Target Detection of Pathogens in Clinical Samples Pipeline (TDPCS)** is a research pipeline for bacterial taxon detection in long-read sequencing data. It combines independent Kraken2 and BLASTn evidence with a GLMM score per sample and taxon. Both classifier arms can also run separately.

TDPCS counts unique supporting read IDs and their agreement after the declared taxonomy projection. Matched negative-control comparison annotates the baseline call by default; filtering requires an explicit configuration.

## Getting started

Use Linux with Python 3, NumPy, SciPy, and R with `jsonlite` and `lme4`. Inference also requires explicitly configured classifier/host-removal tools, reference databases, taxonomy, and compatible trained models. These resources are supplied separately.

```bash
python3 -B scripts/tdpcs_v4.py --version
python3 -B scripts/tdpcs_v4.py --help
```

Copy `config/reuse.example.json`, replace its placeholder paths, and follow the [configuration guide](docs/CONFIGURATION.md). Paths resolve relative to the configuration file. Choose a new output directory under this checkout's `runs/`.

```bash
python3 -B scripts/tdpcs_v4.py --config /absolute/path/to/config.json --plan
python3 -B scripts/tdpcs_v4.py --config /absolute/path/to/config.json
```

Modes: `reuse` for retained evidence, `infer` for new reads with bound models, `train` for model development, and `benchmark` for the frozen revision dataset. The benchmark requires separately supplied study inputs; this repository alone does not reproduce that dataset.

## Scoring and validation

Read-ID concordance is integrated. The separate **Read-GLM / Read-GLM + I10** and control-informed **I09** candidates were evaluated but **not integrated** into the pipeline. Their improvements in nominal recovery did not meet the prespecified background non-worsening criteria. See [read-scoring status](docs/READ_SCORING_STATUS.md).

```bash
python3 -B scripts/run_tests_v4.py --result runs/tests/results.json
```

The tests cover synthetic acquisition, sample-taxon models, control handling, and reporting. They do not establish clinical performance, external validation, or successful loading of production databases. Detailed usage: [installation](INSTALLATION.md), [negative controls](docs/NEGATIVE_CONTROL.md), and [read concordance](docs/ANALYSIS_PROJECTION.md).

## Author

[tidi42](https://github.com/tidi42)
