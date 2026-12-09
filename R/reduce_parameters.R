#!/usr/bin/env Rscript
args <- commandArgs(TRUE)
if(length(args)!=2L) stop('Revision-v4.1 reducer: input.csv output.csv')
script <- sub('^--file=', '', grep('^--file=',commandArgs(FALSE),value=TRUE))
cli <- file.path(dirname(normalizePath(script)), '..','scripts','revision_cli.py')
status <- system2(Sys.which('python3'),shQuote(c('-B',cli,'reduce',args)))
if(status!=0L) quit(status=status)
