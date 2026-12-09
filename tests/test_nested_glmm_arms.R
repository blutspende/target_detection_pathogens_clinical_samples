local({
 source('R/lib/model_validation.R')
 checks <- 0L
 check <- function(x) {stopifnot(isTRUE(x));checks <<- checks+1L}
 if(!requireNamespace('lme4',quietly=TRUE))stop('Missing lme4; nested GLMM test skipped/blocked, do not install')
 set.seed(402)
 design <- expand.grid(file=1:4,group=1:4,stringsAsFactors=FALSE)
 design$library_id <- paste0('synthetic_g',design$group,'_file',design$file)
 design$file_id <- design$library_id;design$group_id <- paste0('g',design$group);design$checkpoint <- 'fixture';design$is_control <- FALSE
 design <- design[,c('library_id','checkpoint','file_id','group_id','is_control')]
 d <- design[rep(seq_len(nrow(design)),each=24),,drop=FALSE]
 d$taxid <- rep(as.character(101:124),nrow(design));d$schema <- 'tdpcs-features-1';d$unit <- 'sample_taxon';d$arm <- 'tdpcs';d$evidence_contract <- 'synthetic-nested-glmm'
 d$log1p_kraken_per_million <- runif(nrow(d),1,10);d$log1p_blast_per_million <- runif(nrow(d),1,10);d$concordant_fraction <- runif(nrow(d))
 d$count_1 <- 2;d$count_2 <- 1;d$union_count <- 2
 truth <- d[,c('library_id','checkpoint','taxid')]
 truth$contained <- rbinom(nrow(d),1,plogis(rep(rep(c(-2,-1,1,2),4),each=24)+.1*(d$log1p_kraken_per_million-5)))
 spec <- list(schema='tdpcs-model-spec-1',unit='sample_taxon',arm='tdpcs',predictors=feature_whitelist$tdpcs,
 model_type='glmm',random_effect='file_id',ppv_target=.85,seed=402L,model_id='SYNTHETIC_NESTED_ONLY',design_confirmed=TRUE,
 design_note='Generated four independent groups; four sample intercepts in each group',truth_panel_complete=TRUE,
 evidence_contract='synthetic-nested-glmm',allow_singular=FALSE,calibration='none')
 result <- train_nested(d,truth,design,spec)
 check(nrow(result$predictions)==nrow(d));check(inherits(result$package$fitted$model,'glmerMod'))
 for(fold in result$folds) {
  check(inherits(fold$fitted$model,'glmerMod'));check(!fold$split$outer_test %in% fold$split$outer_train)
  check(all(vapply(seq_along(fold$split$inner_train),function(i) !fold$split$inner_test[i] %in% fold$split$inner_train[[i]],logical(1))))
  check(all(is.finite(fold$predictions$predicted_prob)))
  check(fold$operating$status %in% c('selected','target_not_attained'))
 }
 prepared <- prepare_training(d,truth,design,spec);before <- result$folds$g1
 changed <- prepared;changed$data$log1p_kraken_per_million[changed$data$group_id=='g1'] <- 1000
 changed$data$contained[changed$data$group_id=='g1'] <- 1-changed$data$contained[changed$data$group_id=='g1']
 changed$truth$contained[changed$truth$group_id=='g1'] <- 1-changed$truth$contained[changed$truth$group_id=='g1']
 after <- evaluate_outer_fold(changed,'g1')
 check(identical(before$fitted$preprocessor,after$fitted$preprocessor))
 check(identical(lme4::fixef(before$fitted$model),lme4::fixef(after$fitted$model)))
 check(identical(before$operating,after$operating))
 for(arm in c('kraken','blast')) {
  x <- d;x$arm <- arm;x[[if(arm=='kraken')'count_2' else 'count_1']] <- 0
  x$union_count <- x[[if(arm=='kraken')'count_1' else 'count_2']]
  for(kind in c('glm','glmm')) {
   ss <- spec;ss$arm <- arm;ss$predictors <- feature_whitelist[[arm]];ss$model_type <- kind
   single <- train_nested(x,truth,design,ss)
   check(nrow(single$predictions)==nrow(x));check(identical(single$package$fitted$predictors,ss$predictors))
   check(all(single$predictions$arm==arm));check(all(is.finite(predict_package(single$package,x)$predicted_prob)))
   if(kind=='glmm')check(inherits(single$package$fitted$model,'glmerMod'))
  }
 }
 cat('PASS:',checks,'bounded nested GLMM / arm-training assertions; generated synthetic data only\n')
})
