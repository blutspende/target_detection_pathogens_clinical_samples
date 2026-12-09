# Independent algebra for generated GLM wiring fixtures; no production prediction helper.
args <- commandArgs(TRUE)
p <- readRDS(args[1]);d <- read.csv(args[2],stringsAsFactors=FALSE)
stopifnot(inherits(p$fitted$model,'glm') || inherits(p$fitted$model,'glmerMod'))
z <- sapply(p$spec$predictors,function(k)(d[[k]]-p$fitted$preprocessor$mu[[k]])/p$fitted$preprocessor$sd[[k]])
z <- matrix(z,nrow=nrow(d),ncol=length(p$spec$predictors))
coefficients <- if(inherits(p$fitted$model,'glmerMod'))lme4::fixef(p$fitted$model) else coef(p$fitted$model)
eta <- drop(cbind(1,z) %*% unname(coefficients))
probability <- plogis(eta)
write.csv(data.frame(taxid=d$taxid,probability=probability,
 trusted=as.integer(probability>=p$operating$threshold),threshold=p$operating$threshold),args[3],row.names=FALSE)
