#!/usr/bin/env Rscript
# Revision adapter. The archived v2 algorithm remains byte-identical beside it.
args <- commandArgs(TRUE)
if (length(args)!=2L) stop('Usage: detect_dynamic_cutoff_revision.R reads.fa cutoff.txt')
script <- sub('^--file=','',grep('^--file=',commandArgs(FALSE),value=TRUE))
lines <- readLines(args[1],warn=FALSE)
seqs <- split(lines[!startsWith(lines,'>')],cumsum(startsWith(lines,'>'))[!startsWith(lines,'>')])
lengths_all <- vapply(seqs,function(x)nchar(paste0(x,collapse='')),integer(1))
pool <- lengths_all[lengths_all>0 & lengths_all<=10000]
# Fewer than ten 50-bp bins / three distinct lengths cannot support the
# archived degree-2 loess with span .2 reliably. No learned threshold is inferred.
sparse <- !length(pool) || max(pool)<500 || length(unique(pool))<3L
if (sparse) {
 cutoff <- if (!length(lengths_all)) 0 else if (!length(pool)) 200 else min(pool)
 if (length(pool) && cutoff<200 && mean(pool>=200)>=.2) cutoff <- 200
 write(cutoff,file=args[2])
 png(sub('\\.txt$','.png',args[2]),width=1200,height=700)
 if (length(lengths_all)) hist(lengths_all,main='Revision sparse-input fallback',xlab='Read length (bp)') else plot.new()
 abline(v=cutoff,col='red');dev.off()
 branch <- if (!length(lengths_all)) 'empty' else if (!length(pool)) 'no_estimation_pool_fixed_200' else 'sparse_minimum_with_archived_retention_rule'
} else {
 archive <- file.path(dirname(normalizePath(script)),'detect_dynamic_cutoff_v2.R')
 e <- new.env(parent=globalenv()); e$commandArgs <- function(trailingOnly=FALSE)args
 sys.source(archive,envir=e)
 cutoff <- e$dynamic_cutoff; branch <- 'archived_normal_case'
}
writeLines(paste0('{"policy":"v2-revision-adapter-1","branch":"',branch,
 '","estimation_reads":',length(pool),',"cutoff":',cutoff,'}'),paste0(args[2],'.json'))
