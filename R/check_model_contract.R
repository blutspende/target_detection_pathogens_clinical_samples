#!/usr/bin/env Rscript
# Preflight before FASTQ processing; full fitted-package validation remains in inference.
args <- commandArgs(TRUE)
if (length(args)!=2L) stop('Usage: check_model_contract.R model.rds expected_contract_id')
script <- sub('^--file=', '', grep('^--file=',commandArgs(FALSE),value=TRUE))
source(file.path(dirname(normalizePath(script)),'lib','model_validation.R'))
package <- readRDS(args[1])
if (!is.list(package) || !identical(package$schema,'tdpcs-model-1') || !identical(package$unit,'sample_taxon'))
  stop('Legacy/read-level/standalone model rejected at contract preflight')
spec <- validate_spec(package$spec)
assert_model_runtime(package$runtime_lock)
if (!identical(spec$evidence_contract,args[2])) stop('Model/evidence compatibility contract mismatch before input processing')
cat('PASS model/evidence contract preflight\n')
