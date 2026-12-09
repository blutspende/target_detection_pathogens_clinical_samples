# Offline demos

Follow [installation](../INSTALLATION.md) and activate the environment first. Run these commands from the repository root. Every command requires a **new** output directory under `runs/`; existing directories are rejected.

## Retained-evidence demo

```bash
python -B scripts/run_demo.py --output runs/demo --mode reuse
```

This creates eight artificial libraries: four donors, each with a c0 control and a c1 sample. All read evidence and stored out-of-fold predictions are synthetic. It exercises the public configured controller, evidence import, feature checks, all three arms, control annotation and reporting.

Expected output:

```text
PASS: .../runs/demo/DEMO_RESULT.json
```

The receipt has `status: PASS`, `mode: reuse`, `libraries: 8` and these baseline/final call totals:

| Arm | Baseline calls | Final calls |
| --- | ---: | ---: |
| Kraken2 | 4 | 4 |
| BLASTn | 8 | 8 |
| TDPCS | 8 | 8 |

The demo asserts these totals. Final calls equal baseline calls because the default control mode annotates them. These artificial totals do not estimate sensitivity or specificity.

## Actual classifier execution

```bash
python -B scripts/run_demo.py --output runs/demo-real --mode real-tools
```

Requires R and the acquisition executables listed in [resources](RESOURCES.md). The script creates deterministic random host and microbial reference sequences, local Kraken2/BLAST/BWA indexes, synthetic FASTQ reads and a synthetic R model. It then executes actual minimap2, samtools, BWA, Kraken2, BLASTn and R prediction through the public controller. No external database, human sequence, study read or downloaded model is used.

The demo checks eight completed libraries, all three arms and these designed quantities per library:

| Library | Input reads | After initial QC | After host removal | Expected classifier support after the 200-bp cutoff |
| --- | ---: | ---: | ---: | --- |
| c0 | 7 | 5 | 3 | taxid 30: 2 reads |
| c1 | 11 | 9 | 7 | taxid 20: 4 reads; taxid 30: 2 reads |

One short read remains in the post-host denominator but does not pass the classifier length cutoff. Two host reads are removed; the initial QC removes one low-quality and one low-complexity read. Both classifiers must recover exactly the specified support. Taxon names/IDs are toy identifiers in this demo.

This verifies the actual software interfaces on tiny artificial inputs. It does not validate production databases, cohort reproduction, diagnostic performance or a deployable clinical model.

For an additional wiring check without installed classifiers, `--mode synthetic-infer` uses explicit classifier/host-removal stubs with real R model invocation. Its receipt sets `real_classifiers: false`.

## Files to inspect

- `DEMO_RESULT.json`: checked result and scope.
- `inputs/config.json`: a complete runnable configuration with generated inputs.
- `inputs/output/STATUS.json`, `RESOURCE_LIMITS.json`, `ARM_SUMMARY.json`, `REPORT.md`: run status and summaries.
- `inputs/output/arms/*/baseline/CALLS.tsv`: baseline sample-taxon calls.
- `inputs/output/arms/*/controls/NC4_MIN3/CALLS.tsv`: calls, scores and control annotations.
- `reference_setup/`: actual-tool database build commands and logs, in `real-tools` mode.

All generated artifacts remain under `runs/` and are ignored by Git. Demo inputs and models are unsuitable for biological use.
