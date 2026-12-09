# v4.1 concordance-term ablation (PORT-A1)

Removing `concordant_fraction` from the otherwise identical nested TDPCS model
reduces nominal false negatives and increases nominal false positives in this
cohort. The locked assessment is **term_helps = unklar**. The v4.1 default is
unchanged; A1 supports reporting this trade-off, not claiming general improvement
from the term or removing it from the default.

The term is computed after canonical species resolution and the prespecified
analysis projection: 851/76859 map to analysis group 851, exact BLAST ties resolve
only when every reported raw taxid maps to that group, and agreement is
recalculated afterwards. Different original species assignments can therefore
agree at analysis-group level. See [definition and source evidence](../ANALYSIS_PROJECTION.md).
This clarification changes no A1 formula, model, score or result.

All differences below are **without term minus with term**, in errors per library
with equal donor weights and equal within-donor/population library weights.
Intervals are paired pointwise 95% block-bootstrap intervals.

| Population | ΔFN [95% CI] | ΔFP [95% CI] |
| --- | --- | --- |
| c4 | -0.1250 [-0.6667; 0.2222] | 0.1250 [0.0000; 0.4286] |
| c5 | -0.2500 [-0.5714; 0.0000] | 0.1250 [0.0000; 0.3333] |
| c4+c5 | -0.1875 [-0.5625; 0.0714] | 0.1250 [0.0000; 0.2857] |
| Cohort | -0.1667 [-0.3333; -0.0333] | 0.0625 [0.0238; 0.1042] |

The 13 changed outer calls comprise nine additional nominal TP, one lost TP and
three additional nominal FP after removing the term. The complete finite-cohort
report, including unfavorable results, is at the project-relative path
`revision/port/A1/A1_RESULTS.md`. Its core table is backed by
`results/PAIRED_CONTRASTS_CI.tsv`; individual changes are in
`results/CHANGED_CALLS.tsv` under that directory.

The mandatory with-term refit passed a gate fixed before fitting: all 5,092 outer
calls and all inner calls are identical to the frozen original; maximum outer
probability drift is 9.314e-7, within the predeclared absolute 1e-6 tolerance.
Training scalers, folds and threshold-defining inner candidates match exactly.
The tolerance accommodates reducing the historical 16 BLAS threads to one;
R and package versions match. Evidence: A1 `results/precheck/GATE.json`,
`results/INPUT_MANIFEST_BEFORE.json` and `results/ARTIFACT_REVIEW.json`.

After this gate, `A1_METHOD_LOCK.json` was frozen before the first without-term
fit. Exactly one ablation removes only `concordant_fraction`; the two arm-count
predictors, file_id random intercept, training-only scaling, six outer flowcell
blocks, five inner holdouts per outer fold, seed 20261128 and inner PPV>=0.85
threshold-selection algorithm are unchanged. Each specification has 36 fits.
Thresholds are selected again within the same inner folds, so this is a comparison
of complete trained procedures. It is not coefficient zeroing at a fixed threshold.

Paired uncertainty uses 10,000 identical draws from six physical flowcell blocks,
seed 20261129, compact JSON draw hash
`c6f82834707f9518299d56e7d128fec50ccdd00f62f85b314a5e02cc73c2beb9`.
EPI2ME-common train85 and EPI2ME-native fixed0p5 are separate frozen references.
All 216 checked B41 values, including the with-term FN/FP contrasts and interval
limits, reproduce exactly. Recall and B0/Boff/Boff45/Bcohort are reported separately.
Evidence: A1 `results/DRAW_RECEIPT.json`, `results/VALIDATION.json` and the full report.

All 72 actual model frames, labels, scalers and random intercepts passed artifact
review; all models converged without singularity or recorded warnings. All twelve
inner thresholds passed exhaustive candidate review. Complete inner/outer
coefficients with model-based Wald CIs and diagnostics are retained in A1
`results/ALL_COEFFICIENTS.tsv` and `results/FIT_DIAGNOSTICS.tsv`.

The evaluation implementation is `scripts/concordance_ablation_v41.py`; it reads
the frozen inputs and saved refits and writes only the A1 directory. Historical
identifiers pass through `scripts/legacy_adapter/__init__.py`, as specified in
`docs/LEGACY_MAPPING.md`. The A1 directory also retains the stage-specific R refit,
adapter, lock and artifact-review scripts. Do not initialize a new trial over the
populated A1 artifacts; the frozen lock binds their exact hashes.

Validation command, run from the project root (not the worktree root):

```bash
nice -n 10 env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python3 -B -m unittest discover -s publ_pipeline_v4x_port_wt/tests \
  -p test_concordance_ablation_v41.py -v
```

Five tests cover the exact draw stream, donor weighting when donors share a
flowcell, paired differences, undefined recall and the locked trade-off decision.
Their recorded output is A1 `results/TESTS.stderr.log`. The independent artifact
review did not fit additional models. No new classification, acquisition,
production model or deployment threshold was created. P3/P4/K41 source hashes are
unchanged at A1 finalization, as verified by its input manifests and final receipt.
The later PORT-A2-R1 documentation amendment preserves that K41 catalog at
`revision/port/K41/amendments/PORT-A2-R1/pre_amendment/K41_OUTPUTS.sha256`.
The A1 manifest continues to bind that historical catalog; its bytes and lock
were not updated for the later documentation correction. The current K41
catalog explicitly records the amended definition, generator and preserved originals.

This remains exploratory evidence from eight donors and six blocks with nominal
spike-in labels. The CIs condition on the fitted models and selected thresholds;
they do not quantify full retraining uncertainty or clinical specificity. A1
does not establish superiority at matched background. I12 was discarded; lack of
external validation is a limitation only.
