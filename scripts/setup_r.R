#!/usr/bin/env Rscript
# Explicit installation step; pipeline runs never install packages.
args <- commandArgs(FALSE)
file <- sub("^--file=", "", args[grepl("^--file=", args)])
root <- dirname(dirname(normalizePath(file)))
if (as.character(getRversion()) != "4.5.3") {
  stop("The tested environment requires R 4.5.3; see INSTALLATION.md")
}
bootstrap <- file.path(root, ".r-bootstrap")
library <- file.path(root, ".r-library")
dir.create(bootstrap, showWarnings=FALSE)
dir.create(library, showWarnings=FALSE)
.libPaths(c(bootstrap, .libPaths()))
renv_version <- "1.3.1"
installed_renv <- tryCatch(as.character(packageVersion("renv")), error=function(e) "")
if (installed_renv != renv_version) {
  filename <- paste0("renv_", renv_version, ".tar.gz")
  urls <- paste0("https://cloud.r-project.org/src/contrib/", c("", "Archive/renv/"), filename)
  archive <- tempfile(fileext=".tar.gz")
  downloaded <- FALSE
  for (url in urls) {
    status <- tryCatch(utils::download.file(url, archive, mode="wb", quiet=TRUE), error=function(e) 1L)
    if (identical(status, 0L)) { downloaded <- TRUE; break }
  }
  if (!downloaded) stop("Could not download the pinned renv version")
  utils::install.packages(archive, lib=bootstrap, repos=NULL, type="source")
  unlink(archive)
}
if (as.character(packageVersion("renv")) != renv_version) stop("renv bootstrap version mismatch")
renv::restore(project=root, library=library, lockfile=file.path(root, "renv.lock"), prompt=FALSE)
cat("R packages restored. Run: source shell/activate.sh\n")
