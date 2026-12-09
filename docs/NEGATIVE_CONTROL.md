# Mandatory negative-control annotation

TDPCS, Kraken2-Arm and BLASTn-Arm each preserve their own sample-taxon Basiscall. The module always reports control IDs, count/exposure provenance, smoothed rates, enrichment, baseline score/threshold, support, gate, reason and optional filtered decision. Default `annotate` preserves `final_call = base_call`. Filtering is explicit. Missing control identity, exposure or evidence is `not_evaluable` (“nicht auswertbar”), never a zero-count control or silently successful filter.

Positive c1–c5 samples pair with exactly one c0 of the same donor and physical flowcell. A c0 target uses pooled c0 outside its entire physical flowcell and donor. Counts are arm-specific; TDPCS uses unique read-ID union per taxon. Exposures are all post-host reads before length/scope filtering. Pool counts/exposures are summed before adding the pseudocount once. c0 denotes unspiked whole blood, with no established blank/NTC equivalence.

NC4_MIN3 comes from `revision/port/P3/P3_LOCK_FINAL.json:primary_rule`: xs≥3 and `(2*xs+1)*(NC+1) >= 4*(2*xC+1)*(Ns+1)`. It is an exact inclusive integer predicate, applied after the saved arm model call. No smoothing/tolerance change, subtraction, refit or new calibrated probability is introduced. I02 annotations (`low_support`, pool size, exposure, pseudocount fraction) do not change calls.

P4_NESTED_NC comes from `revision/port/P4/P4_METHOD_LOCK.json:parameters,fixed_parameters`. Its six-fold choices and serialized coefficients/scalers/thresholds are read without optimization. `scripts/p4_v41.py` implements the inference algebra; default annotation reports P4 score/call beside the unfiltered and NC4 calls. P4 is a separately locked score decision and can add calls relative to the baseline: selecting it as the optional decision uses its exact original call, rather than inventing a baseline-AND-P4 method. It is not a calibrated contamination probability. The six-fold lock supports historical OOF reuse only. An absent P4 binding is explicitly annotated, and cannot activate P4 filtering; unseen-sample P4 deployment requires a separately validated artifact.

P3/P4 are adverse evidence, not filter recommendations. P3 primary ≥200-bp c4/c5 recall fell from 40.91→1.14% (Kraken2-Arm), 47.16→1.70% (BLASTn-Arm), 42.61→1.14% (TDPCS). All c5 TP fell to zero. c0 calls fell 41→9, 43→9, 42→9. Sources: `revision/port/P3/P3_RESULTS.md`, tables “Kerntabellen”/“Moduleffekt”, and `results/primary_frozen_ge200/PER_LIBRARY_COUNTS.tsv`. Reduced background alone does not establish a useful method.

P4 tested 18 variants / 324 fold-arm trials with inner-only selection, including six failed inner fits, and reported `NO_SUPERIOR_METHOD`, `robust=false`, common/native “nein” for every arm (`revision/port/P4/P4_STATUS.json`, `P4_RUN_RECEIPT.json`). No variant is promoted after inspecting the outer blocks. K41 recommends retaining the unfiltered union with its existing read-concordance term (`revision/port/K41/K41_STATUS.json:recommended_default_for_v41`). That K41-stage utility assessment preceded the later [A1 term ablation](port/V41_ABLATION_CONCORDANCE.md), which reports a trade-off with `term_helps = unklar`. The term uses agreement after canonical species resolution and the prespecified analysis projection; see [definition and source evidence](ANALYSIS_PROJECTION.md).

The B41 regression checks exact TP/FP/FN/TN per library and arm against both P3 and P4, every primary NC4 gate/call, P4 support/calls and scores, plus paired uncertainty. It does not rerun fitting or classification. FN/FP are separate endpoints, c4/c5 separate strata. Shared fixed control references and the small examined cohort limit uncertainty interpretation; no clinical specificity or matched-background superiority is claimed.

The eight c0 libraries were already classified, used as nominal negative training examples and evaluated in the historical run. The old adaptive negative-control filter was disabled in 48/48 configurations. Evidence: `revision/port/P1/P1_NEGCTRL_USAGE.md`, Belegtabelle; this is not a claim that controls were unused altogether.

P4 ≥200-bp results (percent recall; background calls/library), from `revision/port/P4/results/outer/METRICS_CI.tsv`, keyed by method, population and metric:

| Arm | c4 recall [95% CI] | c5 recall [95% CI] | B0 [95% CI] | Boff [95% CI] |
| --- | ---: | ---: | ---: | ---: |
| Kraken2-Arm | 31.82 [16.67; 46.28] | 23.86 [12.99; 31.31] | 2.000 [1.500; 2.500] | 0.200 [0.022; 0.422] |
| BLASTn-Arm | 38.64 [22.73; 50.00] | 29.55 [15.15; 38.18] | 0.875 [0.286; 1.625] | 0.175 [0.022; 0.356] |
| TDPCS | 38.64 [24.24; 50.00] | 27.27 [15.15; 34.55] | 1.000 [0.286; 1.750] | 0.275 [0.044; 0.578] |

P4 partly recovers detection compared with NC4_MIN3, but its locked anchor/grid/robustness criteria still fail. These values do not justify selecting another variant or changing the default after outer evaluation. The B41 regression checks the frozen P4 calls, rather than performing another search.
