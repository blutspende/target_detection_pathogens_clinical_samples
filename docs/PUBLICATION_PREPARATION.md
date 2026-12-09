# Publication preparation accompanying FIGV11

Verified locally on 9 December 2026. Project title: **Target Detection of Pathogens in Clinical Samples Pipeline**. The versioned GitHub release is created separately by the author.

## Changes

- Explicit Python and R dependency locks, setup instructions and a non-installing environment checker.
- Offline demos with checked expected outputs; an optional demo builds tiny local references and executes the actual acquisition tools.
- Explicit input-byte, address-space and time budgets, preserving previous defaults; requested/effective limits are recorded and inherited process limits are respected.
- Checkout-local runtime scratch files and reference locks; executable main shell wrapper.
- Removal of old root logs, unused ML work notes/configuration and empty R history. Historical provenance remains labeled under `docs/port/` and in Git history.
- MIT license and CFF citation metadata naming only `tidi42`.

## Verification

| Check | Result and scope |
| --- | --- |
| Python/R dependency restore and environment check | PASS on Ubuntu 24.04 x86_64, Python 3.12.3, R 4.5.3. Python packages installed in a new virtual environment; the R lock was restored with required source builds and matching installed dependencies. |
| Unit/integration suite | 93 passed, 0 failed, 0 skipped. The four added tests cover budget validation, input-budget enforcement with unchanged reuse calls, inherited child memory caps and configured deadline cleanup. |
| Retained-evidence demo | PASS: eight artificial libraries; expected baseline/final call totals 4 Kraken2, 8 BLASTn, 8 TDPCS. |
| Actual-tool demo | PASS: eight artificial libraries, real minimap2/BWA/samtools/Kraken2/BLASTn execution and R prediction, expected post-QC/post-host counts and exact classifier-support counts. Tool versions are recorded in [resources](RESOURCES.md). |
| Main shell entry point | `shell/run_tdcs_main.sh --version` succeeds after restoring the executable bit. |

The documented commands reproduce these checks. Detailed generated receipts and logs are ignored under `runs/`; no study reads or generated model/database files are committed. The source supports the same default sample-taxon scoring and control annotation. Feature calculation, model fitting/prediction and scientific decision formulas were not modified by this cleanup.

## Scope and remaining external artifacts

The actual-tool demo uses artificial sequences, miniature databases and synthetic models. It is not a production-database test, a rerun of the study cohort, a clinical validation or an independent scientific review. Frozen publication analyses, FIGV11 documents and response locations were not rebuilt or recomputed.

Study-trained deployment models, raw study inputs and frozen reference packages remain separate and must be available with compatible contracts to reproduce the study or process biological samples. Their availability is stated in [resources](RESOURCES.md). Producer-code and runtime changes can invalidate older model bindings; matching contracts require explicit validation. This preparation does not create a release, tag, data deposit or DOI, and does not by itself close the publication's code/data-availability item.
