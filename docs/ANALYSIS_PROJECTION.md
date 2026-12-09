# Read concordance after analysis projection

TDPCS model features are formed **after canonical species resolution and the prespecified analysis projection**. For an analysis taxon t, K and B are the sets of distinct read IDs assigned to t by the Kraken2-Arm and BLASTn-Arm after both steps. Agreement A counts their intersection; U counts their union. The existing formulas remain `concordant_count = A = |K∩B|`, `union_count = U = |K|+|B|−A` and `concordant_fraction = A/U`. Read agreement differs from both arms supporting a taxon on disjoint reads.

For the frozen revision analysis, the bound policy maps canonical species 851 and 76859, including resolvable descendants, to the prespecified operational analysis group 851. An unresolved exact BLAST tie can support that group only when every reported raw taxid maps to it. Missing/deleted IDs, higher genus assignments and other taxa are not promoted into the group. The projection preserves original species fields and recalculates `evidence_state` afterwards. Thus `both_agree` can describe analysis-group agreement even when original species assignments differed or the original BLAST species field was unresolved. This does not equate the species taxonomically or absorb the entire genus. Other inputs use their explicitly bound policy; the group is not inferred from names.

Source evidence (worktree paths unless project-relative `revision/`):

- `scripts/evidence.py:83–96`: canonical species resolution and the original agreement state.
- `scripts/analysis_projection.py:27–31,54–69`: restricted tie resolution, original species fields, group projection and recalculated agreement.
- `revision/inputs/ANALYSIS_POLICY_S07.json:48–56`: prespecified 851/76859 → 851 group and restrictions.
- `revision/port/P1/P1_CONSENSUS_DIFF.md:52`: the documented possibility of additional candidates/concordance after grouping.
- `scripts/sample_taxon_features.py:19–37`: sets of read IDs, union and concordance features from the projected ledger.

PORT-A2-R1 corrects K41 REVIEW1/R1 (MINOR) in the explanation only. Preserved originals and the amendment are at the project-relative path `revision/port/K41/amendments/PORT-A2-R1/`; the current `K41_OUTPUTS.sha256` records the amendment. Historical receipts and A1 input manifests retain their original meaning and hashes. Numerical results, feature formulas, scores and method locks are unchanged. Historical combined-arm identifiers are read through the [documented adapter](LEGACY_MAPPING.md).
