# Installation

The tested environment is Linux x86_64 (Ubuntu 24.04), Python **3.12.3** and R **4.5.3**. Python packages are pinned in [requirements.txt](requirements.txt); R packages and their dependencies are pinned in [renv.lock](renv.lock). Use a checkout path **without whitespace**, because R temporary paths must not contain spaces.

## System prerequisites

Install Python 3.12.3 and R 4.5.3 before proceeding. R installation options are documented by [CRAN](https://cran.r-project.org/bin/linux/ubuntu/) and [Posit](https://docs.posit.co/resources/install-r/). On Ubuntu, the following system packages support virtual environments and building the pinned R dependencies:

```bash
sudo apt-get update
sudo apt-get install python3-pip python3-venv build-essential gfortran \
  cmake pkg-config libblas-dev liblapack-dev libnlopt-dev \
  libcurl4-openssl-dev libssl-dev libxml2-dev
```

System installation is an explicit setup step. The pipeline itself never installs software or downloads references.

## Create the project environment

From the repository root:

```bash
python3 --version
Rscript --version
python3 -m venv --without-pip .venv
python3 -m pip --python .venv/bin/python install pip==24.0 -r requirements.txt
Rscript --vanilla scripts/setup_r.R
source shell/activate.sh
python -B scripts/check_environment.py
```

The `--python` pip option requires pip 22.3 or later and installs into `.venv`, not the system Python. The R installer bootstraps renv 1.3.1 if needed and restores the lock into `.r-library`; matching installed R dependencies may also satisfy the lock. `shell/activate.sh` selects the project Python and R libraries and fixes BLAS/OpenMP thread counts to one. Source it again in each new terminal. The environment checker must report `"status": "PASS"`.

If system CMake is unavailable, install its pinned local build alternative before the R restore:

```bash
python3 -m pip --python .venv/bin/python install -r requirements-build.txt
PATH="$PWD/.venv/bin:$PATH" Rscript --vanilla scripts/setup_r.R
```

Compiler, BLAS/LAPACK and locale differences can still affect saved models. Each deployment model checks its complete recorded statistical runtime, not only the package versions. A model from another environment requires explicit revalidation or retraining; changing a lock file is not a model migration.

## First run and tests

```bash
python -B scripts/run_demo.py --output runs/demo --mode reuse
python -B scripts/run_tests_v4.py --result runs/tests/results.json
```

The demo generates eight artificial libraries and checks the expected calls for all three arms. It requires no study data, classifier databases or pretrained study model. The output ends with `PASS`; details are in [the demo guide](docs/DEMO.md). Choose a fresh output directory for each demo run.

## Acquisition tools

New FASTQ inference additionally needs minimap2, BWA, samtools, Kraken2 and BLAST+, according to the selected host policy and classifier arm. Install these separately, for example on Ubuntu:

```bash
sudo apt-get install minimap2 bwa samtools kraken2 ncbi-blast+
python -B scripts/check_environment.py --tools
python -B scripts/run_demo.py --output runs/demo-real --mode real-tools
```

The real-tool demo builds tiny artificial databases locally and runs the actual executables, including both host-removal stages and R model prediction. It makes no downloads. Tested executable versions are listed in [the resources guide](docs/RESOURCES.md). `--tools` checks availability; actual run contracts bind executable identities and versions.

For study or production inputs, follow [configuration](docs/CONFIGURATION.md), [models and references](docs/RESOURCES.md), and [resource budgets](docs/RESOURCE_LIMITS.md). The historical benchmark additionally needs the separately retained publication dataset. GUI and desktop installation are unsupported; use the [CLI entry points](LAUNCHER_GUIDE.md).
