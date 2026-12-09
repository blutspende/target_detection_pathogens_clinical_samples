# ML TODO for TDPCS Projektarbeit

This TODO describes the machine-learning workflow that must be implemented **outside the main TDPCS pipeline**. The main TDPCS pipeline should produce an **ML-ready read-level output** and stop before the existing GLMM/GLM classification step. A separate ML analysis script must then load these ML-ready tables, label the data using an external truth table, run fixed-threshold baselines and ML models, and save all results in a structured results folder.

The goal is to compare fixed thresholds, BLASTn-only features, Kraken2-only features, and combined BLASTn+Kraken2 features using a leave-one-experiment-out validation design.

---

## 1. Pipeline boundary for the Projektarbeit

### Required change

For the Projektarbeit, the TDPCS pipeline must stop after generating the ML-ready read-level table.

Do **not** run the old integrated GLMM/GLM step inside the pipeline for this analysis.

### Intended workflow

```text
FASTQ input
→ TDPCS main path
→ host removal
→ Kraken2 classification
→ BLASTn classification
→ split BLASTn and Kraken2 taxon outputs
→ combined taxon logic
→ ML-ready table
→ STOP PIPELINE HERE
→ external ML analysis script
```

### Implementation advice for Codex

Add a pipeline option such as:

```bash
--stop-after-ml-ready
```

or:

```bash
--ml-ready-only
```

When enabled, the pipeline should:

1. Run the normal main classification path.
2. Generate the ML-ready output tables.
3. Skip `train_glmm.R`, `run_glmm.R`, or any old integrated GLMM scoring step.
4. Print/log a clear message:

```text
ML-ready output generated. Stopping before GLMM/GLM classification as requested.
```

Ignore any negative-control-specific pipeline path such as `run_tdcs_dev_negative.sh` for the Projektarbeit. All project samples should be processed through the normal main path. Negative controls can be represented later in the ML label file and analysis metadata.

---

## 2. Expected ML-ready input folder

The external ML script should receive a folder containing one or more ML-ready tables.

Example:

```text
/path/to/ml_ready_tables/
├── experiment_01_ml_ready.csv
├── experiment_02_ml_ready.csv
├── experiment_03_ml_ready.csv
├── experiment_04_ml_ready.csv
├── experiment_05_ml_ready.csv
├── experiment_06_ml_ready.csv
├── experiment_07_ml_ready.csv
└── experiment_08_ml_ready.csv
```

Each table must contain at least:

```text
read_id
experiment_id
sample_id
barcode
is_negative_control
blast_taxon_name
kraken_taxon_name
final_taxon_name
final_taxon_rank
taxon_decision_source
taxon_agreement
taxon_conflict
same_genus
same_species
```

Recommended additional metadata:

```text
patient_id or donor_id
sample_type
concentration_level
spike_in_mix
run_id
batch_id
```

Important: `concentration_level` may be used for stratified evaluation, LoD plots, and reporting, but it must **not** be used as a predictor in the ML models if it describes the experimental spike-in concentration.

---

## 3. Split BLASTn, Kraken2, and combined feature sets

The ML script must define feature sets in code, not by manually creating separate CSV files. The ML-ready table should be the master input, and the script should build the following design matrices internally:

```text
X_blastn_only
X_kraken2_only
X_blastnkraken2_combined
```

---

## 4. BLASTn-only feature set

Use read-level QC features and BLASTn alignment features.

### Include

```text
read_length
gc_content
mean_qscore
log_bitscore
log10_evalue
aln_frac
pident
nident
mismatch_rate
gap_rate
length
qcovs
qcovhsp
alignment_quality
error_rate
```

### Optional but check for collinearity

```text
mismatch
gapopen
gaps
```

These are often redundant with `mismatch_rate` and `gap_rate`. For GLM/GLMM, avoid highly collinear combinations. For Random Forest, XGBoost, and NN, these can be tested but should be documented.

---

## 5. Kraken2-only feature set

Use read-level QC features and Kraken2-derived classification features.

### Include

```text
read_length
gc_content
mean_qscore
frac_main
frac_zero
frac_second
ratio_main_second
n_taxa
entropy
kraken_confidence
kraken_dominance
```

### Exclude or inspect before use

```text
kraken_read_len
flag
concentration
```

Rationale:

- `kraken_read_len` may duplicate `read_length`.
- `flag` may be uninformative if it has only one value.
- `concentration` must not be used if it represents the experimental spike-in concentration. If it is a Kraken2-internal metric, rename it to avoid confusion.

---

## 6. BLASTn + Kraken2 combined feature set

Use selected BLASTn-only features, selected Kraken2-only features, and neutral classifier-agreement features.

### Include

```text
read_length
gc_content
mean_qscore
log_bitscore
log10_evalue
aln_frac
pident
nident
mismatch_rate
gap_rate
length
qcovs
qcovhsp
alignment_quality
error_rate
frac_main
frac_zero
frac_second
ratio_main_second
n_taxa
entropy
kraken_confidence
kraken_dominance
taxon_agreement
taxon_conflict
same_genus
same_species
blast_rank
kraken_rank
taxon_decision_source
```

### Important restrictions

The combined feature set may include **how** the taxon was decided, but not the actual taxon identity as a predictor.

Allowed:

```text
taxon_agreement
taxon_conflict
same_genus
same_species
blast_rank
kraken_rank
taxon_decision_source
```

Not allowed as predictor:

```text
final_taxon_name
blast_taxon_name
kraken_taxon_name
genus_name
species_name
ncbi_taxid
kraken_taxid
```

These taxon identity fields are allowed only for labeling, aggregation, error analysis, and reporting.

---

## 7. Remove handcrafted score features from main ML inputs

Do **not** use handcrafted TDPCS scores in the primary ML comparison.

Exclude from all main ML feature sets:

```text
classifier_score
read_complexity
classification_certainty
```

Reason: these features are already derived from other variables and may represent an old TDPCS confidence score. Using them as predictors would make the comparison unfair and less interpretable.

Optional later sensitivity analysis:

```text
combined_raw
vs.
combined_raw_plus_handcrafted
```

But this must not be the primary Projektarbeit analysis.

---

## 8. Labeling strategy before ML analysis

The external ML script must include a labeling step before training.

### Required argument

The script should accept a truth-label file, for example:

```bash
--truth-file /path/to/truth_taxa.csv
```

### Recommended truth file format

Use a long-format CSV:

```text
experiment_id,sample_id,barcode,taxon_name,taxon_rank,contained
experiment_01,sample_01,barcode01,Escherichia coli,species,true
experiment_01,sample_01,barcode01,Staphylococcus aureus,species,false
experiment_01,sample_02,barcode02,Escherichia coli,species,false
experiment_01,negative_control,barcode08,Escherichia coli,species,false
```

Minimum required columns:

```text
experiment_id
sample_id or barcode
taxon_name
taxon_rank
contained
```

Recommended columns:

```text
experiment_id
sample_id
barcode
taxon_name
taxon_rank
contained
is_negative_control
concentration_level
spike_in_mix
```

### Labeling rule

For each read in the ML-ready table:

```text
label = 1
if final_taxon_name matches a taxon_name with contained == true
for the same experiment/sample/barcode

label = 0
if final_taxon_name does not match any contained == true taxon
or if the sample is a negative control
```

### Matching advice

Implement at least species-level exact matching first:

```text
final_taxon_name == taxon_name
```

Then optionally support genus-level fallback:

```text
final_taxon_rank == genus
and genus(final_taxon_name) == genus(taxon_name)
```

Ambiguous reads should be handled explicitly.

Recommended default:

```text
ambiguous final_taxon_name → exclude from primary ML training
```

Optional sensitivity analysis:

```text
ambiguous final_taxon_name → label = 0
```

The script must report how many rows were labeled as positive, negative, ambiguous, and excluded.

---

## 9. Fixed-threshold baseline analyses

The script must run the following fixed-threshold analyses:

```text
1. fixed_blastn_only
2. fixed_kraken2_only
3. fixed_blastnkraken2_combined
```

### 9.1 fixed_blastn_only

Use only BLASTn features.

Suggested initial rule:

```text
positive if:
pident >= 95
and qcovs >= 70
and length >= 100
and log10_evalue <= -10
```

Allow thresholds to be configurable in a YAML/JSON config file.

### 9.2 fixed_kraken2_only

Use only Kraken2 features.

Suggested initial rule:

```text
positive if:
kraken_confidence >= 0.5
and kraken_dominance >= 0.5
and entropy <= defined_threshold
```

Allow thresholds to be configurable.

### 9.3 fixed_blastnkraken2_combined

Use BLASTn quality plus Kraken2 agreement.

Suggested initial rule:

```text
positive if:
BLASTn rule is positive
and (
  same_species == true
  or same_genus == true
  or taxon_decision_source in ["both_agree_species", "blast_species_kraken_genus_support", "blast_only_high_quality"]
)
and taxon_conflict == false
```

The script must save predictions for every fixed-threshold method.

---

## 10. ML models to implement

The script must support all 15 ML combinations.

### BLASTn-only models

```text
4. GLM_blastn_only
5. GLMM_blastn_only
6. RF_blastn_only
7. XGBoost_blastn_only
8. NN_blastn_only
```

### Kraken2-only models

```text
9. GLM_kraken2_only
10. GLMM_kraken2_only
11. RF_kraken2_only
12. XGBoost_kraken2_only
13. NN_kraken2_only
```

### BLASTn + Kraken2 combined models

```text
14. GLM_blastnkraken2_combined
15. GLMM_blastnkraken2_combined
16. RF_blastnkraken2_combined
17. XGBoost_blastnkraken2_combined
18. NN_blastnkraken2_combined
```

---

## 11. Model definitions and implementation notes

### 11.1 GLM / logistic regression

Purpose: interpretable baseline ML model.

Recommended model type:

```text
binomial logistic regression
```

R formula example:

```r
label ~ selected_features
```

Use scaling/centering for numeric predictors.

Check multicollinearity before final interpretation.

### 11.2 GLMM

Purpose: read-level classification with grouped random effects.

Recommended random effects:

```text
(1 | experiment_id)
optional: (1 | sample_id)
optional: (1 | final_taxon_name) only as random effect, not fixed predictor
```

Important:

- Do not use `final_taxon_name` as a normal fixed predictor.
- For leave-one-experiment-out prediction, use population-level predictions for unseen experiment IDs.
- If the GLMM fails to converge, save the error and continue the full analysis.

### 11.3 Random Forest

Purpose: robust nonlinear tabular model.

Recommended output:

```text
class probability for label == 1
feature importance
permutation importance if possible
```

Use class weighting or balanced sampling if labels are imbalanced.

### 11.4 XGBoost / Gradient Boosting

Purpose: strong nonlinear tabular benchmark.

Recommended output:

```text
class probability for label == 1
feature importance
best hyperparameters
```

Use nested or training-only tuning inside each leave-one-experiment-out fold.

Never tune on the held-out experiment.

### 11.5 Neural Network

Purpose: exploratory comparison model.

Keep it small because the number of independent experiments is limited.

Recommended architecture:

```text
input layer
1 to 2 hidden dense layers
ReLU activation
dropout
sigmoid output
```

Use early stopping on training-internal validation data only.

Save NN results but do not make it the primary conclusion unless it clearly generalizes across experiments.

---

## 12. Leave-one-experiment-out validation

The script must use leave-one-experiment-out cross-validation.

```text
Fold 1: train on experiments 2-8, test on experiment 1
Fold 2: train on experiments 1,3-8, test on experiment 2
...
Fold 8: train on experiments 1-7, test on experiment 8
```

Implementation rules:

1. Split by `experiment_id`, never by random read split.
2. Preprocessing must be fit only on training data.
3. Scaling parameters must be estimated only from training data.
4. Imputation parameters must be estimated only from training data.
5. Feature selection must be done only inside the training fold.
6. Hyperparameter tuning must be done only inside the training fold.
7. The held-out experiment must be untouched until final prediction.

The script must fail with a clear error if `experiment_id` is missing.

---

## 13. Required metrics

### Read-level metrics

For every baseline/model/fold:

```text
ROC_AUC
PR_AUC
accuracy
balanced_accuracy
sensitivity
specificity
precision
F1
Brier_score
N_positive_true
N_negative_true
N_positive_predicted
N_negative_predicted
```

### Negative-control metrics

For negative controls:

```text
false_positive_reads_in_negative_controls
false_positive_taxa_in_negative_controls
false_positive_rate_negative_controls
```

### Optional Probe × Bacterium aggregation

After read-level prediction, optionally aggregate to sample/taxon level:

```text
sum_probability
mean_probability
median_probability
max_probability
n_reads_total
n_reads_probability_ge_0_5
n_reads_probability_ge_0_8
fraction_high_confidence_reads
```

Suggested sample/taxon call:

```text
positive if:
sum_probability >= x
and n_reads_probability_ge_0_8 >= n
```

This aggregation should be secondary. The primary model comparison is read-level.

---

## 14. Required output folder structure

The external ML analysis script should write results to a user-defined output path:

```bash
--output-dir /path/to/ml_results/
```

Recommended structure:

```text
ml_results/
├── 00_inputs_checked/
│   ├── merged_ml_ready_labeled.csv
│   ├── label_summary.csv
│   └── feature_set_summary.csv
│
├── 01_fixed_thresholds/
│   ├── fixed_blastn_only/
│   │   ├── predictions_per_read.csv
│   │   ├── metrics_per_fold.csv
│   │   └── metrics_summary.csv
│   ├── fixed_kraken2_only/
│   │   ├── predictions_per_read.csv
│   │   ├── metrics_per_fold.csv
│   │   └── metrics_summary.csv
│   └── fixed_blastnkraken2_combined/
│       ├── predictions_per_read.csv
│       ├── metrics_per_fold.csv
│       └── metrics_summary.csv
│
├── 02_ml_blastn_only/
│   ├── GLM_blastn_only/
│   ├── GLMM_blastn_only/
│   ├── RF_blastn_only/
│   ├── XGBoost_blastn_only/
│   └── NN_blastn_only/
│
├── 03_ml_kraken2_only/
│   ├── GLM_kraken2_only/
│   ├── GLMM_kraken2_only/
│   ├── RF_kraken2_only/
│   ├── XGBoost_kraken2_only/
│   └── NN_kraken2_only/
│
├── 04_ml_blastnkraken2_combined/
│   ├── GLM_blastnkraken2_combined/
│   ├── GLMM_blastnkraken2_combined/
│   ├── RF_blastnkraken2_combined/
│   ├── XGBoost_blastnkraken2_combined/
│   └── NN_blastnkraken2_combined/
│
├── 05_comparisons/
│   ├── all_metrics_long.csv
│   ├── all_metrics_summary.csv
│   ├── model_ranking_by_PR_AUC.csv
│   ├── model_ranking_by_F1.csv
│   └── feature_set_comparison.csv
│
├── 06_plots/
│   ├── ROC_curves/
│   ├── PR_curves/
│   ├── confusion_matrices/
│   ├── metric_boxplots/
│   └── negative_control_false_positives/
│
└── 07_logs/
    ├── ml_analysis.log
    ├── warnings.log
    └── failed_models.csv
```

Each individual model folder should contain:

```text
predictions_per_read.csv
metrics_per_fold.csv
metrics_summary.csv
confusion_matrix_per_fold.csv
feature_importance.csv if available
model_config_used.json
runtime.txt
```

---

## 15. External ML script interface

Create a new separate script, for example:

```text
R/run_ml_model_comparison.R
```

Alternative Python implementation is acceptable, but use one main entry point.

Recommended CLI:

```bash
Rscript R/run_ml_model_comparison.R \
  --input-dir /path/to/ml_ready_tables/ \
  --truth-file /path/to/truth_taxa.csv \
  --output-dir /path/to/ml_results/ \
  --config /path/to/ml_config.yml \
  --experiment-col experiment_id \
  --taxon-col final_taxon_name \
  --label-mode species_exact \
  --exclude-ambiguous true
```

### Required arguments

```text
--input-dir
--truth-file
--output-dir
--experiment-col
--taxon-col
```

### Optional arguments

```text
--config
--label-mode
--exclude-ambiguous
--run-fixed-thresholds true/false
--run-ml true/false
--models GLM,GLMM,RF,XGBoost,NN
--feature-sets blastn_only,kraken2_only,blastnkraken2_combined
--seed
--threads
```

---

## 16. Config file advice

Create a YAML config file to make thresholds and model settings reproducible.

Example:

```yaml
seed: 42

fixed_thresholds:
  blastn_only:
    pident_min: 95
    qcovs_min: 70
    length_min: 100
    log10_evalue_max: -10
  kraken2_only:
    kraken_confidence_min: 0.5
    kraken_dominance_min: 0.5
    entropy_max: null
  blastnkraken2_combined:
    require_blastn_positive: true
    require_no_taxon_conflict: true
    allow_same_species: true
    allow_same_genus: true

labeling:
  label_mode: species_exact
  exclude_ambiguous: true
  negative_controls_always_negative: true

models:
  GLM:
    enabled: true
  GLMM:
    enabled: true
  RF:
    enabled: true
    n_trees: 500
  XGBoost:
    enabled: true
    nrounds: 500
    early_stopping_rounds: 25
  NN:
    enabled: true
    hidden_layers: [64, 32]
    dropout: 0.2
    epochs: 100
    early_stopping: true
```

---

## 17. Reporting requirements

At the end of the script, create a compact report table:

```text
analysis_name
feature_set
model_type
mean_ROC_AUC
sd_ROC_AUC
mean_PR_AUC
sd_PR_AUC
mean_F1
sd_F1
mean_balanced_accuracy
sd_balanced_accuracy
false_positive_taxa_negative_controls
failed_folds
```

Also create a long-format table with one row per:

```text
analysis_name × fold × metric
```

This format is needed for plotting and for later statistical comparison.

---

## 18. Final analysis list to implement

Implement exactly these 18 analyses:

```text
Fixed thresholds:
1. fixed_blastn_only
2. fixed_kraken2_only
3. fixed_blastnkraken2_combined

ML blastn_only:
4. GLM_blastn_only
5. GLMM_blastn_only
6. RF_blastn_only
7. XGBoost_blastn_only
8. NN_blastn_only

ML kraken2_only:
9. GLM_kraken2_only
10. GLMM_kraken2_only
11. RF_kraken2_only
12. XGBoost_kraken2_only
13. NN_kraken2_only

ML combined:
14. GLM_blastnkraken2_combined
15. GLMM_blastnkraken2_combined
16. RF_blastnkraken2_combined
17. XGBoost_blastnkraken2_combined
18. NN_blastnkraken2_combined
```

---

## 19. Non-negotiable rules

1. Do not use `final_taxon_name` as a fixed predictor.
2. Do not use `blast_taxon_name` or `kraken_taxon_name` as predictors.
3. Do not use handcrafted TDPCS scores in the primary ML feature sets.
4. Do not tune thresholds or hyperparameters on the held-out experiment.
5. Do not randomly split reads across training and test.
6. Always validate with leave-one-experiment-out.
7. Always save predictions per read.
8. Always save metrics per fold.
9. Always save the exact feature list used for each model.
10. If a model fails, log the failure and continue running the remaining analyses.

---

## 20. Definition of done

This task is complete when:

```text
1. The TDPCS pipeline can stop after ML-ready table generation.
2. ML-ready tables contain split BLASTn, split Kraken2, and combined taxon metadata.
3. The external ML script can load a folder of ML-ready tables.
4. The script can label reads using a truth taxa file.
5. The script creates blastn_only, kraken2_only, and combined feature sets.
6. The script excludes handcrafted score features from the primary analysis.
7. The script runs all 3 fixed-threshold analyses.
8. The script runs all 15 ML model combinations.
9. Leave-one-experiment-out validation is used for every ML model.
10. All outputs are saved in a structured results directory.
11. Summary tables and plots are created for later Projektarbeit reporting.
```
