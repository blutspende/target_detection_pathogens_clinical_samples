# Revision-v4.1 offline prerequisites

Use the existing local Python 3 and R environments. Python core uses the standard library; the frozen benchmark needs NumPy, P4 scoring also SciPy. Sample-taxon training/inference requires R packages jsonlite and lme4 with their installed dependencies. Model packages bind the statistical runtime, feature contract and arm. A mismatch fails explicitly.

No installation, download, container pull or system change is performed. Tool paths, host reference, Kraken2 database, BLASTn database, taxonomy and source manifests must be supplied explicitly for acquisition. Database aliases and components are checked; large components require a frozen expected contract and an explicit revalidation receipt. Full real acquisition needs its own resource assessment.

See `docs/CONFIGURATION.md`. Legacy GUI and application installation entries fail closed; use the configured headless CLI. The old `pipeline_runs.log`, `ml_config.yml` and `ml-todo.md` are historical artifacts outside the supported execution path.
