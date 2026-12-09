# Synthetic wiring fixture, not a historical model or biological performance fit.
args <- commandArgs(TRUE)
if(!length(args) %in% c(3L,4L))stop('Usage: create_synthetic_model.R contract_id output.rds arm [glm|glmm]')
model_type <- if(length(args)==4L)args[4] else 'glm'
source('R/lib/model_validation.R')
set.seed(941)
d <- data.frame(log1p_kraken_per_million=runif(200,1,15),log1p_blast_per_million=runif(200,1,15),concordant_fraction=runif(200))
d$contained <- rbinom(200,1,plogis(-.5+.05*d$log1p_kraken_per_million))
d$file_id <- rep(paste0('synthetic_',1:10),each=20)
if(model_type=='glmm')d$contained <- rbinom(200,1,plogis(-.5+.05*d$log1p_kraken_per_million+rep(rnorm(10,sd=.8),each=20)))
spec <- list(schema='tdpcs-model-spec-1',unit='sample_taxon',arm=args[3],predictors=feature_whitelist[[args[3]]],
 model_type=model_type,random_effect='file_id',ppv_target=.85,seed=941L,model_id='SYNTHETIC_WIRING_ONLY',
 design_confirmed=TRUE,design_note='Generated independent synthetic wiring fixture',truth_panel_complete=TRUE,
 evidence_contract=args[1],allow_singular=model_type=='glmm',calibration='none')
spec <- validate_spec(spec)
package <- list(schema='tdpcs-model-1',unit='sample_taxon',spec=spec,fitted=fit_arm_model(d,spec),
 runtime_lock=model_runtime(),
 operating=list(threshold=.5,status='selected',target=.85))
saveRDS(package,args[2]);cat('Synthetic wiring model written; threshold deliberately fixed for interface test\n')
