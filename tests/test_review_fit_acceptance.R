# S02R-C02: reject silently reduced fixed effects and failed optimizer artifacts.
local({
  source('R/lib/model_validation.R')
  if (!requireNamespace('lme4',quietly=TRUE)) stop('S02R GLMM regression requires existing lme4; do not install')
  checks <- 0L; failures <- character()
  check <- function(value, label) {
    checks <<- checks+1L
    cat(if(isTRUE(value)) 'PASS: ' else 'FAIL: ',label,'\n',sep='')
    if (!isTRUE(value)) failures <<- c(failures,label)
  }
  rejected <- function(expr) tryCatch({force(expr);FALSE},error=function(e) {cat('Expected error: ',conditionMessage(e),'\n',sep='');TRUE})
  set.seed(402)
  n <- 480L
  d <- data.frame(file_id=rep(paste0('fixture_',1:20),each=24),
    log1p_kraken_per_million=rnorm(n),log1p_blast_per_million=rnorm(n),concordant_fraction=runif(n))
  d$contained <- rbinom(n,1,plogis(rep(rep(c(-2,-1,1,2),5),each=24)+.4*d$log1p_kraken_per_million))
  spec <- list(schema='tdpcs-model-spec-1',unit='sample_taxon',arm='tdpcs',
    predictors=feature_whitelist$tdpcs,model_type='glmm',random_effect='file_id',ppv_target=.85,seed=402L,
    model_id='synthetic_review_only',design_confirmed=TRUE,design_note='SYNTHETIC known file/group units',
    truth_panel_complete=TRUE,evidence_contract='synthetic-review',allow_singular=FALSE,calibration='none')
  good <- fit_arm_model(d,spec)
  check(inherits(good$model,'glmerMod'),'bounded full-rank GLMM still fits')
  collinear <- d; collinear$log1p_blast_per_million <- collinear$log1p_kraken_per_million
  check(rejected(fit_arm_model(collinear,spec)),'collinear declared GLMM predictors rejected instead of dropped')
  constant <- d;constant$concordant_fraction <- 0
  check(rejected(fit_arm_model(constant,spec)),'constant declared GLMM predictor rejected instead of dropped')
  f <- d[1:3,,drop=FALSE]
  f$schema <- 'tdpcs-features-1'; f$unit <- 'sample_taxon';f$library_id <- 'synthetic';f$checkpoint <- 'fixture'
  f$taxid <- c('20','30','40');f$arm <- 'tdpcs';f$evidence_contract <- spec$evidence_contract
  f$count_1 <- 2;f$count_2 <- 1;f$union_count <- 2
  package <- list(schema='tdpcs-model-1',unit='sample_taxon',spec=spec,fitted=good,
                  runtime_lock=model_runtime(),
                  operating=list(threshold=.5,status='selected',target=.85))
  check(all(is.finite(predict_package(package,f)$predicted_prob)),'valid GLMM package still predicts')
  bad <- package;bad$fitted$model@optinfo$conv$opt <- 1L
  check(rejected(predict_package(bad,f)),'nonzero GLMM optimizer return code rejected at artifact boundary')
  bad <- package;bad$fitted$model@optinfo$conv$lme4$messages <- 'synthetic nonconvergence'
  check(rejected(predict_package(bad,f)),'stored GLMM convergence message rejected at artifact boundary')
  # Artifact-level predictor and scaler identity must also match the spec.
  bad <- package
  bad$fitted$predictors <- rev(spec$predictors)
  check(rejected(predict_package(bad,f)),'predictor order mismatch rejected')
  bad <- package;bad$fitted$preprocessor$sd[1] <- 0
  check(rejected(predict_package(bad,f)),'invalid training scaler rejected')
  # Recreate an artifact accepted by the Segment 2 fitter without using that fitter.
  reduced <- suppressMessages(lme4::glmer(contained ~ log1p_kraken_per_million +
      log1p_blast_per_million + concordant_fraction + (1|file_id),data=collinear,
      family=binomial(),control=lme4::glmerControl(optimizer='bobyqa')))
  check(length(attr(lme4::getME(reduced,'X'),'col.dropped'))==1L,'fixture really contains a dropped GLMM coefficient')
  bad <- package;bad$fitted$model <- reduced
  check(rejected(predict_package(bad,f)),'old silently reduced GLMM artifact rejected')
  if(length(failures)) stop('S02R fit-acceptance failures: ',paste(failures,collapse='; '))
  cat('PASS:',checks,'S02R GLMM fit-acceptance assertions\n')
})
