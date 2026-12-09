#!/usr/bin/env Rscript
# F02: compatibility CLI, implemented once in the shared Python batch utility.
script <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value=TRUE))
source(file.path(dirname(normalizePath(script)), "lib", "revision_cli.R"))
revision_cli("select")
