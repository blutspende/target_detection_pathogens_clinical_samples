# Pure, explicit sample-taxon modeling helpers; no package installation or top-level fits.
model_runtime <- function() {
  roots <- c('lme4','jsonlite')
  deps <- tools::package_dependencies(roots,db=utils::installed.packages(),which=c('Depends','Imports','LinkingTo'),recursive=TRUE)
  packages <- sort(setdiff(unique(c(roots,unlist(deps))),'R'))
  versions <- lapply(packages,function(p)if(requireNamespace(p,quietly=TRUE))as.character(utils::packageVersion(p)) else 'MISSING')
  names(versions) <- packages
  list(schema='tdpcs-statistical-runtime-1',R=as.character(getRversion()),platform=R.version$platform,
       packages=versions,BLAS=unname(extSoftVersion()[['BLAS']]),LAPACK=La_version(),
       locale=Sys.getlocale(),thread_environment=as.list(Sys.getenv(c('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'))))
}
assert_model_runtime <- function(expected) {
  if (!is.list(expected) || !identical(expected,model_runtime())) stop('Statistical runtime lock mismatch or missing; refit/revalidate explicitly')
}

feature_whitelist <- list(
  tdpcs = c("log1p_kraken_per_million", "log1p_blast_per_million", "concordant_fraction"),
  kraken = "log1p_kraken_per_million", blast = "log1p_blast_per_million")

read_revision_csv <- function(path) {
  read.csv(path, stringsAsFactors = FALSE, colClasses = "character", check.names = FALSE,
           na.strings = c("", "NA"))
}
require_columns <- function(d, columns) {
  if (!all(columns %in% names(d))) stop("Missing required columns: ", paste(setdiff(columns, names(d)), collapse=", "))
}
row_key <- function(d) {
  require_columns(d, c("library_id", "checkpoint", "taxid"))
  if (anyNA(d[, c("library_id", "checkpoint", "taxid"), drop=FALSE])) stop("Missing row identity")
  if (any(grepl("\r", unlist(d[, c("library_id", "checkpoint", "taxid")])))) stop("Invalid identity separator")
  paste(d$library_id, d$checkpoint, d$taxid, sep="\r")
}
sample_key <- function(d) paste(d$library_id, d$checkpoint, sep="\r")
as_bool <- function(x) {
  x <- tolower(as.character(x))
  if (anyNA(x) || !all(x %in% c("true", "false", "1", "0"))) stop("Explicit boolean required")
  x %in% c("true", "1")
}

validate_spec <- function(spec) {
  required <- c("schema", "unit", "arm", "predictors", "model_type", "random_effect", "ppv_target", "seed",
                "model_id", "design_confirmed", "design_note", "truth_panel_complete", "evidence_contract", "allow_singular", "calibration")
  if (!all(required %in% names(spec))) stop("Incomplete explicit model spec")
  if (spec$schema != "tdpcs-model-spec-1" || spec$unit != "sample_taxon") stop("Invalid model unit/schema")
  if (!spec$arm %in% names(feature_whitelist)) stop("Unknown arm")
  if (is.null(spec$validation_unit)) spec$validation_unit <- "explicit_group"
  if (!spec$validation_unit %in% c("explicit_group","flowcell_blocked_donor")) stop("Unsupported validation unit")
  spec$predictors <- as.character(unlist(spec$predictors))
  if (!length(spec$predictors) || anyDuplicated(spec$predictors) || !all(spec$predictors %in% feature_whitelist[[spec$arm]]))
    stop("Predictors must be an explicit arm-specific whitelist; identities/truth/design metadata prohibited")
  if (!spec$model_type %in% c("glmm", "glm") || spec$random_effect != "file_id") stop("Explicit glmm/glm and file_id design required")
  if (!isTRUE(spec$design_confirmed) || !isTRUE(spec$truth_panel_complete) || !is.character(spec$design_note) ||
      !nzchar(spec$design_note)) stop("OPEN: confirm design meaning/independence and complete truth panel explicitly")
  if (!is.character(spec$evidence_contract) || length(spec$evidence_contract) != 1L ||
      !nzchar(spec$evidence_contract) || spec$evidence_contract == "UNVERIFIED") stop("Explicit evidence contract required")
  if (!is.numeric(spec$ppv_target) || length(spec$ppv_target)!=1L || !is.finite(spec$ppv_target) || spec$ppv_target<=0 || spec$ppv_target>1)
    stop("PPV target must be in (0,1]")
  if (!is.numeric(spec$seed) || length(spec$seed)!=1L || !is.finite(spec$seed) || spec$seed != as.integer(spec$seed)) stop("Explicit integer seed required")
  if (!is.character(spec$model_id) || length(spec$model_id)!=1L || !nzchar(spec$model_id)) stop("Explicit model ID required")
  if (!is.logical(spec$allow_singular) || length(spec$allow_singular)!=1L) stop("Explicit singular-fit policy required")
  if (spec$calibration != "none") stop("Fitted calibration is deferred; supported setting is none (uncalibrated)")
  spec
}

validate_design <- function(design, validation_unit="explicit_group") {
  cols <- c("library_id", "checkpoint", "group_id", "file_id", "is_control")
  require_columns(design, cols)
  if (anyNA(design[,cols]) || any(!nzchar(as.character(unlist(design[,cols]))))) stop("OPEN: complete explicit grouping metadata required")
  if (anyDuplicated(sample_key(design))) stop("Duplicate design sample/checkpoint")
  design$is_control <- as_bool(design$is_control)
  if (any(vapply(split(design$group_id, design$library_id), function(x) length(unique(x))!=1L, logical(1))))
    stop("Library checkpoints cannot cross outer groups")
  if (any(vapply(split(design$group_id, design$file_id), function(x) length(unique(x))!=1L, logical(1))))
    stop("Random-effect group cannot cross independent outer groups")
  if (validation_unit=="flowcell_blocked_donor") {
    require_columns(design,c("donor_id","flowcell_id"))
    if(anyNA(design[,c("donor_id","flowcell_id")]) || any(!nzchar(as.character(unlist(design[,c("donor_id","flowcell_id")]))))) stop("Explicit donor/flowcell metadata required")
    if(any(vapply(split(design$group_id,design$flowcell_id),function(x)length(unique(x))!=1L,logical(1))) ||
       any(vapply(split(design$flowcell_id,design$group_id),function(x)length(unique(x))!=1L,logical(1)))) stop("Shared flowcell cannot cross primary validation groups")
  }
  if ("donor_id" %in% names(design) && any(vapply(split(design$group_id,design$donor_id),function(x)length(unique(x))!=1L,logical(1))))
    stop("Donor cannot cross primary validation groups")
  if (length(unique(design$group_id)) < 4L) stop("Nested LOGO requires at least four explicit independent groups")
  design
}

validate_features <- function(d, spec) {
  require_columns(d, c("schema", "unit", "library_id", "checkpoint", "taxid", "arm", "evidence_contract", "count_1", "count_2", "union_count", spec$predictors))
  if (anyDuplicated(row_key(d))) stop("Duplicate sample-taxon features")
  if (anyNA(d[,c("schema", "unit", "arm", "evidence_contract"),drop=FALSE]) ||
      any(d$schema != "tdpcs-features-1") || any(d$unit != "sample_taxon") || any(d$arm != spec$arm) ||
      any(d$evidence_contract != spec$evidence_contract)) stop("Feature schema/unit/arm/evidence-contract mismatch")
  for (name in spec$predictors) {
    d[[name]] <- as.numeric(d[[name]])
    if (any(!is.finite(d[[name]]))) stop("Missing/nonfinite required feature: ", name)
  }
  for (name in c("count_1","count_2","union_count")) {
    d[[name]] <- as.numeric(d[[name]])
    if (any(!is.finite(d[[name]])) || any(d[[name]]<0 | d[[name]]!=floor(d[[name]]))) stop("Invalid supporting-read counts")
  }
  if (any(d$union_count<1 | d$union_count<pmax(d$count_1,d$count_2) | d$union_count>d$count_1+d$count_2)) stop("Invalid candidate union support")
  if ((spec$arm=="kraken" && any(d$count_2!=0)) || (spec$arm=="blast" && any(d$count_1!=0))) stop("Absent classifier cannot have support")
  d
}

prepare_training <- function(features, truth, design, spec) {
  spec <- validate_spec(spec); design <- validate_design(design,spec$validation_unit)
  d <- validate_features(features, spec)
  index <- match(sample_key(d), sample_key(design))
  if (anyNA(index)) stop("Feature sample absent from explicit design")
  for (key in c("group_id", "file_id", "is_control")) {
    supplied <- if (key %in% names(d)) d[[key]] else rep(NA, nrow(d))
    expected <- design[[key]][index]
    known <- !is.na(supplied) & nzchar(as.character(supplied))
    if (key == "is_control") {
      if (any(known) && any(as_bool(supplied[known]) != expected[known])) stop("Conflicting feature/control design")
    } else if (any(as.character(supplied[known]) != as.character(expected[known]))) stop("Conflicting feature/design identity")
    d[[key]] <- expected
  }
  require_columns(truth, c("library_id", "checkpoint", "taxid", "contained"))
  if (anyDuplicated(row_key(truth))) stop("Duplicate truth row")
  truth$contained <- as.numeric(truth$contained)
  if (anyNA(truth$contained) || !all(truth$contained %in% c(0,1))) stop("Binary explicit truth required")
  ti <- match(sample_key(truth), sample_key(design))
  if (anyNA(ti)) stop("Truth sample absent from design")
  if (any(design$is_control[ti] & truth$contained != 0)) stop("Benchmark controls must have negative truth")
  # S06 bounded nominal benchmark: completeness must bind the adjudicated scope.
  if (!is.null(spec$truth_contract)) {
    require_columns(truth,"truth_contract")
    if(anyNA(truth$truth_contract) || any(truth$truth_contract!=spec$truth_contract)) stop("Truth scope contract mismatch")
    expected_taxids<-as.character(unlist(spec$expected_taxids))
    if(!length(expected_taxids) || anyDuplicated(expected_taxids)) stop("Explicit expected truth taxa required")
    expected_keys<-as.vector(outer(sample_key(design),expected_taxids,paste,sep="\r"))
    if(!setequal(row_key(truth),expected_keys)) stop("Incomplete bounded truth panel")
    if(any(truth$contained!=as.integer(!design$is_control[ti]))) stop("Nominal spike-in truth/design mismatch")
    if(!is.null(spec$ignored_taxids) && any(d$taxid %in% as.character(unlist(spec$ignored_taxids)))) stop("Ignored taxon entered bounded analysis")
  }
  truth$group_id <- design$group_id[ti]
  labels <- truth$contained[match(row_key(d), row_key(truth))]
  labels[is.na(labels)] <- 0 # Allowed only by explicit truth_panel_complete confirmation.
  d$contained <- labels
  d$contained[d$is_control] <- 0
  list(data=d, truth=truth, design=design, spec=spec)
}

fit_preprocessor <- function(d, predictors) {
  mu <- vapply(d[,predictors,drop=FALSE], mean, numeric(1))
  sd <- vapply(d[,predictors,drop=FALSE], stats::sd, numeric(1))
  sd[!is.finite(sd) | sd==0] <- 1
  list(mu=mu, sd=sd)
}
apply_preprocessor <- function(d, prep) {
  for (name in names(prep$mu)) d[[name]] <- (d[[name]] - prep$mu[[name]]) / prep$sd[[name]]
  d
}

validate_fitted_model <- function(model, spec, warnings=character()) {
  expected <- c("(Intercept)", spec$predictors)
  singular <- FALSE; optimizer_code <- NA_integer_
  if (spec$model_type == "glmm") {
    if (!inherits(model,"glmerMod")) stop("Expected GLMM; no model-type fallback")
    if (!identical(lme4::getME(model,"cnms"),list(file_id="(Intercept)")))
      stop("GLMM requires exactly the declared file_id random intercept")
    x <- lme4::getME(model,"X")
    coefficients <- lme4::fixef(model,add.dropped=TRUE)
    if (length(attr(x,"col.dropped"))) stop("GLMM silently dropped declared fixed effects")
    optimizer_code <- unlist(model@optinfo$conv$opt)
    if (!length(optimizer_code) || any(!is.finite(optimizer_code)) || any(optimizer_code!=0))
      stop("GLMM optimizer did not return success")
    singular <- lme4::isSingular(model)
    messages <- model@optinfo$conv$lme4$messages
    serious <- messages[!grepl("boundary.*singular",messages)]
    if (length(serious) || (singular && !spec$allow_singular)) stop("GLMM convergence/singularity policy failed")
  } else {
    if (!inherits(model,"glm") || !isTRUE(model$converged)) stop("GLM did not converge")
    x <- stats::model.matrix(model); coefficients <- stats::coef(model)
  }
  if (!identical(colnames(x),expected) || !identical(names(coefficients),expected) || any(!is.finite(coefficients)))
    stop("Rank-deficient/incompatible declared fixed effects")
  if (any(grepl("did not converge|numerically 0 or 1",warnings))) stop("Model separation/convergence warning")
  list(type=class(model)[1],singular=singular,optimizer_code=optimizer_code,
       fixed_effect_columns=colnames(x),warnings=warnings)
}

fit_arm_model <- function(d, spec) {
  if (!nrow(d) || length(unique(d$contained)) != 2L) stop("Each training partition requires both labels")
  prep <- fit_preprocessor(d, spec$predictors)
  x <- apply_preprocessor(d, prep)
  formula <- stats::reformulate(spec$predictors, response="contained")
  fixed_matrix <- stats::model.matrix(formula,x)
  if (qr(fixed_matrix)$rank != ncol(fixed_matrix))
    stop("Rank-deficient declared predictors in training partition; freeze a revised formula explicitly")
  warnings <- character()
  model <- withCallingHandlers({
    if (spec$model_type == "glmm") {
      if (!requireNamespace("lme4", quietly=TRUE)) stop("Missing lme4; install only in a later authorized segment")
      if (length(unique(d$file_id)) < 2L) stop("GLMM requires multiple explicit file_id levels; no GLM fallback")
      formula <- as.formula(paste(paste(deparse(formula), collapse=" "), "+ (1 | file_id)"))
      lme4::glmer(formula, data=x, family=binomial(),
                  control=lme4::glmerControl(optimizer="bobyqa", optCtrl=list(maxfun=20000)))
    } else stats::glm(formula, data=x, family=binomial())
  }, warning=function(w) { warnings <<- c(warnings, conditionMessage(w)); invokeRestart("muffleWarning") })
  diagnostics <- validate_fitted_model(model,spec,warnings)
  list(model=model, preprocessor=prep, diagnostics=diagnostics,
       formula=paste(deparse(formula),collapse=""), predictors=spec$predictors,
       fit_audit=list(groups=sort(unique(as.character(d$group_id))),
                      files=sort(unique(as.character(d$file_id))),rows=nrow(d)))
}

predict_fitted <- function(fitted, d) {
  if (!nrow(d)) return(numeric())
  d <- apply_preprocessor(d, fitted$preprocessor)
  probability <- if (inherits(fitted$model, "glmerMod"))
    stats::predict(fitted$model, newdata=d, type="response", re.form=NA, allow.new.levels=TRUE) else
    stats::predict(fitted$model, newdata=d, type="response")
  if (length(probability)!=nrow(d) || any(!is.finite(probability)) || any(probability<0 | probability>1)) stop("Incomplete/invalid predictions")
  as.numeric(probability)
}

metrics_at_calls <- function(y, call) {
  tp <- sum(call & y==1); fp <- sum(call & y==0); tn <- sum(!call & y==0); fn <- sum(!call & y==1)
  list(tp=tp, fp=fp, tn=tn, fn=fn, calls=tp+fp, ppv=if(tp+fp) tp/(tp+fp) else NA_real_,
       recall=if(tp+fn) tp/(tp+fn) else NA_real_, specificity=if(tn+fp) tn/(tn+fp) else NA_real_)
}
select_operating_point <- function(probability, y, target, supported=rep(TRUE,length(y))) {
  if (length(probability)!=length(y) || length(y)!=length(supported) || anyNA(supported) ||
      any(!is.finite(probability)) || any(probability<0 | probability>1) || anyNA(y) || !all(y %in% c(0,1)) ||
      length(target)!=1L || !is.finite(target) || target<=0 || target>1) stop("Invalid threshold inputs")
  thresholds <- sort(unique(probability[supported]))
  curves <- lapply(thresholds, function(t) c(list(threshold=t), metrics_at_calls(y, supported & probability>=t)))
  feasible <- which(vapply(curves,function(x) x$calls>0 && is.finite(x$ppv) && x$ppv>=target,logical(1)))
  if (!length(feasible)) return(list(threshold=Inf,status="target_not_attained",target=target,curve=curves))
  recall <- vapply(curves[feasible],function(x) x$recall,numeric(1))
  best <- feasible[which.max(recall)] # Sorted scores: lowest threshold on equal recall.
  list(threshold=thresholds[best], status="selected", target=target, curve=curves)
}

predict_panel <- function(fitted, d, truth, design, spec, groups) {
  sub <- d[d$group_id %in% groups,,drop=FALSE]
  tr <- truth[truth$group_id %in% groups,,drop=FALSE]
  candidates <- sub[,c("library_id","checkpoint","taxid"),drop=FALSE]
  expected <- tr[,c("library_id","checkpoint","taxid"),drop=FALSE]
  panel <- unique(rbind(candidates, expected))
  panel <- panel[order(row_key(panel)),,drop=FALSE]
  idx <- match(row_key(panel),row_key(sub)); supported <- !is.na(idx)
  panel$predicted_prob <- numeric(nrow(panel))
  panel$predicted_prob[supported] <- predict_fitted(fitted,sub[idx[supported],,drop=FALSE])
  panel$supported <- supported
  di <- match(sample_key(panel),sample_key(design))
  panel$group_id <- design$group_id[di]; panel$file_id <- design$file_id[di]; panel$is_control <- design$is_control[di]
  panel$contained <- tr$contained[match(row_key(panel), row_key(tr))]
  panel$contained[is.na(panel$contained) | panel$is_control] <- 0
  for (key in c("count_1","count_2","union_count")) {
    panel[[key]] <- numeric(nrow(panel))
    if (key %in% names(sub)) panel[[key]][supported] <- as.numeric(sub[[key]][idx[supported]])
  }
  panel
}

decorate_predictions <- function(panel, operating, spec, fold) {
  n <- nrow(panel)
  panel$schema <- rep("tdpcs-predictions-1",n); panel$unit <- rep("sample_taxon",n)
  panel$arm <- rep(spec$arm,n); panel$model_id <- rep(spec$model_id,n); panel$fold <- rep(fold,n)
  panel$threshold <- rep(operating$threshold,n); panel$threshold_status <- rep(operating$status,n)
  panel$trusted <- as.integer(panel$supported & panel$predicted_prob >= operating$threshold)
  panel$status <- ifelse(panel$supported, "scored", "no_evidence")
  panel$evidence_contract <- rep(spec$evidence_contract,n)
  panel
}

evaluate_outer_fold <- function(prepared, holdout) {
  d <- prepared$data; design <- prepared$design; truth <- prepared$truth; spec <- prepared$spec
  groups <- sort(unique(design$group_id))
  if (length(holdout)!=1L || !holdout %in% groups) stop("Unknown outer group")
  training <- setdiff(groups,holdout)
  inner_artifacts <- list()
  inner <- lapply(training,function(inner_holdout) {
    fit <- fit_arm_model(d[d$group_id %in% setdiff(training,inner_holdout),,drop=FALSE],spec)
    inner_artifacts[[inner_holdout]] <<- list(fit_audit=fit$fit_audit,
        preprocessor=fit$preprocessor,diagnostics=fit$diagnostics)
    predict_panel(fit,d,truth,design,spec,inner_holdout)
  })
  inner <- do.call(rbind,inner)
  operating <- select_operating_point(inner$predicted_prob,inner$contained,spec$ppv_target,inner$supported)
  fit <- fit_arm_model(d[d$group_id %in% training,,drop=FALSE],spec)
  panel <- decorate_predictions(predict_panel(fit,d,truth,design,spec,holdout),operating,spec,holdout)
  list(predictions=panel, fitted=fit, operating=operating, inner_predictions=inner,
       inner_artifacts=inner_artifacts,
       training_support=single_classifier_support(d[d$group_id %in% training,,drop=FALSE]),
       heldout_support=single_classifier_support(panel),
       split=list(outer_test=holdout,outer_train=training,inner_test=training,
                  inner_train=lapply(training,function(x)setdiff(training,x))))
}

single_classifier_support <- function(d) {
  state <- ifelse(d$count_1>0 & d$count_2==0,"kraken_only",ifelse(d$count_2>0 & d$count_1==0,"blast_only",ifelse(d$count_1>0 & d$count_2>0,"both","neither")))
  out <- lapply(c("kraken_only","blast_only","both","neither"),function(s) {
    i <- which(state==s); positives <- i[d$contained[i]==1]
    list(examples=length(i),true_positive_examples=length(positives),
         trusted_true_positives=if("trusted" %in% names(d))sum(d$trusted[positives]==1) else NA_integer_,
         mean_true_probability=if("predicted_prob" %in% names(d) && length(positives))mean(d$predicted_prob[positives]) else NA_real_)
  })
  names(out) <- c("kraken_only","blast_only","both","neither");out
}

calibration_metrics <- function(panel) {
  d <- panel[panel$supported,,drop=FALSE]
  bins <- cut(d$predicted_prob, seq(0,1,length.out=11),include.lowest=TRUE)
  reliability <- lapply(split(seq_len(nrow(d)),bins),function(i) list(n=length(i),
      mean_score=if(length(i))mean(d$predicted_prob[i]) else NA_real_,
      observed_fraction=if(length(i))mean(d$contained[i]) else NA_real_))
  list(model_brier=if(nrow(d))mean((d$predicted_prob-d$contained)^2) else NA_real_,
       panel_brier=if(nrow(panel))mean((panel$predicted_prob-panel$contained)^2) else NA_real_,
       reliability=reliability, calibration="none_uncalibrated")
}

train_nested <- function(features,truth,design,spec) {
  prepared <- prepare_training(features,truth,design,spec)
  spec <- prepared$spec; set.seed(spec$seed)
  groups <- sort(unique(prepared$design$group_id))
  folds <- lapply(groups,function(group)evaluate_outer_fold(prepared,group)); names(folds) <- groups
  predictions <- do.call(rbind,lapply(folds,`[[`,"predictions")); rownames(predictions) <- NULL
  if (anyDuplicated(row_key(predictions))) stop("Incomplete/duplicate outer predictions")
  if (!setequal(row_key(predictions),unique(c(row_key(prepared$data),row_key(prepared$truth))))) stop("Missing outer panel predictions")
  # This is a deployment operating point, not the reported held-out operating point.
  operating <- select_operating_point(predictions$predicted_prob,predictions$contained,spec$ppv_target,predictions$supported)
  final <- fit_arm_model(prepared$data,spec)
  package <- list(schema="tdpcs-model-1",unit="sample_taxon",release_version="4.1",fit_role="all_data_deployment",spec=spec,fitted=final,operating=operating,
      runtime_lock=model_runtime(),
      design=prepared$design, folds=lapply(folds,`[[`,"split"),
      outer_artifacts=lapply(folds,function(x)list(preprocessor=x$fitted$preprocessor,
          fit_audit=x$fitted$fit_audit,inner_artifacts=x$inner_artifacts,
          diagnostics=x$fitted$diagnostics,operating=x$operating,inner_predictions=x$inner_predictions)),
      final_threshold_source="development LOGO scores after nested evaluation; no performance claimed at final threshold",
      R_version=R.version.string,lme4_version=if(requireNamespace("lme4",quietly=TRUE))as.character(utils::packageVersion("lme4")) else NA_character_)
  list(package=package,predictions=predictions,folds=folds,
       metrics=c(metrics_at_calls(predictions$contained,predictions$trusted==1L),calibration_metrics(predictions),
         list(single_classifier_support=lapply(folds,function(x)list(training=x$training_support,heldout=x$heldout_support)))))
}

predict_package <- function(package,features) {
  if (!is.list(package) || !identical(package$schema,"tdpcs-model-1") || !identical(package$unit,"sample_taxon"))
    stop("Legacy/read-level/standalone model rejected")
  assert_model_runtime(package$runtime_lock)
  spec <- validate_spec(package$spec)
  if (!is.list(package$fitted) || !identical(package$fitted$predictors,spec$predictors) ||
      (spec$model_type=="glmm" && !inherits(package$fitted$model,"glmerMod")) ||
      (spec$model_type=="glm" && !inherits(package$fitted$model,"glm"))) stop("Incompatible fitted model package")
  validate_fitted_model(package$fitted$model,spec,package$fitted$diagnostics$warnings)
  prep <- package$fitted$preprocessor
  if (!identical(names(prep$mu),spec$predictors) || !identical(names(prep$sd),spec$predictors) ||
      any(!is.finite(prep$mu)) || any(!is.finite(prep$sd)) || any(prep$sd<=0)) stop("Invalid training scaler")
  op <- package$operating
  if (!is.list(op) || length(op$threshold)!=1L || is.na(op$threshold) || !identical(op$target,spec$ppv_target) ||
      !op$status %in% c("selected","target_not_attained")) stop("Invalid locked operating point")
  if ((op$status=="selected" && (!is.finite(op$threshold) || op$threshold<0 || op$threshold>1)) ||
      (op$status=="target_not_attained" && !identical(op$threshold,Inf))) stop("Invalid threshold/status combination")
  d <- validate_features(features,spec)
  # Fixed-effects prediction does not infer a historical grouping identity.
  if (!"file_id" %in% names(d)) d$file_id <- rep("unseen",nrow(d))
  d$file_id[is.na(d$file_id)] <- "unseen"
  d$predicted_prob <- predict_fitted(package$fitted,d)
  d$supported <- rep(TRUE,nrow(d))
  decorate_predictions(d,package$operating,spec,"inference")
}
