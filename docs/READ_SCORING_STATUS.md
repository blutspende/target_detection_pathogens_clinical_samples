# Read scoring in v4.1

Current status accompanying FIGV11, 9 December 2026.

| Component | Status |
| --- | --- |
| Read-ID union and concordance | Integrated as sample-taxon features. |
| Sample-taxon GLMM | Supplies the regular v4.1 model score and baseline call. |
| Read-GLM and Read-GLM + I10 (C6) | Implemented and evaluated separately; `EVALUATED_NOT_INTEGRATED`. |
| Control-informed I09 extension (C7) | Evaluated separately; `EVALUATED_NOT_INTEGRATED`. |

The C6 read model uses alignment and classifier evidence to score read-taxon candidates, then aggregates scores into soft counts for a sample-taxon model. Training uses nominal sample-taxon labels, not verified read-level correctness. Its scores therefore are not validated probabilities of correct read classification.

Read-GLM + I10 reduced nominal cohort false negatives by 0.2500 per library (paired descriptive 95% interval: -0.3810 to -0.1500). Nominal false positives changed by +0.0417 (0.0000 to +0.1111), including two additional calls in one unspiked c0 library. This did not meet the prespecified background non-worsening criterion. The separate C7 extension also failed its integration criteria. Neither extension changed the regular pipeline or its default control annotation.

The older P4 assessment recorded `FEATURE_GAP_NOT_RUN`. B5 subsequently supplied features and C6 completed the separate read-model evaluation. Historical P4/B41 reports retain their original scope; their preparation-stage statements do not describe the later C6 result.

Evidence in the associated FIGV11 publication workspace:

- `revision/port/C6/C6_RESULTS.md` and `revision/port/C6/results/DECISION.json`.
- `revision/port/C7/C7_RESULTS.md` and `revision/port/C7/results/DECISION.json`.
- `AKTUELL/documents/MANUSCRIPT_CLEAN_FIGV11_DRAFT.md`, Supplementary Figure S6 and Table S195.

Those analysis artifacts are separate from this executable pipeline repository. No independent or clinical validation is implied.
