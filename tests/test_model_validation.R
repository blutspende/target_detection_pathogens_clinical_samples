#!/usr/bin/env Rscript
source("R/lib/model_validation.R")
checks <- 0L
check <- function(value) { stopifnot(isTRUE(value)); checks <<- checks+1L }
error <- function(code) {
  raised <- tryCatch({force(code); FALSE}, error=function(e) TRUE)
  check(raised)
}
spec <- list(schema="tdpcs-model-spec-1",unit="sample_taxon",arm="tdpcs",
    predictors=c("log1p_kraken_per_million","log1p_blast_per_million","concordant_fraction"),
    model_type="glm",random_effect="file_id",ppv_target=.85,seed=93L,model_id="synthetic_only",
    design_confirmed=TRUE,design_note="SYNTHETIC generated independent groups and explicit sample IDs",
    truth_panel_complete=TRUE,evidence_contract="synthetic-contract",allow_singular=FALSE,calibration="none")
set.seed(93)
design <- expand.grid(library=1:2,group=1:4,stringsAsFactors=FALSE)
design$library_id <- paste0("synthetic_g",design$group,"_s",design$library)
design$checkpoint <- "fixture"
design$group_id <- paste0("g",design$group)
design$file_id <- paste0("file_",seq_len(nrow(design)))
design$is_control <- FALSE
design <- design[,c("library_id","checkpoint","group_id","file_id","is_control")]
d <- design[rep(seq_len(nrow(design)),each=24),,drop=FALSE]
d$taxid <- rep(as.character(101:124),nrow(design))
d$schema <- "tdpcs-features-1"; d$unit <- "sample_taxon"; d$arm <- "tdpcs"; d$evidence_contract <- "synthetic-contract"
d$log1p_kraken_per_million <- rnorm(nrow(d))
d$log1p_blast_per_million <- rnorm(nrow(d))
d$concordant_fraction <- runif(nrow(d))
d$count_1 <- 2;d$count_2 <- 1;d$union_count <- 2
truth <- d[,c("library_id","checkpoint","taxid")]
truth$contained <- rbinom(nrow(d),1,plogis(.3*d$log1p_kraken_per_million+.2*d$log1p_blast_per_million))
zero <- design[,c("library_id","checkpoint")];zero$taxid <- "999";zero$contained <- 1
truth <- rbind(truth,zero)

# Hand calculations, including exact target, ties and undefined denominators.
op <- select_operating_point(c(.9,.8,.7),c(1,1,0),.85)
check(op$threshold == .8)
exact <- select_operating_point(seq(1,.05,length.out=20),c(rep(1,17),rep(0,3)),.85)
check(abs(exact$threshold-.05)<1e-12)
check(select_operating_point(c(.9,.8),c(0,1),1)$status=="target_not_attained")
check(is.infinite(select_operating_point(c(.9,.8),c(0,0),.85)$threshold))
check(is.na(metrics_at_calls(c(0,0),c(FALSE,FALSE))$ppv))
check(is.na(metrics_at_calls(c(0,0),c(FALSE,FALSE))$recall))
check(select_operating_point(c(0,0),c(1,1),.85,c(FALSE,FALSE))$status=="target_not_attained")
error(select_operating_point(c(NA,.1),c(1,0),.85))

prepared <- prepare_training(d,truth,design,spec)
outer <- evaluate_outer_fold(prepared,"g1")
check(!"g1" %in% outer$split$outer_train)
check(all(vapply(seq_along(outer$split$inner_train),function(i)
    !outer$split$inner_test[i] %in% outer$split$inner_train[[i]],logical(1))))
check(all(vapply(outer$split$inner_train,function(x)!"g1" %in% x,logical(1))))
check(sum(!outer$predictions$supported)==2L)
check(all(outer$predictions$trusted[!outer$predictions$supported]==0L))

# Perturb outer held-out values/labels: fitting and threshold selection cannot change.
changed <- prepared
changed$data$log1p_kraken_per_million[changed$data$group_id=="g1"] <- 1000
changed$truth$contained[changed$truth$group_id=="g1"] <- 1-changed$truth$contained[changed$truth$group_id=="g1"]
changed$data$contained[changed$data$group_id=="g1"] <- 1-changed$data$contained[changed$data$group_id=="g1"]
other <- evaluate_outer_fold(changed,"g1")
check(identical(outer$fitted$preprocessor,other$fitted$preprocessor))
check(identical(stats::coef(outer$fitted$model),stats::coef(other$fitted$model)))
check(identical(outer$operating,other$operating))

trained <- train_nested(d,truth,design,spec)
check(nrow(trained$predictions)==nrow(d)+nrow(design))
check(!anyDuplicated(row_key(trained$predictions)))
check(is.finite(trained$metrics$model_brier))
check(trained$metrics$calibration=="none_uncalibrated")
again <- train_nested(d,truth,design,spec)
check(identical(trained$predictions,again$predictions))
temp <- tempfile(tmpdir="tests/.tmp",fileext=".rds")
saveRDS(trained$package,temp);reloaded <- readRDS(temp);unlink(temp)
check(length(reloaded$outer_artifacts)==4L && identical(reloaded$outer_artifacts$g1$preprocessor,outer$fitted$preprocessor))
prediction <- predict_package(trained$package,d)
check(max(abs(prediction$predicted_prob-predict_package(reloaded,d)$predicted_prob))<1e-8)
check(identical(prediction$trusted,predict_package(reloaded,d)$trusted))
check(all(c("predicted_prob","threshold","trusted","status","model_id","arm") %in% names(prediction)))
check(nrow(predict_package(reloaded,d[FALSE,,drop=FALSE]))==0L)
bad_package <- reloaded;bad_package$operating$threshold <- NA_real_;error(predict_package(bad_package,d))
error(predict_package(stats::glm(contained~1,data=prepared$data,family=binomial()),d))
bad <- d;bad$evidence_contract <- "another-database"; error(predict_package(reloaded,bad))
bad <- d;bad$log1p_kraken_per_million[1] <- NA;error(predict_package(reloaded,bad))
bad <- spec;bad$predictors <- "group_id";error(validate_spec(bad))
bad <- spec;bad$design_confirmed <- FALSE;error(validate_spec(bad))
bad <- design;bad$group_id[2] <- "g2";error(prepare_training(d,truth,bad,spec))
bad <- design;bad$group_id[1] <- NA;error(validate_design(bad))
bad <- design;bad$is_control[1] <- TRUE;error(prepare_training(d,truth,bad,spec))
repeated <- rbind(design,transform(design,checkpoint="later"))
check(nrow(validate_design(repeated))==16L)
repeated$group_id[nrow(repeated)] <- "g1";error(validate_design(repeated))
check(trained$metrics$single_classifier_support$g1$training$kraken_only$true_positive_examples==0L)
single <- prepared$data[1:3,,drop=FALSE]
single$count_1 <- c(2,0,1);single$count_2 <- c(0,2,1);single$contained <- c(1,1,0)
counts <- single_classifier_support(single)
check(counts$kraken_only$true_positive_examples==1L && counts$blast_only$true_positive_examples==1L)

# One actual bounded GLMM, separate from the cheaper GLM nested-mechanics fixtures.
if (!requireNamespace("lme4",quietly=TRUE)) {
  cat("SKIP GLMM fit: lme4 missing\n")
} else {
  set.seed(402)
  mixed <- prepared$data[rep(seq_len(24),20),,drop=FALSE]
  mixed$file_id <- rep(paste0("explicit_sample_",1:20),each=24)
  mixed$log1p_kraken_per_million <- rnorm(nrow(mixed))
  mixed$log1p_blast_per_million <- rnorm(nrow(mixed))
  mixed$concordant_fraction <- runif(nrow(mixed))
  intercept <- rep(rep(c(-2,-1,1,2),5),each=24)
  mixed$contained <- rbinom(nrow(mixed),1,plogis(intercept+.4*mixed$log1p_kraken_per_million))
  mspec <- spec;mspec$model_type <- "glmm"
  fitted <- fit_arm_model(mixed,mspec)
  check(inherits(fitted$model,"glmerMod"))
  check(grepl("file_id",fitted$formula) && !grepl("flag",fitted$formula))
  unseen <- mixed[1:3,,drop=FALSE];unseen$file_id <- "new_sample"
  actual <- predict_fitted(fitted,unseen)
  expected <- stats::predict(fitted$model,newdata=apply_preprocessor(unseen,fitted$preprocessor),type="response",re.form=NA,allow.new.levels=TRUE)
  check(max(abs(actual-expected))<1e-8)
  single <- mixed;single$file_id <- "one";error(fit_arm_model(single,mspec))
}

# Exercise actual batch CLIs on synthetic CSVs, including explicit failure statuses.
if (!requireNamespace("jsonlite",quietly=TRUE)) {
  cat("SKIP model CLI round-trip: jsonlite missing\n")
} else {
  scratch <- tempfile(tmpdir="tests/.tmp");dir.create(scratch)
  paths <- file.path(scratch,c("features.csv","truth.csv","design.csv","spec.json","model.rds","outer.csv","metrics.json"))
  write.csv(d,paths[1],row.names=FALSE);write.csv(truth,paths[2],row.names=FALSE);write.csv(design,paths[3],row.names=FALSE)
  jsonlite::write_json(spec,paths[4],auto_unbox=TRUE)
  cli <- function(script,args,expected=0L) {
    argv <- c("--vanilla",paste0("R/",script),args)
    cat("NESTED command:",shQuote(Sys.which("Rscript")),paste(shQuote(argv),collapse=" "),"\n")
    output <- suppressWarnings(system2(Sys.which("Rscript"),shQuote(argv),stdout=TRUE,stderr=TRUE))
    status <- attr(output,"status");if(is.null(status))status <- 0L
    cat(paste(output,collapse="\n"),"\nNESTED EXIT:",status,"\n")
    check(status==expected)
  }
  cli("train_glmm.R",paths)
  check(all(file.exists(paths[5:7])))
  cli("run_glmm.R",c(paths[1],paths[5],file.path(scratch,"inference.csv")))
  inference <- read_revision_csv(file.path(scratch,"inference.csv"))
  check(nrow(inference)==nrow(d))
  check(all(is.finite(as.numeric(inference$predicted_prob))))
  saveRDS(list(schema="legacy_read_model"),file.path(scratch,"legacy.rds"))
  cli("run_glmm.R",c(paths[1],file.path(scratch,"legacy.rds"),file.path(scratch,"failed.csv")),1L)
  check(!file.exists(file.path(scratch,"failed.csv")))
  cli("train_glmm.R",paths,1L) # Refuse to overwrite existing model/evaluation artifacts.
  unlink(scratch,recursive=TRUE)
}
cat("PASS:",checks,"model/threshold/grouping/artifact assertions; synthetic data only\n")
source("tests/test_review_fit_acceptance.R")
