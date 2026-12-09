local({
  source(Sys.getenv('TDPCS_VALIDATION_SOURCE',unset='R/lib/model_validation.R'))
  checks <- 0L
  check <- function(x) {stopifnot(isTRUE(x));checks <<- checks+1L}
  rejects <- function(expr,pattern) {e<-tryCatch({force(expr);NULL},error=identity);check(inherits(e,'error') && grepl(pattern,conditionMessage(e)))}
  set.seed(280511L)
  donors <- c('tdv1','tdv3','tdv4','tdv5','tdv6','tdv7','tdv8','tdv9')
  flows <- c('f1','f2','f3','f3','f4','f4','f5','f6')
  design <- expand.grid(level=1:6,donor=seq_along(donors),stringsAsFactors=FALSE)
  design$donor_id<-donors[design$donor];design$flowcell_id<-flows[design$donor]
  design$group_id<-design$flowcell_id
  design$file_id<-design$library_id<-paste0('SIMULATED_',design$donor_id,'_',design$level)
  design$checkpoint<-'synthetic';design$is_control<-design$level==6
  design<-design[,c('library_id','checkpoint','group_id','file_id','is_control','donor_id','flowcell_id')]
  d<-design[rep(seq_len(nrow(design)),each=24),,drop=FALSE]
  d$taxid<-rep(as.character(101:124),nrow(design));d$schema<-'tdpcs-features-1';d$unit<-'sample_taxon'
  d$arm<-'tdpcs';d$evidence_contract<-'SYNTHETIC_KNOWN_EFFECT_S05'
  d$count_1<-rpois(nrow(d),exp(runif(nrow(d),1,6)))+1
  d$count_2<-rpois(nrow(d),exp(runif(nrow(d),1,6)))+1;d$union_count<-pmax(d$count_1,d$count_2)
  d$log1p_kraken_per_million<-log1p(d$count_1) # denominator=1e6 synthetic reads
  d$log1p_blast_per_million<-log1p(d$count_2)
  sample_effect<-setNames(rnorm(nrow(design),0,1.3),design$file_id)
  batch_effect<-setNames(rnorm(6,0,.3),paste0('f',1:6))
  true_beta<-.8
  truth<-d[,c('library_id','checkpoint','taxid')]
  truth$contained<-rbinom(nrow(d),1,plogis(-.3+true_beta*(d$log1p_kraken_per_million-3.5)+sample_effect[d$file_id]+batch_effect[d$group_id]))
  truth$contained[d$is_control]<-0
  spec<-list(schema='tdpcs-model-spec-1',unit='sample_taxon',arm='tdpcs',predictors='log1p_kraken_per_million',
    model_type='glmm',random_effect='file_id',validation_unit='flowcell_blocked_donor',ppv_target=.85,
    seed=280511L,model_id='SYNTHETIC_ONLY_NOT_BIOLOGICAL',design_confirmed=TRUE,
    design_note='Eight generated donors in six blocked flowcells; known positive coefficient and random sample/batch effects',
    truth_panel_complete=TRUE,evidence_contract='SYNTHETIC_KNOWN_EFFECT_S05',allow_singular=FALSE,calibration='none')
  fit_calls<-list();original_fit<-fit_arm_model
  fit_arm_model<-function(data,spec) {
    result<-original_fit(data,spec)
    fit_calls[[length(fit_calls)+1L]]<<-list(groups=sort(unique(data$group_id)),files=unique(data$file_id),
      mean=mean(data$log1p_kraken_per_million),actual_mean=result$preprocessor$mu[[1]],
      sd=sd(data$log1p_kraken_per_million),actual_sd=result$preprocessor$sd[[1]])
    result
  }
  assign("fit_arm_model",fit_arm_model,envir=environment(original_fit))
  result<-train_nested(d,truth,design,spec)
  check(length(result$folds)==6L);check(length(fit_calls)==37L)
  check(all(vapply(fit_calls,function(x)identical(x$mean,x$actual_mean),logical(1))))
  # Compare every ACTUAL fit, not the self-reported split metadata.
  audit <- function(record, groups, label) {
    if(!identical(record$groups,sort(groups))) stop(paste0(label,'_FIT_GROUPS_MISMATCH'))
    wanted <- d[d$group_id %in% groups,,drop=FALSE]
    check(setequal(record$files,wanted$file_id))
    check(identical(record$actual_mean,mean(wanted$log1p_kraken_per_million)))
    check(identical(record$actual_sd,sd(wanted$log1p_kraken_per_million)))
  }
  pos<-0L;all_groups<-sort(unique(design$group_id))
  for(outer in all_groups) {
    training<-setdiff(all_groups,outer)
    for(inner in training) {
      pos<-pos+1L;audit(fit_calls[[pos]],setdiff(training,inner),'INNER')
    }
    pos<-pos+1L;audit(fit_calls[[pos]],training,'OUTER')
  }
  audit(fit_calls[[37]],all_groups,'DEPLOYMENT')
  beta<-unname(lme4::fixef(result$package$fitted$model)[2])
  check(is.finite(beta) && beta>.2 && beta<3) # broad signed-effect oracle, not power estimate
  for(g in names(result$folds)) {
    fold<-result$folds[[g]]
    stored<-result$package$outer_artifacts[[g]]
    check(setequal(stored$fit_audit$groups,setdiff(all_groups,g)))
    check(identical(stored$inner_predictions,fold$inner_predictions))
    for(inner_group in setdiff(all_groups,g)) {
      saved<-stored$inner_artifacts[[inner_group]]
      wanted<-d[d$group_id %in% setdiff(all_groups,c(g,inner_group)),,drop=FALSE]
      check(setequal(saved$fit_audit$groups,unique(wanted$group_id)))
      check(setequal(saved$fit_audit$files,unique(wanted$file_id)))
      check(saved$fit_audit$rows==nrow(wanted))
      check(identical(saved$preprocessor$mu[[1]],mean(wanted$log1p_kraken_per_million)))
    }
    train_donors<-unique(design$donor_id[design$group_id %in% fold$split$outer_train])
    test_donors<-unique(design$donor_id[design$group_id==g])
    check(!length(intersect(train_donors,test_donors)))
    check(!g %in% fold$inner_predictions$group_id)
    check(setequal(unique(fold$inner_predictions$group_id),fold$split$outer_train))
    expected<-select_operating_point(fold$inner_predictions$predicted_prob,fold$inner_predictions$contained,.85,fold$inner_predictions$supported)
    check(identical(expected,fold$operating))
    # Independent inverse-logit equation checks actual GLMM fixed-effect prediction.
    held<-d[d$group_id==g,,drop=FALSE];mu<-fold$fitted$preprocessor$mu[[1]];sd<-fold$fitted$preprocessor$sd[[1]]
    coef<-lme4::fixef(fold$fitted$model)
    direct<-plogis(coef[1]+coef[2]*(held$log1p_kraken_per_million-mu)/sd)
    actual<-predict_fitted(fold$fitted,held)
    check(max(abs(direct-actual))<1e-12)
  }
  # Outer data and truth may not change ANY training scaler/coefficient/inner threshold.
  prepared<-prepare_training(d,truth,design,spec);before<-result$folds$f3
  changed<-prepared;i<-changed$data$group_id=='f3'
  changed$data$log1p_kraken_per_million[i]<-10000
  changed$data$contained[i]<-1-changed$data$contained[i]
  changed$truth$contained[changed$truth$group_id=='f3']<-1-changed$truth$contained[changed$truth$group_id=='f3']
  after<-evaluate_outer_fold(changed,'f3')
  check(identical(before$fitted$preprocessor,after$fitted$preprocessor))
  check(identical(lme4::fixef(before$fitted$model),lme4::fixef(after$fitted$model)))
  check(identical(before$operating,after$operating))
  # Direct audit of every actual fit in one outer fold: five inner fits + outer refit.
  last<-tail(fit_calls,6)
  check(all(vapply(last,function(x)!'f3' %in% x$groups,logical(1))))
  check(identical(vapply(last,length,integer(1)),rep(6L,6))) # six fields in each audit record
  bad<-design;bad$group_id[bad$donor_id=='tdv5']<-'split_batch'
  rejects(validate_design(bad,'flowcell_blocked_donor'),'Shared flowcell')
  bad<-design;bad$group_id[1]<-'split_donor'
  rejects(validate_design(bad),'Donor|Random-effect')
  rejects(validate_design(design[design$donor_id=='tdv3',,drop=FALSE],'flowcell_blocked_donor'),'at least four')
  check(2/(2^6)==.03125) # smallest two-sided exact sign/permutation p for six blocks
  assign("fit_arm_model",original_fit,envir=environment(original_fit))
  output<-list(scope='SIMULATION_ONLY; no real model or biological performance',seed=280511L,
    donors=8,flowcell_blocks=6,libraries=48,rows=nrow(d),fits_in_nested_run=37,
    generating_beta=true_beta,fitted_standardized_beta=beta,assertions=checks,
    one_donor='Rejected before fitting: fewer than four groups',
    inference='Known-effect smoke/leakage checks do not establish power, calibration or PPV on eight real donors')
  jsonlite::write_json(output,Sys.getenv('TDPCS_SIMULATION_REPORT',unset=file.path(tempdir(),'tdpcs_simulation.json')),auto_unbox=TRUE,pretty=TRUE)
  cat('PASS:',checks,'S06 known-effect GLMM and actual inner-fit audit, grouped split/scaler/threshold leakage and one-donor rejection assertions\n')
})
