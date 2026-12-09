# Fixed numerical oracle, independent of production-derived expected cutoffs.
# 189 reads, known 50-bp histogram; first post-baseline curvature bracket:
# second differences [9] = +9.24845, [10] = -8.07662 (degree-2 loess, span .2).
# The archived convention accepts either sign transition: index 9 + 2 -> x=275.
# Literal 275 / 158 retained reads catch wrong index, last-turn and modal substitutions.
local({
 scratch <- tempfile(tmpdir='tests/.tmp');dir.create(scratch)
 on.exit(unlink(scratch,recursive=TRUE))
 x <- seq(25,1475,50);counts <- c(1,2,4,8,16,30,50,30,16,8,4,2,rep(1,18))
 lens <- rep(x,counts);fa <- file.path(scratch,'reads.fa');out <- file.path(scratch,'cutoff.txt')
 writeLines(unlist(lapply(seq_along(lens),function(i)c(paste0('>s',i),strrep('A',lens[i])))),fa)
 e <- new.env();e$commandArgs <- function(trailingOnly=FALSE)c(fa,out)
 sys.source('R/detect_dynamic_cutoff_v2.R',e)
 stopifnot(length(lens)==189L,e$valid_sign_changes[1]==9L,e$first_turning_idx==11L,
  abs(e$second_deriv[9]-9.24845)<1e-4,abs(e$second_deriv[10]+8.07662)<1e-4,
  e$dynamic_cutoff==275,sum(lens>=275)==158L)
 run <- function(lengths) {
  writeLines(unlist(lapply(seq_along(lengths),function(i)c(paste0('>s',i),strrep('A',lengths[i])))),fa)
  result <- system2(file.path(R.home('bin'),'Rscript'),c('--vanilla','R/detect_dynamic_cutoff_revision.R',shQuote(fa),shQuote(out)),stdout=TRUE,stderr=TRUE)
  stopifnot(is.null(attr(result,'status')))
  as.numeric(readLines(out))
 }
 stopifnot(run(lens)==275,run(75L)==75,run(c(75L,75L,75L,75L,250L))==200,
  run(c(rep(75L,5),250L))==75,run(10001L)==200)
 cat('PASS: independent literal cutoff/curvature and revision sparse-input rules; 17 assertions\n')
})
