# Historical implementation provenance

This directory preserves porting decisions, inventories, source bindings and acceptance reports associated with the FIGV11 publication work. Paths into `revision/`, `AKTUELL/` and older checkouts identify the separate publication workspace; they are not files promised by a standalone clone.

Start with the current [README](../../README.md), [installation guide](../../INSTALLATION.md), [configuration](../CONFIGURATION.md) and [read-scoring status](../READ_SCORING_STATUS.md) for supported use. Historical limits, file inventories, author metadata and preparation-stage decisions in this directory describe their original snapshots.

The old root `pipeline_runs.log`, `ml-todo.md`, `ml_config.yml` and empty `.Rhistory` were removed from the current source tree during publication preparation. They remain in Git history and the original author workspace. Their removal does not change scientific results. Historical source inventories are intentionally preserved as records of those earlier files.

The publication-preparation changes add environment locks, executable demos, configurable resource budgets and checkout-local runtime files. The frozen publication analyses were not recomputed by this cleanup. Current verification and its scope are recorded in [publication preparation](../PUBLICATION_PREPARATION.md).
