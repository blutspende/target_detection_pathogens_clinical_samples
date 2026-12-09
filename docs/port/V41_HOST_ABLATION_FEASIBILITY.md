# I11 hostpass ablation: saved-data feasibility

PORT-A3 completed the descriptive read census and stopped the accuracy
ablation with **`STOP_NEEDS_RECLASSIFICATION`**. Keep the v4.1 host defaults.

Across all 48 libraries, the second hostpass removes 990.696
additional reads after minimap2, including 423.108 reads ≥200 bp. Omitting
both hostpasses would restore 52.417.108 additional reads ≥200 bp after the
same QC. Primary, short-read and native EPI2ME raw assignments were checked:
their read IDs are restricted to the pool after both hostpasses. They do not
supply microbial classifications for the restored reads. Host alignment alone
does not establish microbial loss or improved FN/FP.

The audit passed all 48 pool/ID/exposure gates and the historical primary
evidence receipt hashes. No new classification, hostpass, fit, threshold
selection or outer-test accuracy evaluation was performed. FN/FP effects,
paired CIs and biological collateral loss remain unavailable. For BWA-only,
BWA decisions on the minimap2-removed pool are also missing.

Project-relative deliverables:

- `revision/port/A3/A3_FEASIBILITY.md`: evidence paths/lines and scope.
- `revision/port/A3/A3_METHOD_LOCK.json`: rules fixed before the read census.
- `revision/port/A3/A3_RESULTS.md`: complete census, c4/c5 separately, uncertainty
  limits, resource scenarios and minimal future classification plan.
- `revision/port/A3/results/PER_LIBRARY_HOST_ACCOUNTING.tsv` and
  `CLASSIFICATION_COVERAGE.tsv`: all libraries and checked search outputs.
- `revision/port/A3/A3_TRIAL_LOG.tsv`: every considered/rejected variant.

Historical BLASTn peaks of 254.65–257.43 GiB do not support execution under a
16 GiB budget. Future work is a separate resource-gated task. The unchanged
common/native outputs remain old-input references. No matched-background
superiority claim follows. Historical names are interpreted through the
[documented adapter](../LEGACY_MAPPING.md).
